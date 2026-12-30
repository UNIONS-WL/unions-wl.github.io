"""Build pipeline.html and pipeline.json from ShapePipe and sp_validation checkouts.

    python tools/pages/pipeline/build.py --shapepipe DIR --sp-validation DIR
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
PAGES_DIR = HERE.parent
SITE_DIR = PAGES_DIR.parent.parent

GH_REPOS = {
    "shapepipe": "CosmoStat/shapepipe",
    "sp_validation": "CosmoStat/sp_validation",
}

# Base numerical, plotting, utility and file-format libraries summarized in one sentence
# so the Outside code list keeps only packages that do science.
BASE_PACKAGES = {
    "numpy",
    "scipy",
    "astropy",
    "fitsio",
    "h5py",
    "hats",
    "lsdb",
    "sacc",
    "regions",
    "pandas",
    "pyarrow",
    "sqlitedict",
    "yaml",
    "matplotlib",
    "mpl_toolkits",
    "pylab",
    "seaborn",
    "dask",
    "joblib",
    "tqdm",
    "vos",
    "importlib_metadata",
    "cs_util",
    "modopt",
    "hpgeom",
    "healpy",
    "colorama",
    "uncertainties",
    "sympy",
    "lenspack",
    "smokescreen",
}

CODE_ICONS = {
    "ours": '<circle cx="6" cy="6" r="5" fill="currentColor"/>',
    "after": '<circle cx="6" cy="6" r="4.6" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M6 1.4a4.6 4.6 0 0 1 0 9.2z" fill="currentColor"/>',
    "outside": '<circle cx="6" cy="6" r="4.4" fill="none" stroke="currentColor" stroke-width="2"/>',
}

MARKS = {
    "in": ("In", '<circle cx="8" cy="8" r="6" fill="var(--ink)"/>'),
    "part": (
        "In part",
        '<circle cx="8" cy="8" r="5.4" fill="none" stroke="var(--gold)" stroke-width="1.8"/>'
        '<path d="M8 2.6a5.4 5.4 0 0 1 0 10.8z" fill="var(--gold)"/>',
    ),
    "not": ("Not in", '<circle cx="8" cy="8" r="5.4" fill="none" stroke="var(--grey)" stroke-width="1.5"/>'),
}

_CODE_SPAN_RE = re.compile(r"`([^`]+)`")
_ITALIC_RE = re.compile(r"\*([^*\s](?:[^*]*[^*\s])?)\*")
_I_TAG_RE = re.compile(r"(<i>.*?</i>)")
_BAND_RE = re.compile(r"(?<![A-Za-z0-9_.&-])([ugriz])(?![A-Za-z0-9_]|\.[A-Za-z])")


def _esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def fmt_text(text: str) -> str:
    """Format prose: `code`, *italic*, and italic standalone band letters (u, g, r, i, z).

    Band letters inside `code` or abbreviations like `e.g.` and `i.e.` are untouched.
    """
    parts = _CODE_SPAN_RE.split(str(text))
    out: list[str] = []
    for idx, part in enumerate(parts):
        if idx % 2 == 1:
            out.append(f"<code>{_esc(part)}</code>")
            continue
        escaped = _esc(part)
        escaped = _ITALIC_RE.sub(r"<i>\1</i>", escaped)
        chunks = _I_TAG_RE.split(escaped)
        for j, chunk in enumerate(chunks):
            if j % 2 == 1:
                out.append(chunk)
            else:
                out.append(_BAND_RE.sub(r"<i>\1</i>", chunk))
    return "".join(out)


def site_inputs_hash(
    *,
    steps_path: Path | None = None,
    asked_path: Path | None = None,
    stamps_path: Path | None = None,
    stamps_dir: Path | None = None,
) -> str:
    """Deterministic SHA-256 of the site's own pipeline text, CSS and stamp files."""
    h = hashlib.sha256()
    files = [
        steps_path or (HERE / "steps.yaml"),
        asked_path or (HERE / "asked.yaml"),
        stamps_path or (HERE / "stamps.json"),
        HERE / "pipeline.css",
    ]
    sdir = stamps_dir or (SITE_DIR / "pipeline/stamps")
    if sdir.is_dir():
        files.extend(sorted(sdir.glob("*.webp")))
    for p in files:
        if p.is_file():
            h.update(p.name.encode("utf-8"))
            h.update(b"\0")
            h.update(p.read_bytes())
            h.update(b"\0")
    return h.hexdigest()[:16]


def _code_svg(kind: str) -> str:
    return f'<svg viewBox="0 0 12 12" aria-hidden="true">{CODE_ICONS[kind]}</svg>'


def _mark_svg(state: str, col_label: str) -> str:
    label, body = MARKS[state]
    return f'<svg viewBox="0 0 16 16" role="img" aria-label="{_esc(col_label)}: {label}"><title>{_esc(col_label)}: {label}</title>{body}</svg>'


def _resolve_edge_ref(repo_dir: Path) -> str:
    for ref in ("refs/remotes/origin/edge", "HEAD"):
        res = subprocess.run(
            ["git", "-C", str(repo_dir), "rev-parse", "--verify", "--quiet", ref],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0:
            return ref
    return "HEAD"


def _fmt_utc(iso_str: str) -> str:
    dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00")).astimezone(timezone.utc)
    return f"{dt.day} {dt.strftime('%B %Y, %H:%M UTC')}"


def _norm_before(val) -> str:
    if val is True or val == "true":
        return "in"
    if val == "part":
        return "part"
    return "not"


def _short_file(rel: str) -> str:
    for prefix in ("src/shapepipe/modules/", "src/shapepipe/", "src/sp_validation/", "src/"):
        if rel.startswith(prefix):
            return rel[len(prefix) :]
    return rel


def _gh_commit(repo: str, sha: str) -> str:
    return f"https://github.com/{GH_REPOS[repo]}/commit/{sha}"


def _gh_blob(repo: str, sha: str, rel: str) -> str:
    return f"https://github.com/{GH_REPOS[repo]}/blob/{sha}/{rel}"


def _safe_commits_touching(repo_dir: Path, since_ref: str, until_ref: str, files: list[str]) -> tuple[list[dict], bool]:
    if not since_ref or not files:
        return [], True
    try:
        from . import checkout as pc
    except ImportError:
        import checkout as pc
    try:
        return pc.commits_touching(repo_dir, since_ref, until_ref, files), True
    except subprocess.CalledProcessError:
        return [], False


def _render_io(title: str, items: list[dict]) -> str:
    lis = "".join(f"<li><b>{fmt_text(it['name'])}</b><span>{fmt_text(it['text'])}</span></li>" for it in items)
    return f'<section class="io wide"><h2>{fmt_text(title)}</h2><ul>{lis}</ul></section>'


def _lane_head(lane: dict, row: int, columns: int, continued: bool = False) -> str:
    """Head of a lane over its ``columns`` in a ``row`` of the wide layout. A lane that wraps gets a second one."""
    note = "continued" if continued else fmt_text(lane.get("note", ""))
    tag, cls = ("div", "lane-head again") if continued else ("h3", "lane-head")
    return f'<{tag} class="{cls}" style="--row:{2 * row};--columns:{columns}"><span>{fmt_text(lane["name"])}</span> <span class="lane-sub">{note}</span></{tag}>'


def _step_num_links(sids: list[str], step_num: dict[str, int], step_names: dict[str, str]) -> str:
    return ", ".join(
        f'<a class="step-ref" href="#{_esc(sid)}" title="{_esc(step_names[sid])}">{step_num[sid]}</a>'
        for sid in sids
        if sid in step_num
    )


def _render_refs(items: list[dict], step_num: dict[str, int]) -> str:
    parts = []
    for it in items:
        text = fmt_text(it["what"])
        steps = it.get("steps") or []
        if steps:
            links = [f'<a class="step-ref" href="#{_esc(sid)}">{step_num[sid]}</a>' for sid in steps if sid in step_num]
            if links:
                joined = ", ".join(links[:-1]) + " and " + links[-1] if len(links) > 1 else links[0]
                text = f"{text} ({joined})"
        parts.append(text)
    return "<p>" + "; ".join(parts) + "</p>" if parts else "<p>None</p>"


def _fmt_decided(decided) -> str:
    """Format a `decided` field ({date, why} or string) as a short sentence."""
    if not decided:
        return ""
    if isinstance(decided, dict):
        date = str(decided.get("date") or "").strip()
        why = str(decided.get("why") or "").strip().rstrip(".")
        if date and why:
            return f"Decided {fmt_text(date)}, {fmt_text(why)}."
        if date:
            return f"Decided {fmt_text(date)}."
        if why:
            return f"Decided {fmt_text(why)}."
        return ""
    text = str(decided).strip().rstrip(".")
    m = re.match(r"^(.*),\s*(\d{1,2}\s+[A-Z][a-z]+\s+\d{4})$", text)
    if m:
        return f"Decided {fmt_text(m.group(2))}, {fmt_text(m.group(1))}."
    return f"Decided {fmt_text(text)}."


def _join_and(items: list[str]) -> str:
    if not items:
        return ""
    if len(items) == 1:
        return items[0]
    if len(items) == 2:
        return f"{items[0]} and {items[1]}"
    return ", ".join(items[:-1]) + f" and {items[-1]}"


def _render_step_panel(
    step: dict,
    meta: dict,
    step_num: dict[str, int],
    edge_info: dict[str, dict],
    tested_tag: str,
    stamp_info: dict,
    utilities: dict[str, str],
    row: int,
) -> str:
    sid = step["id"]
    repo = step.get("repo", "shapepipe")
    sha = edge_info[repo]["sha"]

    paras = [p.strip() for p in str(step.get("text") or "").split("\n\n") if p.strip()]
    txt_html = "".join(f"<p>{fmt_text(p)}</p>" for p in paras)

    if meta["failed_checks"]:
        unique_details = list(dict.fromkeys(f["detail"] for f in meta["failed_checks"]))
        flist = "".join(f"<li>{_esc(d)}</li>" for d in unique_details)
        txt_html += (
            '<div class="stale-panel"><b>The newest code no longer matches this text.</b>'
            f"<ul>{flist}</ul></div>"
        )

    choices_html = ""
    if step.get("choices"):
        choices_html = "<h4>Analysis choices</h4>"
        for ch, ch_fails in zip(step["choices"], meta["choice_failures"]):
            cls = "choice stale" if ch_fails else "choice"
            fail_note = (
                "".join(f'<span class="fail-msg">Check failed: {_esc(d)}</span>' for d in ch_fails)
                if ch_fails
                else ""
            )
            choices_html += (
                f'<div class="{cls}"><b>{fmt_text(ch["name"])}</b>'
                f'<span>{fmt_text(ch["why"])}</span>{fail_note}</div>'
            )

    takes_html = _render_refs(step.get("takes") or [], step_num)
    gives_html = _render_refs(step.get("gives") or [], step_num)

    files = step.get("files") or []
    def _file_li(f: str) -> str:
        return f'<li><a href="{_esc(_gh_blob(repo, sha, f))}"><code>{_esc(_short_file(f))}</code></a></li>'

    if len(files) <= 3:
        files_ul = f"<ul>{''.join(_file_li(f) for f in files)}</ul>" if files else ""
    else:
        n_more = len(files) - 3
        noun = "file" if n_more == 1 else "files"
        files_ul = (
            f"<ul>{''.join(_file_li(f) for f in files[:3])}</ul>"
            f'<details class="more-files"><summary>{n_more} more {noun}</summary>'
            f"<ul>{''.join(_file_li(f) for f in files[3:])}</ul></details>"
        )

    code_bits = []
    rules = step.get("rules") or []
    if rules:
        r_str = ", ".join(f"<code>{_esc(r)}</code>" for r in rules)
        mods = meta["modules"]
        if mods:
            m_str = ", ".join(f"<code>{_esc(m)}</code>" for m in mods)
            code_bits.append(f"Workflow rules: {r_str} (modules: {m_str}).")
        else:
            code_bits.append(f"Workflow rules: {r_str}.")
    if step["code"].get("note"):
        code_bits.append(fmt_text(step["code"]["note"]))
    sci_pkgs = [p for p in meta["own_outside_packages"] if p not in BASE_PACKAGES]
    if sci_pkgs:
        code_bits.append("Outside packages: " + ", ".join(f"<code>{_esc(p)}</code>" for p in sci_pkgs) + ".")
    sci_progs = [p for p in meta["programs"] if p not in utilities]
    if sci_progs:
        code_bits.append("Outside programs: " + ", ".join(f"<code>{_esc(p)}</code>" for p in sci_progs) + ".")
    code_p = f"<p>{' '.join(code_bits)}</p>" if code_bits else ""

    ev_html = ""
    if step.get("evidence"):
        ev_links = ", ".join(f'<a href="{_esc(e["href"])}">{fmt_text(e["name"])}</a>' for e in step["evidence"])
        ev_html = f"<h4>Evidence</h4><p>{ev_links}</p>"

    cap_html = ""
    if stamp_info.get("caption"):
        cap_html = (
            f'<figure class="pic"><img src="pipeline/stamps/{_esc(step["id"])}.webp" width="440" height="440" loading="lazy" '
            f'alt="{_esc(stamp_info.get("alt", ""))}"><figcaption>{fmt_text(stamp_info["caption"])}</figcaption></figure>'
        )

    read_at = str(step.get("read_at") or "")
    state_parts = []
    if read_at:
        read_link = f'<a href="{_esc(_gh_commit(repo, read_at))}"><code>{_esc(read_at[:9])}</code></a>'
        if not meta["read_at_found"]:
            state_parts.append(f"<p>Read against the code at {read_link} (commit not found in clone history).</p>")
        elif meta["commits_since_read_total"] == 0:
            state_parts.append(f"<p>Read against the code at {read_link}. No commit has touched this step's files since then.</p>")
        else:
            tot = meta["commits_since_read_total"]
            noun = "commit has" if tot == 1 else "commits have"
            state_parts.append(f"<p>Read against the code at {read_link}. {tot} {noun} touched this step's files since then:</p>")
            lis = "".join(
                f'<li><a href="{_esc(_gh_commit(repo, c["sha"]))}"><code>{_esc(c["short"])}</code></a> '
                f'<time>{_esc(c["date"])}</time> — {_esc(c["subject"])}</li>'
                for c in meta["commits_since_read"]
            )
            if tot > len(meta["commits_since_read"]):
                lis += f"<li>…and {tot - len(meta['commits_since_read'])} older.</li>"
            state_parts.append(f'<ul class="commits">{lis}</ul>')

    if meta["changed_since_tested"]:
        n_chg = meta["commits_since_tested_total"]
        noun = "commit" if n_chg == 1 else "commits"
        state_parts.append(
            f"<p>Changed between <code>{_esc(tested_tag)}</code> and newest code ({n_chg} {noun}).</p>"
        )
    else:
        state_parts.append(
            f"<p>No change to this step's files between <code>{_esc(tested_tag)}</code> and newest code.</p>"
        )

    return (
        f'<section class="panel" id="panel-{_esc(sid)}" style="--row:{row}" role="region" aria-labelledby="step-h-{_esc(sid)}">'
        f'<div class="txt">{txt_html}{choices_html}</div>'
        f'<div class="fact">{cap_html}'
        f"<h4>Inputs</h4>{takes_html}"
        f"<h4>Outputs</h4>{gives_html}"
        f"<h4>Code</h4>{files_ul}{code_p}"
        f"{ev_html}"
        f"<h4>State of this text</h4>{''.join(state_parts)}"
        f"</div></section>"
    )


def _render_request_row(req: dict, step_num: dict[str, int], tested_tag: str, *, compact: bool = False) -> str:
    sid = req.get("step", "")
    num = step_num.get(sid)
    num_link = f'<a class="n step-ref" href="#{_esc(sid)}" title="Step {num}">{num}</a>' if num else ""
    hand_badge = (
        f'<span class="hand-tag" title="{_esc(req["hand_reason"])}">by hand</span>'
        if req["hand"]
        else ""
    )
    note_bits = []
    if req.get("note"):
        note_bits.append(fmt_text(req["note"]))
    if req.get("decided"):
        note_bits.append(f'<span class="decided-line">{_fmt_decided(req["decided"])}</span>')
    if req["hand"] and req.get("hand_reason"):
        note_bits.append(f"{fmt_text(req['hand_reason'])}")
    full_note = " ".join(note_bits).strip()

    cols = [
        ("v2.0.1", req["before"]),
        (f"{tested_tag}, tested", req["tested"]),
        ("newest code", req["edge"]),
    ]
    marks_html = "".join(f'<div class="m">{_mark_svg(st, lbl)}</div>' for lbl, st in cols)

    if compact:
        if full_note:
            body = (
                f'<div class="req-title">{num_link}'
                f"<details><summary>{fmt_text(req['what'])}{hand_badge}</summary>"
                f"<p>{full_note}</p></details></div>"
            )
        else:
            body = f'<div class="req-title">{num_link}<b>{fmt_text(req["what"])}</b>{hand_badge}</div>'
        return f'<div class="row">{body}{marks_html}</div>'

    note_p = f"<p>{full_note}</p>" if full_note else ""
    return f'<div class="row"><div>{num_link}<b>{fmt_text(req["what"])}</b>{hand_badge}{note_p}</div>{marks_html}</div>'


PIPELINE_JS = """<script>
document.documentElement.classList.add('js');
const steps=[...document.querySelectorAll('.step')];
function clearLinks(){steps.forEach(x=>x.classList.remove('fed','feeds'))}
function closeAll(push){
  document.querySelectorAll('.panel.open').forEach(x=>x.classList.remove('open'));
  steps.forEach(x=>x.setAttribute('aria-expanded','false'));
  clearLinks();
  if(push)history.replaceState(null,'',location.pathname+location.search);
}
function openStep(s,scroll){
  const p=document.getElementById(s.getAttribute('aria-controls'));
  if(!p)return;
  const was=p.classList.contains('open');
  closeAll(false);
  if(!was){
    p.classList.add('open');s.setAttribute('aria-expanded','true');
    (s.dataset.takes||'').split(',').filter(Boolean).forEach(id=>document.getElementById(id)?.classList.add('fed'));
    (s.dataset.gives||'').split(',').filter(Boolean).forEach(id=>document.getElementById(id)?.classList.add('feeds'));
    history.replaceState(null,'','#'+s.id);
    if(scroll)s.scrollIntoView({behavior:'smooth',block:'nearest'});
  }else{
    history.replaceState(null,'',location.pathname+location.search);
  }
}
steps.forEach(s=>s.addEventListener('click',e=>{e.preventDefault();openStep(s,false)}));
document.addEventListener('click',e=>{
  const a=e.target.closest('a.step-ref');
  if(!a)return;
  const t=document.getElementById(a.getAttribute('href').slice(1));
  if(t&&t.classList.contains('step')){e.preventDefault();if(t.getAttribute('aria-expanded')!=='true')openStep(t,true);else t.scrollIntoView({behavior:'smooth',block:'nearest'})}
});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape'){
    const open=document.querySelector('.step[aria-expanded="true"]');
    if(open){closeAll(true);open.focus()}
  }
});
function syncHash(){
  const h=location.hash.slice(1);
  if(!h)return;
  const t=document.getElementById(h);
  if(t&&t.classList.contains('step')&&t.getAttribute('aria-expanded')!=='true')openStep(t,false);
}
window.addEventListener('hashchange',syncHash);
syncHash();
if(innerWidth<=480)document.querySelectorAll('details.fold').forEach(d=>d.open=false);
(async()=>{
  const el=document.querySelector('.live');
  const out=el?.querySelector('.live-check');
  if(!el||!out)return;
  const spSha=el.dataset.spSha,spvSha=el.dataset.spvSha;
  try{
    const [r1,r2]=await Promise.all([
      fetch('https://api.github.com/repos/CosmoStat/shapepipe/commits/edge'),
      fetch('https://api.github.com/repos/CosmoStat/sp_validation/commits/edge'),
    ]);
    if(!r1.ok||!r2.ok)return;
    const [c1,c2]=await Promise.all([r1.json(),r2.json()]);
    if(c1.sha===spSha&&c2.sha===spvSha){out.textContent='GitHub says that this is the newest code.';return}
    el.classList.add('behind');
    let ahead=0,ok=true;
    for(const [repo,base,head] of [['shapepipe',spSha,c1.sha],['sp_validation',spvSha,c2.sha]]){
      if(base===head)continue;
      const rc=await fetch(`https://api.github.com/repos/CosmoStat/${repo}/compare/${base}...${head}`);
      if(rc.ok){ahead+=(await rc.json()).ahead_by||0}else{ok=false}
    }
    const newest=Math.max(...[[c1,spSha],[c2,spvSha]].filter(([c,s])=>c.sha!==s).map(([c])=>Date.parse(c.commit.committer.date)));
    const late=Date.now()-newest>3*3600e3;
    out.textContent=`The newest code is ${ok&&ahead>0?`${ahead} commit${ahead===1?'':'s'} `:''}ahead. `
      +(late?'This page has not followed for three hours or more, so its rebuild may have failed.':'This page follows within half an hour.');
  }catch(_){}
})();
</script>"""


def build(
    shapepipe_dir: str | Path,
    sp_validation_dir: str | Path,
    *,
    steps_path: Path | None = None,
    asked_path: Path | None = None,
    stamps_path: Path | None = None,
    out_dir: Path | None = None,
) -> dict:
    """Build pipeline.html, pipeline.json, and pipeline.css."""
    import yaml

    if str(PAGES_DIR) not in sys.path:
        sys.path.insert(0, str(PAGES_DIR))
    from build import page as write_site_page

    try:
        from . import checks as chk
        from . import checkout as pc
    except ImportError:
        import checks as chk
        import checkout as pc

    sp_dir = Path(shapepipe_dir).resolve()
    spv_dir = Path(sp_validation_dir).resolve()
    out_root = Path(out_dir).resolve() if out_dir else SITE_DIR

    steps_doc = yaml.safe_load((steps_path or HERE / "steps.yaml").read_text(encoding="utf-8"))
    asked_doc = yaml.safe_load((asked_path or HERE / "asked.yaml").read_text(encoding="utf-8")) or []
    stamps_file = stamps_path or (HERE / "stamps.json")
    stamps_meta = json.loads(stamps_file.read_text(encoding="utf-8")) if stamps_file.is_file() else {}
    inputs_sha = site_inputs_hash(steps_path=steps_path, asked_path=asked_path, stamps_path=stamps_path)

    sp_edge_ref = _resolve_edge_ref(sp_dir)
    spv_edge_ref = _resolve_edge_ref(spv_dir)
    tested_tag = pc.newest_survey_tag(sp_dir)

    tested_sp_info = pc.commit_info(sp_dir, tested_tag)
    tested_spv_sha = pc.commit_at_date(spv_dir, spv_edge_ref, tested_sp_info["date"])
    tested_spv_info = pc.commit_info(spv_dir, tested_spv_sha)

    edge_sp_info = pc.commit_info(sp_dir, sp_edge_ref)
    edge_spv_info = pc.commit_info(spv_dir, spv_edge_ref)

    edge_info = {"shapepipe": edge_sp_info, "sp_validation": edge_spv_info}
    tested_info = {"shapepipe": tested_sp_info, "sp_validation": tested_spv_info}
    repo_dirs = {"shapepipe": sp_dir, "sp_validation": spv_dir}

    with tempfile.TemporaryDirectory(prefix="unions-pipeline-") as tmp:
        tmp_path = Path(tmp)
        tested_repos = {
            "shapepipe": pc.Checkout(pc.export_ref(sp_dir, tested_tag, tmp_path / "sp-tested"), repo="shapepipe"),
            "sp_validation": pc.Checkout(pc.export_ref(spv_dir, tested_spv_sha, tmp_path / "spv-tested"), repo="sp_validation"),
        }
        edge_repos = {
            "shapepipe": pc.Checkout(pc.export_ref(sp_dir, sp_edge_ref, tmp_path / "sp-edge"), repo="shapepipe"),
            "sp_validation": pc.Checkout(pc.export_ref(spv_dir, spv_edge_ref, tmp_path / "spv-edge"), repo="sp_validation"),
        }

        steps_list: list[dict] = steps_doc["steps"]
        step_num = {s["id"]: i + 1 for i, s in enumerate(steps_list)}
        step_names = {s["id"]: s["name"] for s in steps_list}
        pkg_roles: dict[str, str] = steps_doc.get("packages") or {}
        prog_roles: dict[str, str] = steps_doc.get("programs") or {}
        utilities: dict[str, str] = steps_doc.get("utilities") or {}
        absent_spec: list[dict] = steps_doc.get("absent") or []

        # Identify rules shared across multiple steps (e.g. tile_photometry).
        rule_counts: dict[tuple[str, str], int] = {}
        for step in steps_list:
            repo = step.get("repo", "shapepipe")
            for r in step.get("rules") or []:
                rule_counts[(repo, r)] = rule_counts.get((repo, r), 0) + 1

        step_meta: dict[str, dict] = {}
        own_pkg_to_steps: dict[str, list[str]] = {}
        all_pkg_to_steps: dict[str, list[str]] = {}
        own_prog_to_steps: dict[str, list[str]] = {}
        all_prog_to_steps: dict[str, list[str]] = {}

        for step in steps_list:
            sid = step["id"]
            repo = step.get("repo", "shapepipe")
            co = edge_repos[repo]
            rules = step.get("rules") or []
            files = step.get("files") or []
            shared = {r for r in rules if rule_counts.get((repo, r), 0) > 1}

            failed_checks: list[dict] = []
            for c, ok, detail in chk.evaluate_all(step.get("checks") or [], edge_repos, repo):
                if not ok:
                    failed_checks.append({"scope": "step", "check": c, "detail": detail})

            choice_failures: list[list[str]] = []
            for ch in step.get("choices") or []:
                cfails = []
                for c, ok, detail in chk.evaluate_all(ch.get("checks") or [], edge_repos, repo):
                    if not ok:
                        cfails.append(detail)
                        failed_checks.append({"scope": f"choice:{ch['name']}", "check": c, "detail": detail})
                choice_failures.append(cfails)

            # Own sources (excluding shared utilities like file_io.py / str_handler.py).
            own_files, own_outside = co.step_own_sources(files, rules, shared_rules=shared)
            own_pkgs = sorted(own_outside)
            for p in own_pkgs:
                if sid not in own_pkg_to_steps.setdefault(p, []):
                    own_pkg_to_steps[p].append(sid)

            own_progs = sorted(co.programs(own_files))
            for prog in own_progs:
                if sid not in own_prog_to_steps.setdefault(prog, []):
                    own_prog_to_steps[prog].append(sid)

            # Full reachability across rule entries (for absent verification and modules list).
            entries: list[str] = []
            modules: list[str] = []
            for r in rules:
                entries.extend(co.rule_entries(r))
                modules.extend(co.rule_modules(r))
            if not entries:
                entries = [f for f in files if f.endswith(".py")]
            full_files, full_outside = co.reachable(entries)
            for p in full_outside:
                if sid not in all_pkg_to_steps.setdefault(p, []):
                    all_pkg_to_steps[p].append(sid)
            for prog in co.programs(full_files):
                if sid not in all_prog_to_steps.setdefault(prog, []):
                    all_prog_to_steps[prog].append(sid)

            read_at = str(step.get("read_at") or "")
            since_read, read_at_found = _safe_commits_touching(repo_dirs[repo], read_at, edge_info[repo]["sha"], files)
            since_tested, _ = _safe_commits_touching(
                repo_dirs[repo], tested_info[repo]["sha"], edge_info[repo]["sha"], files
            )

            step_meta[sid] = {
                "id": sid,
                "repo": repo,
                "read_at": read_at,
                "read_at_found": read_at_found,
                "stale": bool(failed_checks),
                "failed_checks": failed_checks,
                "choice_failures": choice_failures,
                "modules": list(dict.fromkeys(modules)),
                "own_outside_packages": own_pkgs,
                "outside_packages": sorted(full_outside),
                "programs": own_progs,
                "commits_since_read": since_read[:5],
                "commits_since_read_total": len(since_read),
                "changed_since_tested": bool(since_tested),
                "commits_since_tested_total": len(since_tested),
            }

        # Evaluate requests against tested and edge.
        req_records: list[dict] = []
        for req in asked_doc:
            tested_state, _ = chk.request_state(req, tested_repos)
            edge_state, edge_res = chk.request_state(req, edge_repos)
            all_checks = (req.get("checks") or []) + (req.get("part") or [])
            hand_checks = [f"Entered by hand: {c['hand']}" if "hand" in c else f"Still missing: {c['open']}" for c in all_checks if chk.is_hand(c)]
            req_records.append(
                {
                    "id": req["id"],
                    "step": req.get("step", ""),
                    "what": req["what"],
                    "note": req.get("note", ""),
                    "decided": req.get("decided", ""),
                    "before": _norm_before(req.get("before")),
                    "tested": tested_state,
                    "edge": edge_state,
                    "hand": bool(hand_checks),
                    "hand_reason": "; ".join(hand_checks),
                    "failed_checks_edge": [detail for _, ok, detail in edge_res if not ok],
                }
            )

    # Render lanes.
    lanes_by_id: dict[str, list[dict]] = {}
    for s in steps_list:
        lanes_by_id.setdefault(s["lane"], []).append(s)

    # Five cards a row on a wide screen. A lane's head stands above its cards, and `--row` puts heads and cards in order there;
    # a narrow screen follows the order of the document.
    lanes_html = [_render_io("Inputs", steps_doc["inputs"]), '<section class="steps wide"><h2>Steps</h2>']
    per_row, idx = 5, 0
    for lane in steps_doc["lanes"]:
        lsteps = lanes_by_id.get(lane["id"], [])
        buf = []
        for k, step in enumerate(lsteps):
            row, col = divmod(idx, per_row)
            idx += 1
            if k == 0 or col == 0:
                # The last lane's head reaches the end of the row, so that no card slips in beside it.
                left = len(steps_list) if lane is steps_doc["lanes"][-1] else len(lsteps) - k
                buf.append(_lane_head(lane, row, min(per_row - col, left), continued=k > 0))
            sid = step["id"]
            meta = step_meta[sid]
            sinfo = stamps_meta.get(sid) or {}
            alt = sinfo.get("alt") or ""
            takes_ids = sorted({x for it in (step.get("takes") or []) for x in (it.get("steps") or []) if x in step_num})
            gives_ids = sorted({x for it in (step.get("gives") or []) for x in (it.get("steps") or []) if x in step_num})
            cls = "step"
            if col == per_row - 1 or idx == len(steps_list):
                cls += " last"
            if meta["stale"]:
                cls += " stale"
            kind = step["code"]["kind"]
            stale_html = (
                '<span class="stale-note">The newest code no longer matches this text.</span>'
                if meta["stale"]
                else ""
            )
            buf.append(
                f'<a class="{cls}" id="{_esc(sid)}" href="#{_esc(sid)}" style="--row:{2 * row + 1}" '
                f'aria-expanded="false" aria-controls="panel-{_esc(sid)}" '
                f'data-takes="{_esc(",".join(takes_ids))}" data-gives="{_esc(",".join(gives_ids))}">'
                f'<span class="stamp"><img src="pipeline/stamps/{_esc(sid)}.webp" alt="{_esc(alt)}"></span>'
                f'<span class="card-body">'
                f'<h3 id="step-h-{_esc(sid)}"><b>{step_num[sid]}</b><span>{fmt_text(step["name"])}</span></h3>'
                f'<p>{fmt_text(step["card"])}</p>'
                f'<span class="code {_esc(kind)}">{_code_svg(kind)}{fmt_text(step["code"]["label"])}</span>'
                f'<span class="was">v2.0.1: {fmt_text(step["before"])}</span>'
                f"{stale_html}"
                f"</span></a>"
            )
            buf.append(_render_step_panel(step, meta, step_num, edge_info, tested_tag, sinfo, utilities, row=2 * row + 1))
        lanes_html.append("".join(buf))
    lanes_html += ["</section>", _render_io("Outputs", steps_doc["outputs"])]

    # Compact "Outside code" section (~10 lines).
    test_step_id = "test" if "test" in step_num else steps_list[-1]["id"]
    catalog_pkg_items: list[str] = []
    test_only_items: list[str] = []
    base_loaded: set[str] = set()
    packages_json: dict[str, dict] = {}

    for pkg in sorted(own_pkg_to_steps):
        sids = own_pkg_to_steps[pkg]
        if pkg not in BASE_PACKAGES:
            role = pkg_roles.get(pkg, "").strip()
            packages_json[pkg] = {"steps": sids, "role": role}
            if sids == [test_step_id]:
                short_role = role.rstrip(".")
                if short_role:
                    test_only_items.append(f"<code>{_esc(pkg)}</code> ({fmt_text(short_role)})")
                else:
                    test_only_items.append(f"<code>{_esc(pkg)}</code>")
            else:
                links = _step_num_links(sids, step_num, step_names)
                role_html = f" {fmt_text(role.rstrip('.'))}" if role else ""
                catalog_pkg_items.append(
                    f'<li><b><code>{_esc(pkg)}</code></b>{role_html} <span class="pkg-steps">({links})</span></li>'
                )
        else:
            base_loaded.add(pkg)
    for pkg in all_pkg_to_steps:
        if pkg in BASE_PACKAGES:
            base_loaded.add(pkg)

    # Programs sentence: science programs vs file/job utilities.
    sci_progs = {p: sids for p, sids in own_prog_to_steps.items() if p not in utilities}
    if sci_progs:
        prog_bits = []
        for prog in sorted(sci_progs):
            sids = sci_progs[prog]
            links = _step_num_links(sids, step_num, step_names)
            role = prog_roles.get(prog, "").strip().rstrip(".")
            if role:
                prog_bits.append(f"<code>{_esc(prog)}</code> ({fmt_text(role)}; {links})")
            else:
                prog_bits.append(f"<code>{_esc(prog)}</code> ({links})")
        programs_p = f'<p class="out-line"><b>Outside programs started:</b> {", ".join(prog_bits)}.</p>'
    else:
        programs_p = '<p class="out-line">No step starts an outside program for its science.</p>'

    util_labels: list[str] = []
    for prog, desc in utilities.items():
        if prog not in own_prog_to_steps and prog not in all_prog_to_steps:
            continue
        label = desc if desc and desc[0].isupper() else prog
        if label not in util_labels:
            util_labels.append(label)
    util_p = (
        f'<p class="util-line">For files and jobs the pipeline uses {_join_and([_esc(u) for u in util_labels])}.</p>'
        if util_labels
        else ""
    )

    # Tests-only line.
    test_only_p = ""
    if test_only_items:
        tnum = step_num[test_step_id]
        test_only_p = (
            f'<p class="out-line"><b>Tests only (<a class="step-ref" href="#{_esc(test_step_id)}">{tnum}</a>):</b> '
            f"{', '.join(test_only_items)}.</p>"
        )

    # Computed "No step loads or starts:" line from `absent:`.
    absent_confirmed: list[str] = []
    absent_found: list[dict] = []
    for entry in absent_spec:
        name = entry["name"]
        hit_pkgs = [p for p in (entry.get("packages") or []) if p in all_pkg_to_steps]
        hit_progs = [p for p in (entry.get("programs") or []) if p in all_prog_to_steps]
        if hit_pkgs or hit_progs:
            hit_steps = sorted(
                {s for p in hit_pkgs for s in all_pkg_to_steps[p]}
                | {s for p in hit_progs for s in all_prog_to_steps[p]},
                key=lambda s: step_num.get(s, 99),
            )
            absent_found.append({"name": name, "packages": hit_pkgs, "programs": hit_progs, "steps": hit_steps})
        else:
            absent_confirmed.append(name)

    absent_p = (
        f'<p class="out-line"><b>No step loads or starts:</b> {", ".join(fmt_text(n) for n in absent_confirmed)}.</p>'
        if absent_confirmed
        else ""
    )

    preferred_order = ["numpy", "scipy", "astropy"]
    base_sorted = [p for p in preferred_order if p in base_loaded] + sorted(p for p in base_loaded if p not in preferred_order)
    base_p = (
        f'<p class="pkgs-base">Also loaded for numerics, plotting, utilities and file formats: '
        f"{', '.join(f'<code>{_esc(p)}</code>' for p in base_sorted)}.</p>"
        if base_sorted
        else ""
    )

    pkg_list_html = f'<ul class="pkg-grid wide">{"".join(catalog_pkg_items)}</ul>' if catalog_pkg_items else ""
    outside_section = f'<section class="outside-code wide"><h2>Outside code</h2>{programs_p}{util_p}{pkg_list_html}{test_only_p}{absent_p}{base_p}</section>'

    # Requests grouped: Not in (without decided), In part, New since tag, In tag (2 cols), Decided otherwise.
    g_not = [r for r in req_records if r["edge"] == "not" and not r["decided"]]
    g_part = [r for r in req_records if r["edge"] == "part"]
    g_new = [r for r in req_records if r["edge"] == "in" and r["tested"] != "in"]
    g_in = [r for r in req_records if r["edge"] == "in" and r["tested"] == "in"]
    g_decided = [r for r in req_records if r["edge"] == "not" and r["decided"]]

    summary_clauses: list[str] = []
    if g_in:
        summary_clauses.append(
            f"{len(g_in)} {'is' if len(g_in) == 1 else 'are'} in the tested version <code>{_esc(tested_tag)}</code>"
        )
    if g_new:
        summary_clauses.append(f"{len(g_new)} came in since")
    if g_part:
        summary_clauses.append(f"{len(g_part)} {'is' if len(g_part) == 1 else 'are'} in part")
    if g_not:
        summary_clauses.append(f"{len(g_not)} {'is' if len(g_not) == 1 else 'are'} not in")
    if g_decided:
        summary_clauses.append(f"{len(g_decided)} {'was' if len(g_decided) == 1 else 'were'} decided otherwise")
    if len(summary_clauses) > 1:
        summary_body = ", ".join(summary_clauses[:-1]) + f", and {summary_clauses[-1]}"
    elif summary_clauses:
        summary_body = summary_clauses[0]
    else:
        summary_body = "none are listed"
    req_intro = (
        f"<p>Of {len(req_records)} requests, {summary_body}. "
        "The two right columns are computed from the code each time this page is built.</p>"
    )

    asks_buf = [
        '<div class="asks wide">',
        f'<div class="row head"><div></div><div>v2.0.1</div><div>{_esc(tested_tag)}, tested</div><div>newest code</div></div>',
    ]
    for title, group in (
        ("Not in", g_not),
        ("In part", g_part),
        (f"New since {tested_tag}", g_new),
    ):
        if group:
            asks_buf.append(f"<h3>{_esc(title)} ({len(group)})</h3>")
            asks_buf.extend(_render_request_row(r, step_num, tested_tag) for r in group)

    if g_in:
        asks_buf.append(f'<details class="fold" open><summary><h3>In {_esc(tested_tag)} ({len(g_in)})</h3></summary>')
        mini_head = f'<div class="row mini-head"><div></div><div>v2.0.1</div><div>{_esc(tested_tag)}</div><div>newest</div></div>'
        mini_head2 = f'<div class="row mini-head second"><div></div><div>v2.0.1</div><div>{_esc(tested_tag)}</div><div>newest</div></div>'
        asks_buf.append('<div class="asks-two">')
        asks_buf.append(mini_head)
        if len(g_in) > 1:
            asks_buf.append(mini_head2)
        asks_buf.extend(_render_request_row(r, step_num, tested_tag, compact=True) for r in g_in)
        asks_buf.append("</div></details>")

    if g_decided:
        asks_buf.append(f'<details class="fold" open><summary><h3>Decided otherwise ({len(g_decided)})</h3></summary>')
        asks_buf.extend(_render_request_row(r, step_num, tested_tag) for r in g_decided)
        asks_buf.append("</details>")

    asks_buf.append("</div>")

    pictures = ("The pictures follow one patch of sky that a satellite crossed during one exposure. Its trail is masked in step 1, "
                "is still there in the coadds of steps 3 and 4, which are made elsewhere, and is gone from the shapes in step 6.")
    live_html = (
        f'<p class="live" data-sp-sha="{_esc(edge_sp_info["sha"])}" data-spv-sha="{_esc(edge_spv_info["sha"])}">'
        f"<i></i><span>Read from ShapePipe at "
        f'<a href="{_esc(_gh_commit("shapepipe", edge_sp_info["sha"]))}">{_esc(edge_sp_info["short"])}</a> '
        f'of {_esc(_fmt_utc(edge_sp_info["date"]))}, and sp_validation at '
        f'<a href="{_esc(_gh_commit("sp_validation", edge_spv_info["sha"]))}">{_esc(edge_spv_info["short"])}</a> '
        f'of {_esc(_fmt_utc(edge_spv_info["date"]))}. <span class="live-check"></span></span></p>'
    )

    body = (
        "<h1>Pipeline</h1>"
        f'<p class="lede">Nine steps take UNIONS images to a calibrated shear catalog. {pictures} Choose a step to see how it works, which choices were made and what code runs.</p>'
        f"{live_html}"
        f'<div class="legend code-key wide">'
        f'<span class="code ours">{_code_svg("ours")}written for UNIONS</span>'
        f'<span class="code after">{_code_svg("after")}written for UNIONS, following a published method</span>'
        f'<span class="code outside">{_code_svg("outside")}outside package</span></div>'
        f"{''.join(lanes_html)}"
        "<h2>Requests and their state</h2>"
        f"{req_intro}"
        f"{''.join(asks_buf)}"
        f"{outside_section}"
        "<h2>How this page stays current</h2>"
        "<p>GitHub rebuilds this page within half an hour of a change to the code. Each statement about a step is tied to checks on the code. If one fails, the step says so until its text is corrected. Each step also names the commit at which its text was last read.</p>"
    )

    (out_root / "pipeline.css").write_text((HERE / "pipeline.css").read_text(encoding="utf-8"), encoding="utf-8")

    import build as site_build

    prev_site = site_build.site
    site_build.site = out_root
    try:
        write_site_page(
            "pipeline.html",
            "Pipeline | UNIONS weak lensing",
            "pipeline.html",
            body=body,
            extra_head='<link rel="stylesheet" href="pipeline.css">',
            main_class="pipe",
            after_main="\n" + PIPELINE_JS,
            footer_by="Claude Opus and Gemini Neon",
        )
    finally:
        site_build.site = prev_site

    report = {
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "site_inputs_sha": inputs_sha,
        "tested": {
            "tag": tested_tag,
            "shapepipe": tested_sp_info,
            "sp_validation": tested_spv_info,
        },
        "edge": {
            "shapepipe": edge_sp_info,
            "sp_validation": edge_spv_info,
        },
        "steps": [
            {k: v for k, v in step_meta[s["id"]].items() if k != "choice_failures"}
            for s in steps_list
        ],
        "programs": {p: sorted(sids, key=lambda s: step_num.get(s, 99)) for p, sids in sorted(own_prog_to_steps.items())},
        "packages": packages_json,
        "absent": {
            "confirmed": absent_confirmed,
            "found": absent_found,
        },
        "requests": req_records,
    }
    (out_root / "pipeline.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build pipeline.html and pipeline.json from repository clones.")
    ap.add_argument("--shapepipe", help="Path to ShapePipe git clone")
    ap.add_argument("--sp-validation", help="Path to sp_validation git clone")
    ap.add_argument("--steps", type=Path, help="Path to steps.yaml")
    ap.add_argument("--asked", type=Path, help="Path to asked.yaml")
    ap.add_argument("--stamps", type=Path, help="Path to stamps.json")
    ap.add_argument("--out", type=Path, help="Output directory (defaults to site root)")
    ap.add_argument("--inputs-hash", action="store_true", help="Print site inputs hash and exit")
    args = ap.parse_args(argv)
    if args.inputs_hash:
        print(site_inputs_hash(steps_path=args.steps, asked_path=args.asked, stamps_path=args.stamps))
        return 0
    if not args.shapepipe or not args.sp_validation:
        ap.error("--shapepipe and --sp-validation are required unless --inputs-hash is set")
    build(
        args.shapepipe,
        args.sp_validation,
        steps_path=args.steps,
        asked_path=args.asked,
        stamps_path=args.stamps,
        out_dir=args.out,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
