"""Evaluate pipeline page checks against ShapePipe and sp_validation checkouts.

    python tools/pages/pipeline/checks.py --shapepipe DIR --sp-validation DIR steps.yaml [LIST.yaml]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

try:
    from .checkout import Checkout, get_dotted
except ImportError:
    from checkout import Checkout, get_dotted

CHECK_KEYS = ("setting", "ini", "runs", "loads", "loads_not", "uses", "has", "record", "version", "hand", "open")


def check_kind(check: dict) -> str:
    kinds = [k for k in CHECK_KEYS if k in check]
    if len(kinds) != 1:
        raise ValueError(f"Expected exactly one check key in {check!r}, found {kinds}")
    return kinds[0]


def is_hand(check: dict) -> bool:
    """Whether a person says so and not the code: ``hand`` that something is done, ``open`` that something is missing."""
    return "hand" in check or "open" in check


def evaluate(check: dict, repos: dict[str, Checkout], default_repo: str = "shapepipe") -> tuple[bool, str]:
    """Evaluate one check mapping. Returns (passed, detail)."""
    kind = check_kind(check)
    if kind == "hand":
        return True, f"hand: {check['hand']}"
    if kind == "open":
        return False, f"open: {check['open']}"

    repo_name = check.get("repo", default_repo)
    co = repos.get(repo_name)
    if co is None:
        return False, f"unknown repo {repo_name!r}"

    spec = check[kind]

    if kind == "setting":
        for key, expected in spec.items():
            found, actual = get_dotted(co.settings, key)
            if isinstance(expected, dict) and set(expected) == {"set"}:
                want = bool(expected["set"])
                if bool(actual) != want:
                    return False, f"setting {key}: expected {'non-empty' if want else 'empty'}, got {actual!r}"
            elif not found or actual != expected:
                return False, f"setting {key}: expected {expected!r}, got {actual!r}"
        return True, "ok"

    if kind == "ini":
        actual = co.ini_value(spec["file"], spec["key"])
        expected = str(spec["is"]).strip()
        if actual != expected:
            return False, f"ini {spec['file']} {spec['key']}: expected {expected!r}, got {actual!r}"
        return True, "ok"

    if kind == "runs":
        mods = co.rule_modules(spec["rule"])
        if spec["module"] not in mods:
            return False, f"runs {spec['rule']}: {spec['module']!r} not in {mods!r}"
        return True, "ok"

    if kind in ("loads", "loads_not"):
        _, outside = co.rule_reachable(spec["rule"])
        pkg = spec["package"]
        present = pkg in outside
        if kind == "loads" and not present:
            return False, f"loads {spec['rule']}: {pkg!r} not imported"
        if kind == "loads_not" and present:
            return False, f"loads_not {spec['rule']}: {pkg!r} imported by {sorted(outside[pkg])}"
        return True, "ok"

    if kind == "uses":
        if not co.uses(spec["rule"], spec["name"]):
            return False, f"uses {spec['rule']}: {spec['name']!r} not defined and used in reachable code"
        return True, "ok"

    if kind == "has":
        if not co.has(spec["file"], spec["text"]):
            return False, f"has {spec['file']}: pattern {spec['text']!r} not matched"
        return True, "ok"

    if kind == "record":
        decisions = co.astra_committed
        for key, expected in spec.items():
            actual = decisions.get(key)
            if actual != expected:
                return False, f"record {key}: expected {expected!r}, got {actual!r}"
        return True, "ok"

    if kind == "version":
        for pkg, expected in spec.items():
            actual = co.version(pkg)
            if actual != str(expected):
                return False, f"version {pkg}: expected {expected!r}, got {actual!r}"
        return True, "ok"

    raise ValueError(f"Unhandled check kind {kind!r}")


def evaluate_all(checks: list[dict], repos: dict[str, Checkout], default_repo: str = "shapepipe") -> list[tuple[dict, bool, str]]:
    return [(c, *evaluate(c, repos, default_repo)) for c in (checks or [])]


def request_state(req: dict, repos: dict[str, Checkout]) -> tuple[str, list[tuple[dict, bool, str]]]:
    """Return ('in' | 'part' | 'not', results) for one request with ``checks`` and ``part``."""
    results = evaluate_all(req.get("checks") or [], repos)
    if results and all(ok for _, ok, _ in results):
        return "in", results
    part = req.get("part") or []
    if part:
        part_results = evaluate_all(part, repos)
        if all(ok for _, ok, _ in part_results):
            return "part", results + part_results
        return "not", results + part_results
    return "not", results


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run pipeline page checks against repository checkouts.")
    ap.add_argument("--shapepipe", required=True, help="Path to ShapePipe checkout")
    ap.add_argument("--sp-validation", required=True, help="Path to sp_validation checkout")
    ap.add_argument("-v", "--verbose", action="store_true", help="Also print passing checks")
    ap.add_argument("files", nargs="+", type=Path, help="YAML files (steps.yaml, or a list of requests with checks)")
    args = ap.parse_args(argv)

    repos = {
        "shapepipe": Checkout(args.shapepipe, repo="shapepipe"),
        "sp_validation": Checkout(args.sp_validation, repo="sp_validation"),
    }

    step_failures = 0
    for path in args.files:
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        if isinstance(doc, dict) and "steps" in doc:
            for step in doc["steps"]:
                sid = step["id"]
                drepo = step.get("repo", "shapepipe")
                for c, ok, detail in evaluate_all(step.get("checks") or [], repos, drepo):
                    if not ok:
                        step_failures += 1
                        print(f"FAIL step:{sid} {detail}")
                    elif args.verbose:
                        print(f"ok   step:{sid} {c}")
                for ch in step.get("choices") or []:
                    for c, ok, detail in evaluate_all(ch.get("checks") or [], repos, drepo):
                        if not ok:
                            step_failures += 1
                            print(f"FAIL step:{sid} choice:{ch['name']!r} {detail}")
                        elif args.verbose:
                            print(f"ok   step:{sid} choice:{ch['name']!r} {c}")
        elif isinstance(doc, list):
            states: dict[str, list[str]] = {}
            for req in doc:
                rid = req["id"]
                state, results = request_state(req, repos)
                states.setdefault("decided otherwise" if state == "not" and req.get("decided") else state, []).append(rid)
                for c, ok, detail in results:
                    if not ok:
                        print(f"FAIL asked:{rid} [{state}] {detail}")
                    elif args.verbose:
                        print(f"ok   asked:{rid} [{state}] {c}")
            for state, ids in states.items():
                print(f"{state} ({len(ids)}): {', '.join(ids)}")
        else:
            print(f"ERROR unrecognized YAML structure in {path}", file=sys.stderr)
            return 2

    return 1 if step_failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
