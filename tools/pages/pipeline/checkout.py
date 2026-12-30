"""Read a ShapePipe or sp_validation checkout at a commit.

Resolves plain survey settings, Snakemake rule modules and entry files, AST-reachable
Python files (including function-level imports), step own sources, outside packages
with importing files, started outside programs, line counts, INI configs, ASTRA
records, uv.lock versions, and git history.
"""
from __future__ import annotations

import ast
import configparser
import importlib.util
import re
import shlex
import subprocess
import sys
import tarfile
import tomllib
from functools import cached_property
from pathlib import Path

import yaml

STDLIB = sys.stdlib_module_names | {"__future__"}
_IGNORED_PROGRAMS = {"python", "python3", "git"}

# Simple regexes for reading Snakemake rules without needing snakemake installed.
_RULE_RE = re.compile(r"^([ \t]*)rule\s+(\w+)\s*:")
_IF_EQ_RE = re.compile(r"^([ \t]*)if\s+(\w+)\s*==\s*['\"]([^'\"]+)['\"]\s*:")
_IF_NE_RE = re.compile(r"^([ \t]*)if\s+(\w+)\s*!=\s*['\"]([^'\"]+)['\"]\s*:")
_VAR_TERNARY_RE = re.compile(
    r"^(\w+)\s*=\s*\(?\s*['\"]([^'\"]+)['\"]\s+if\s+(\w+)\s*==\s*['\"]([^'\"]+)['\"]\s+else\s+['\"]([^'\"]+)['\"]",
    re.MULTILINE,
)
_VAR_STR_RE = re.compile(r"^(\w+)\s*=\s*['\"]([^'\"]+)['\"]", re.MULTILINE)
_SP_SHELL_RE = re.compile(
    r"sp_shell\(\s*['\"][^'\"]+['\"]\s*,\s*(f?['\"][^'\"]+['\"]|[A-Za-z_]\w*)"
)
_PY_MOD_RE = re.compile(r"python3?\s+-m\s+([\w.]+)")
_SCRIPTS_PY_RE = re.compile(r"\{SCRIPTS\}/([\w/.-]+\.py)")
_PY_FILE_RE = re.compile(r"python3?\s+(?:\{[^}]+\}/)?([\w/.-]+\.py)")
_REPO_SCRIPT_RE = re.compile(r"_REPO\s*/\s*['\"]([^'\"]+\.py)['\"]")
_SMK_SCRIPT_RE = re.compile(r"^\s*script\s*:\s*(?:\n\s*)?['\"]([^'\"]+\.py)['\"]", re.MULTILINE)


def get_dotted(mapping: dict, dotted: str):
    """Look up a dotted key in a nested mapping; return (found, value)."""
    cur = mapping
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False, None
        cur = cur[part]
    return True, cur


class _ImportVisitor(ast.NodeVisitor):
    """Collect runtime imports, skipping `if TYPE_CHECKING:` blocks."""

    def __init__(self) -> None:
        self.imports: list[tuple[int, str | None, list[str]]] = []

    def visit_If(self, node: ast.If) -> None:
        test = node.test
        is_tc = (isinstance(test, ast.Name) and test.id == "TYPE_CHECKING") or (
            isinstance(test, ast.Attribute) and test.attr == "TYPE_CHECKING"
        )
        if is_tc:
            for stmt in node.orelse:
                self.visit(stmt)
            return
        self.generic_visit(node)

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            self.imports.append((0, alias.name, []))

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        names = [a.name for a in node.names]
        self.imports.append((node.level, node.module, names))


class Checkout:
    """A read-only view of one repository checkout directory."""

    def __init__(self, root: str | Path, repo: str | None = None) -> None:
        self.root = Path(root).resolve()
        self.src_dir = self.root / "src" if (self.root / "src").is_dir() else self.root
        if repo is None:
            if (self.src_dir / "shapepipe").is_dir():
                repo = "shapepipe"
            elif (self.src_dir / "sp_validation").is_dir():
                repo = "sp_validation"
            else:
                repo = self.root.name
        self.repo = repo
        self._ast_cache: dict[str, ast.AST | None] = {}
        self._imports_cache: dict[str, list[tuple[int, str | None, list[str]]]] = {}
        self._symbols_cache: dict[str, tuple[set[str], set[str], dict[str, set[str]]]] = {}
        self._programs_cache: dict[str, set[str]] = {}
        self._ini_cache: dict[str, configparser.ConfigParser | None] = {}
        self._reach_cache: dict[tuple[str, ...], tuple[set[str], dict[str, set[str]]]] = {}

    @cached_property
    def internal_packages(self) -> set[str]:
        pkgs = set()
        if self.src_dir.is_dir():
            for entry in self.src_dir.iterdir():
                if entry.is_dir() and (entry / "__init__.py").is_file():
                    pkgs.add(entry.name)
                elif entry.suffix == ".py":
                    pkgs.add(entry.stem)
        return pkgs

    @cached_property
    def settings(self) -> dict:
        """Resolved configuration of a plain Candide data run."""
        cfg = self.root / "workflow/config.yaml"
        if not cfg.is_file():
            return {}
        rc_path = self.root / "workflow/scripts/run_config.py"
        if rc_path.is_file():
            spec = importlib.util.spec_from_file_location("_sp_run_config", rc_path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod.load(cfg, {"run": "survey", "tile_list": "tiles.txt", "machine": "candide"})
        return yaml.safe_load(cfg.read_text()) or {}

    def ini(self, filename: str) -> configparser.ConfigParser | None:
        if filename not in self._ini_cache:
            path = self.root / "workflow/config/cfis" / filename
            if not path.is_file():
                path = self.root / filename
            if not path.is_file():
                self._ini_cache[filename] = None
            else:
                cp = configparser.ConfigParser(interpolation=None)
                cp.read(path, encoding="utf-8")
                self._ini_cache[filename] = cp
        return self._ini_cache[filename]

    def ini_value(self, filename: str, dotted_key: str) -> str | None:
        cp = self.ini(filename)
        if cp is None or "." not in dotted_key:
            return None
        section, option = dotted_key.split(".", 1)
        if not cp.has_option(section, option):
            return None
        return cp.get(section, option).strip()

    @cached_property
    def _smk_vars(self) -> dict[str, str]:
        s = self.settings
        return {
            "PSF_MODEL": str(s.get("psf_model", "fitted")),
            "EXPOSURE_MASKING": str(s.get("exposure_masking", "weightmask")),
            "INPUT_TYPE": str(s.get("input_type", "data")),
            "NGMIX_BACKEND": str(s.get("ngmix_backend", "numba")),
        }

    @cached_property
    def rules(self) -> dict[str, dict]:
        """Active Snakemake rules mapped to their ini file, modules, and entry Python files."""
        smk_files: list[Path] = []
        rules_dir = self.root / "workflow/rules"
        if rules_dir.is_dir():
            smk_files.extend(sorted(rules_dir.glob("*.smk")))
        snakefile = self.root / "workflow/Snakefile"
        if snakefile.is_file():
            smk_files.append(snakefile)

        env = dict(self._smk_vars)
        result: dict[str, dict] = {}

        for smk in smk_files:
            text = smk.read_text(encoding="utf-8", errors="replace")
            local_vars = dict(env)
            for name, val in _VAR_STR_RE.findall(text):
                local_vars[name] = val
            for name, tval, var, cmp, fval in _VAR_TERNARY_RE.findall(text):
                local_vars[name] = tval if local_vars.get(var) == cmp else fval

            lines = text.splitlines()
            guards: list[tuple[int, bool]] = []
            i = 0
            while i < len(lines):
                line = lines[i]
                stripped = line.lstrip()
                indent = len(line) - len(stripped)
                if stripped and not stripped.startswith("#"):
                    guards = [(g_ind, g_ok) for g_ind, g_ok in guards if g_ind < indent]

                if m := _IF_EQ_RE.match(line):
                    g_ind = len(m.group(1))
                    guards.append((g_ind, local_vars.get(m.group(2)) == m.group(3)))
                    i += 1
                    continue
                if m := _IF_NE_RE.match(line):
                    g_ind = len(m.group(1))
                    guards.append((g_ind, local_vars.get(m.group(2)) != m.group(3)))
                    i += 1
                    continue

                if m := _RULE_RE.match(line):
                    r_indent = len(m.group(1))
                    r_name = m.group(2)
                    j = i + 1
                    while j < len(lines):
                        nxt = lines[j]
                        ns = nxt.lstrip()
                        if ns and not ns.startswith("#") and (len(nxt) - len(ns)) <= r_indent:
                            break
                        j += 1
                    if all(ok for _, ok in guards):
                        block = "\n".join(lines[i:j])
                        result[r_name] = self._parse_rule_block(smk, block, local_vars)
                    i = j
                    continue
                i += 1
        return result

    def _parse_rule_block(self, smk: Path, block: str, local_vars: dict[str, str]) -> dict:
        ini_file: str | None = None
        modules: list[str] = []
        entries: list[str] = []

        if m := _SP_SHELL_RE.search(block):
            arg = m.group(1)
            if arg.startswith(("f'", 'f"')):
                raw = arg[2:-1]
                ini_file = re.sub(r"\{(\w+)\}", lambda mm: local_vars.get(mm.group(1), mm.group(0)), raw)
            elif arg.startswith(("'", '"')):
                ini_file = arg[1:-1]
            else:
                ini_file = local_vars.get(arg)
            if ini_file:
                mod_str = self.ini_value(ini_file, "EXECUTION.MODULE")
                if mod_str:
                    modules = [x.strip() for x in mod_str.split(",") if x.strip()]
                    for mod in modules:
                        rel = self._resolve_module_path(f"shapepipe.modules.{mod}")
                        if rel:
                            entries.append(rel)

        for script in _SCRIPTS_PY_RE.findall(block):
            rel = f"workflow/scripts/{script}"
            if (self.root / rel).is_file():
                entries.append(rel)

        for script in _PY_FILE_RE.findall(block):
            if (self.root / script).is_file():
                entries.append(script)

        for script in _REPO_SCRIPT_RE.findall(block):
            if (self.root / script).is_file():
                entries.append(script)

        for script in _SMK_SCRIPT_RE.findall(block):
            target = (smk.parent / script).resolve()
            if target.is_file() and target.is_relative_to(self.root):
                entries.append(target.relative_to(self.root).as_posix())

        for mod in _PY_MOD_RE.findall(block):
            rel = self._resolve_module_path(mod, allow_main=True)
            if rel:
                entries.append(rel)

        return {
            "ini": ini_file,
            "modules": modules,
            "entries": list(dict.fromkeys(entries)),
        }

    def rule_modules(self, rule: str) -> list[str]:
        info = self.rules.get(rule)
        return list(info["modules"]) if info else []

    def rule_entries(self, rule: str) -> list[str]:
        info = self.rules.get(rule)
        return list(info["entries"]) if info else []

    def _resolve_module_path(
        self, dotted: str, *, allow_main: bool = False, extra_dir: Path | None = None
    ) -> str | None:
        parts = dotted.split(".")
        search_dirs = [self.src_dir]
        if extra_dir and extra_dir not in search_dirs:
            search_dirs.append(extra_dir)
        for base in search_dirs:
            cand = base.joinpath(*parts)
            py = cand.with_suffix(".py")
            if py.is_file() and py.is_relative_to(self.root):
                return py.relative_to(self.root).as_posix()
            if cand.is_dir():
                if allow_main and (cand / "__main__.py").is_file():
                    return (cand / "__main__.py").relative_to(self.root).as_posix()
                if (cand / "__init__.py").is_file():
                    return (cand / "__init__.py").relative_to(self.root).as_posix()
        return None

    def _parse_ast(self, rel_path: str) -> ast.AST | None:
        if rel_path not in self._ast_cache:
            path = self.root / rel_path
            if not path.is_file():
                self._ast_cache[rel_path] = None
            else:
                try:
                    self._ast_cache[rel_path] = ast.parse(
                        path.read_text(encoding="utf-8", errors="replace"), filename=rel_path
                    )
                except SyntaxError:
                    self._ast_cache[rel_path] = None
        return self._ast_cache[rel_path]

    def _module_of_file(self, rel_path: str) -> tuple[str, bool]:
        """Return (dotted_package_name, is_in_src) for a file relative to root."""
        p = self.root / rel_path
        if p.is_relative_to(self.src_dir):
            rel = p.relative_to(self.src_dir)
            parts = list(rel.with_suffix("").parts)
            parts = parts[:-1]
            return ".".join(parts), True
        return "", False

    def _file_imports(self, rel_path: str) -> list[tuple[int, str | None, list[str]]]:
        if rel_path not in self._imports_cache:
            tree = self._parse_ast(rel_path)
            if tree is None:
                self._imports_cache[rel_path] = []
            else:
                visitor = _ImportVisitor()
                visitor.visit(tree)
                self._imports_cache[rel_path] = visitor.imports
        return self._imports_cache[rel_path]

    def _file_symbols(self, rel_path: str) -> tuple[set[str], set[str], dict[str, set[str]]]:
        """Return (names, attrs, import_aliases) referenced in `rel_path` outside import statements."""
        if rel_path not in self._symbols_cache:
            tree = self._parse_ast(rel_path)
            if tree is None:
                self._symbols_cache[rel_path] = (set(), set(), {})
            else:
                self._symbols_cache[rel_path] = _collect_symbols(tree)
        return self._symbols_cache[rel_path]

    def reachable(self, entry_files: list[str] | tuple[str, ...]) -> tuple[set[str], dict[str, set[str]]]:
        """Follow AST imports from entry_files.

        Returns (reachable_files, outside_packages) where outside_packages maps
        top-level package name -> set of repo-relative files that import it.
        """
        key = tuple(dict.fromkeys(entry_files))
        if key in self._reach_cache:
            files, outside = self._reach_cache[key]
            return set(files), {k: set(v) for k, v in outside.items()}

        visited: set[str] = set()
        outside: dict[str, set[str]] = {}
        queue = list(key)

        while queue:
            rel = queue.pop()
            if rel in visited or not (self.root / rel).is_file():
                continue
            visited.add(rel)
            imports = self._file_imports(rel)
            if not imports:
                continue

            cur_pkg, in_src = self._module_of_file(rel)
            cur_dir = (self.root / rel).parent

            for level, module, names in imports:
                if level > 0:
                    if not cur_pkg:
                        continue
                    pkg_parts = cur_pkg.split(".")
                    up = level - 1
                    if up > len(pkg_parts):
                        continue
                    base_parts = pkg_parts[: len(pkg_parts) - up] if up else pkg_parts
                    base = ".".join(base_parts + ([module] if module else []))
                    self._follow_target(base, names, rel, cur_dir, visited, queue, outside)
                elif module:
                    # Inside a package under src/, absolute imports never resolve
                    # against sibling files in cur_dir (only standalone scripts do).
                    self._follow_target(
                        module, names, rel, None if in_src else cur_dir, visited, queue, outside
                    )

        self._reach_cache[key] = (set(visited), {k: set(v) for k, v in outside.items()})
        return visited, outside

    def _follow_target(
        self,
        module: str,
        names: list[str],
        importer: str,
        cur_dir: Path,
        visited: set[str],
        queue: list[str],
        outside: dict[str, set[str]],
    ) -> None:
        top = module.split(".", 1)[0]
        if not top or top in STDLIB:
            return
        found_any = False
        if names:
            for name in names:
                if name == "*":
                    continue
                sub = self._resolve_module_path(f"{module}.{name}", extra_dir=cur_dir)
                if sub:
                    found_any = True
                    if sub not in visited:
                        queue.append(sub)
        direct = self._resolve_module_path(module, extra_dir=cur_dir)
        if direct:
            found_any = True
            if direct not in visited:
                queue.append(direct)
        if found_any or top in self.internal_packages:
            return
        outside.setdefault(top, set()).add(importer)

    def rule_reachable(self, rule: str) -> tuple[set[str], dict[str, set[str]]]:
        return self.reachable(self.rule_entries(rule))

    def step_own_sources(
        self,
        step_files: list[str],
        rules: list[str],
        *,
        shared_rules: set[str] | None = None,
    ) -> tuple[set[str], dict[str, set[str]]]:
        """Step's own source files and the outside packages they directly import.

        Includes `step_files` and the module packages of the step's rules, excluding
        shared utilities (such as `shapepipe/pipeline/*` and `shapepipe/utilities/*`)
        and other steps' module packages.
        """
        shared = shared_rules or set()
        seeds: list[str] = [f for f in step_files if f.endswith(".py") and (self.root / f).is_file()]
        allowed_exact: set[str] = set(seeds)
        allowed_prefixes: set[str] = set()

        for f in seeds:
            parts = Path(f).parts
            if len(parts) >= 4 and parts[0] == "src" and parts[2] == "modules" and parts[3].endswith("_package"):
                allowed_prefixes.add("/".join(parts[:4]) + "/")

        for r in rules:
            if self.repo == "shapepipe":
                if r in shared:
                    continue
                for mod in self.rule_modules(r):
                    rf = self._resolve_module_path(f"shapepipe.modules.{mod}")
                    if rf:
                        seeds.append(rf)
                        allowed_exact.add(rf)
                    stem = mod.removesuffix("_runner")
                    pkg_rel = f"src/shapepipe/modules/{stem}_package/"
                    if (self.root / pkg_rel).is_dir():
                        allowed_prefixes.add(pkg_rel)
                for entry in self.rule_entries(r):
                    if entry.startswith("workflow/scripts/"):
                        seeds.append(entry)
                        allowed_exact.add(entry)
            else:
                for entry in self.rule_entries(r):
                    seeds.append(entry)
                    allowed_exact.add(entry)

        if self.repo != "shapepipe":
            files, outside = self.reachable(seeds)
            own = {f for f in files if "/tests/" not in f}
            own_out = {pkg: imps & own for pkg, imps in outside.items() if imps & own}
            return own, own_out

        def is_own(rel: str) -> bool:
            if rel in allowed_exact:
                return True
            if rel.startswith(("src/shapepipe/pipeline/", "src/shapepipe/utilities/")):
                return False
            return any(rel.startswith(pref) for pref in allowed_prefixes)

        visited: set[str] = set()
        outside: dict[str, set[str]] = {}
        queue = list(dict.fromkeys(seeds))
        while queue:
            rel = queue.pop()
            if rel in visited or not is_own(rel) or not (self.root / rel).is_file():
                continue
            visited.add(rel)
            imports = self._file_imports(rel)
            if not imports:
                continue
            cur_pkg, _ = self._module_of_file(rel)
            cur_dir = (self.root / rel).parent
            for level, module, names in imports:
                local_targets: list[str] = []
                if level > 0:
                    if not cur_pkg:
                        continue
                    pkg_parts = cur_pkg.split(".")
                    up = level - 1
                    if up > len(pkg_parts):
                        continue
                    base_parts = pkg_parts[: len(pkg_parts) - up] if up else pkg_parts
                    base = ".".join(base_parts + ([module] if module else []))
                    self._follow_target(base, names, rel, cur_dir, visited, local_targets, outside)
                elif module:
                    self._follow_target(module, names, rel, cur_dir, visited, local_targets, outside)
                for nxt in local_targets:
                    if is_own(nxt) and nxt not in visited:
                        queue.append(nxt)
        return visited, outside

    def programs(self, files: set[str] | list[str]) -> dict[str, set[str]]:
        """Outside programs started by `files` via subprocess, os.system, or module_runner executes."""
        found: dict[str, set[str]] = {}
        for rel in files:
            if rel not in self._programs_cache:
                tree = self._parse_ast(rel)
                self._programs_cache[rel] = _extract_programs(tree) if tree is not None else set()
            for prog in self._programs_cache[rel]:
                if prog and prog not in _IGNORED_PROGRAMS:
                    found.setdefault(prog, set()).add(rel)
        return found

    def uses(self, rule: str, target: str) -> bool:
        """True if `path::symbol` is defined in a file reachable from `rule`
        and reachable code outside the symbol's own body names it."""
        if "::" not in target:
            return False
        path_suffix, symbol = target.split("::", 1)
        files, _ = self.rule_reachable(rule)
        matches = [f for f in files if f == path_suffix or f.endswith("/" + path_suffix)]
        if not matches:
            return False

        def_file = matches[0]
        def_tree = self._parse_ast(def_file)
        if def_tree is None:
            return False

        def_node, leaf_name = _find_definition(def_tree, symbol)
        if def_node is None:
            return False

        for rel in files:
            if rel == def_file:
                continue
            names, attrs, aliases = self._file_symbols(rel)
            if leaf_name in attrs or leaf_name in names or (aliases.get(leaf_name, set()) & names):
                return True
        return _tree_names_symbol(def_tree, leaf_name, skip=def_node)

    @cached_property
    def astra_committed(self) -> dict[str, str]:
        """Resolved decisions of the `committed` universe in astra.yaml."""
        path = self.root / "astra.yaml"
        if not path.is_file():
            return {}
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        universes = data.get("universes") or {}
        if "committed" not in universes:
            return {}

        def resolve(name: str, seen: set[str]) -> dict[str, str]:
            if name in seen or name not in universes:
                return {}
            seen.add(name)
            entry = universes[name] or {}
            out = resolve(entry["derived_from"], seen) if entry.get("derived_from") else {}
            out.update(entry.get("decisions") or {})
            return out

        return resolve("committed", set())

    @cached_property
    def uv_versions(self) -> dict[str, str]:
        """Package versions from uv.lock (names normalized lowercase with hyphens)."""
        path = self.root / "uv.lock"
        if not path.is_file():
            return {}
        data = tomllib.loads(path.read_text(encoding="utf-8"))
        out: dict[str, str] = {}
        for pkg in data.get("package", []):
            name = pkg.get("name")
            ver = pkg.get("version")
            if name and ver is not None:
                out[name.lower().replace("_", "-")] = str(ver)
        return out

    def version(self, package: str) -> str | None:
        return self.uv_versions.get(package.lower().replace("_", "-"))

    def has(self, rel_path: str, pattern: str) -> bool:
        path = self.root / rel_path
        if not path.is_file():
            return False
        return bool(re.search(pattern, path.read_text(encoding="utf-8", errors="replace"), re.MULTILINE))

    def lines(self, rel_path: str) -> int:
        path = self.root / rel_path
        if not path.is_file():
            return 0
        return len(path.read_text(encoding="utf-8", errors="replace").splitlines())


def _extract_str_list(node: ast.AST) -> list[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return [e.value for e in node.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return []


def _prog_basename(token: str) -> str:
    token = token.strip()
    if not token:
        return ""
    try:
        parts = shlex.split(token)
        first = parts[0] if parts else token
    except ValueError:
        first = token.split()[0]
    return Path(first).name


def _resolve_cmd_node(node: ast.AST, env: dict[str, str]) -> str:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return _prog_basename(node.value)
    if isinstance(node, (ast.List, ast.Tuple)) and node.elts:
        return _resolve_cmd_node(node.elts[0], env)
    if isinstance(node, ast.Name):
        return _prog_basename(env.get(node.id, ""))
    if isinstance(node, ast.BoolOp) and isinstance(node.op, ast.Or):
        for v in node.values:
            if name := _resolve_cmd_node(v, env):
                return name
    if isinstance(node, ast.Call):
        fn = node.func
        if isinstance(fn, ast.Attribute) and fn.attr == "which" and node.args:
            return _resolve_cmd_node(node.args[0], env)
    return ""


def _collect_symbols(tree: ast.AST) -> tuple[set[str], set[str], dict[str, set[str]]]:
    """Single-pass symbol index for a file (names, attributes, and import aliases)."""
    names: set[str] = set()
    attrs: set[str] = set()
    aliases: dict[str, set[str]] = {}

    def walk(node: ast.AST) -> None:
        if isinstance(node, ast.ImportFrom):
            for a in node.names:
                if a.asname:
                    aliases.setdefault(a.name, set()).add(a.asname)
            return
        if isinstance(node, ast.Import):
            return
        if isinstance(node, ast.Name):
            names.add(node.id)
        elif isinstance(node, ast.Attribute):
            attrs.add(node.attr)
        for child in ast.iter_child_nodes(node):
            walk(child)

    walk(tree)
    return names, attrs, aliases


def _extract_programs(tree: ast.AST) -> set[str]:
    """Find external executable names declared or launched in `tree` in a single AST pass."""
    progs: set[str] = set()
    imports_sp_execute = False
    for n in getattr(tree, "body", []):
        if isinstance(n, ast.ImportFrom) and n.module and "execute" in n.module:
            if any(a.name == "execute" for a in n.names):
                imports_sp_execute = True

    def check_expr(node: ast.AST, env: dict[str, str]) -> None:
        if isinstance(node, ast.Call) and node.args:
            fn = node.func
            is_subproc = (
                isinstance(fn, ast.Attribute)
                and isinstance(fn.value, ast.Name)
                and (
                    (fn.value.id == "subprocess" and fn.attr in ("run", "Popen", "call", "check_call", "check_output"))
                    or (fn.value.id == "os" and (fn.attr in ("system", "popen") or fn.attr.startswith(("exec", "spawn"))))
                )
            )
            is_sp_exec = imports_sp_execute and isinstance(fn, ast.Name) and fn.id == "execute"
            if is_subproc or is_sp_exec:
                if b := _resolve_cmd_node(node.args[0], env):
                    progs.add(b)
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                check_expr(child, env)

    def scan_scope(stmts: list[ast.stmt], parent_env: dict[str, str]) -> None:
        nonlocal imports_sp_execute
        env = dict(parent_env)
        for node in stmts:
            if isinstance(node, ast.ImportFrom) and node.module and "execute" in node.module:
                if any(a.name == "execute" for a in node.names):
                    imports_sp_execute = True
                continue
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call):
                        for kw in dec.keywords:
                            if kw.arg == "executes":
                                for p in _extract_str_list(kw.value):
                                    if b := _prog_basename(p):
                                        progs.add(b)
                scan_scope(node.body, env)
                continue
            if isinstance(node, ast.Assign):
                val = _resolve_cmd_node(node.value, env)
                if val:
                    for tgt in node.targets:
                        if isinstance(tgt, ast.Name):
                            env[tgt.id] = val
                check_expr(node.value, env)
                continue
            if isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)):
                for fld in ("test", "iter", "items"):
                    part = getattr(node, fld, None)
                    if isinstance(part, ast.AST):
                        check_expr(part, env)
                    elif isinstance(part, list):
                        for item in part:
                            check_expr(item, env)
                for attr in ("body", "orelse", "finalbody"):
                    sub_stmts = getattr(node, attr, None)
                    if isinstance(sub_stmts, list) and sub_stmts:
                        scan_scope(sub_stmts, env)
                if isinstance(node, ast.Try):
                    for h in node.handlers:
                        scan_scope(h.body, env)
                continue
            check_expr(node, env)

    scan_scope(getattr(tree, "body", []), {})
    return progs


def _find_definition(tree: ast.AST, symbol: str) -> tuple[ast.AST | None, str]:
    """Locate a top-level function/class or Class.method definition in `tree`."""
    parts = symbol.split(".")
    scope: list[ast.stmt] = getattr(tree, "body", [])
    node = None
    for part in parts:
        node = None
        for stmt in scope:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and stmt.name == part:
                node = stmt
                scope = stmt.body
                break
        if node is None:
            return None, parts[-1]
    return node, parts[-1]


def _tree_names_symbol(tree: ast.AST, name: str, *, skip: ast.AST | None = None) -> bool:
    """True if `tree` references `name` (or an import alias of it) outside `skip`."""
    aliases = {name}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom):
            for a in n.names:
                if a.name == name and a.asname:
                    aliases.add(a.asname)

    def walk(node: ast.AST) -> bool:
        if node is skip:
            return False
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            return False
        if isinstance(node, ast.Name) and node.id in aliases:
            return True
        if isinstance(node, ast.Attribute) and node.attr == name:
            return True
        return any(walk(child) for child in ast.iter_child_nodes(node))

    return walk(tree)


# --- Git helpers for repository clones ---------------------------------------

def _git(repo_dir: str | Path, *args: str) -> str:
    res = subprocess.run(
        ["git", "-C", str(repo_dir), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return res.stdout.strip()


def commit_info(repo_dir: str | Path, ref: str = "HEAD") -> dict:
    """Return full sha, short sha, ISO date, and subject for `ref`."""
    out = _git(repo_dir, "log", "-1", "--format=%H%x1f%h%x1f%cI%x1f%s", ref)
    sha, short, date, subject = out.split("\x1f", 3)
    return {"sha": sha, "short": short, "date": date, "subject": subject}


def newest_survey_tag(repo_dir: str | Path) -> str:
    """Newest `survey-*` tag by version sort."""
    tags = [t for t in _git(repo_dir, "tag", "-l", "survey-*", "--sort=-v:refname").splitlines() if t]
    if not tags:
        raise RuntimeError(f"No survey-* tags found in {repo_dir}")
    return tags[0]


def commit_at_date(repo_dir: str | Path, ref: str, iso_date: str) -> str:
    """Commit reachable from `ref` at or before `iso_date`."""
    sha = _git(repo_dir, "log", "-1", f"--before={iso_date}", "--format=%H", ref)
    if not sha:
        raise RuntimeError(f"No commit in {repo_dir} on {ref} at or before {iso_date}")
    return sha


def commits_touching(
    repo_dir: str | Path,
    since_ref: str,
    until_ref: str,
    files: list[str],
    *,
    limit: int | None = None,
) -> list[dict]:
    """Commits in `since_ref..until_ref` that touch any of `files`."""
    if not files:
        return []
    args = ["log", f"{since_ref}..{until_ref}", "--format=%H%x1f%h%x1f%cs%x1f%s"]
    if limit is not None:
        args.extend(["-n", str(limit)])
    args.extend(["--", *files])
    out = _git(repo_dir, *args)
    if not out:
        return []
    commits = []
    for line in out.splitlines():
        sha, short, date, subject = line.split("\x1f", 3)
        commits.append({"sha": sha, "short": short, "date": date, "subject": subject})
    return commits


def export_ref(repo_dir: str | Path, ref: str, dest: str | Path) -> Path:
    """Export `ref` from `repo_dir` into `dest` using `git archive`."""
    dest_path = Path(dest)
    dest_path.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen(
        ["git", "-C", str(repo_dir), "archive", ref],
        stdout=subprocess.PIPE,
    )
    assert proc.stdout is not None
    with tarfile.open(fileobj=proc.stdout, mode="r|") as tf:
        tf.extractall(dest_path, filter="data")
    if proc.wait() != 0:
        raise RuntimeError(f"git archive {ref} failed in {repo_dir}")
    return dest_path
