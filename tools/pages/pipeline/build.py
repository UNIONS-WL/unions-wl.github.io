"""Build pipeline.html and pipeline.json from ShapePipe and sp_validation checkouts.

    python tools/pages/pipeline/build.py --shapepipe DIR --sp-validation DIR
"""
from __future__ import annotations

import argparse
import html
import json
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import yaml

HERE = Path(__file__).parent
PAGES_DIR = HERE.parent
SITE_DIR = PAGES_DIR.parent.parent

if str(PAGES_DIR) not in sys.path:
    sys.path.insert(0, str(PAGES_DIR))

from build import page as write_site_page  # noqa: E402

try:
    from . import checks as chk
    from . import code as pc
except ImportError:
    import checks as chk
    import code as pc

GH_REPOS = {
    "shapepipe": "CosmoStat/shapepipe",
    "sp_validation": "CosmoStat/sp_validation",
}

# Base numerical, plotting and file-format libraries summarized in one sentence
# unless steps.yaml assigns them a science role under `packages:`.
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


def _esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def _code_svg(kind: str) -> str:
    return f'<svg viewBox="0 0 12 12" aria-hidden="true">{CODE_ICONS[kind]}</svg>'


def _mark_svg(state: str, col_label: str) -> str:
    label, body = MARKS[state]
    return f'<svg viewBox="0 0 16 16" role="img" aria-label="{_esc(col_label)}: {label}"><title>{_esc(col_label)}: {label}</title>{body}</svg>'


def _resolve_edge_ref(repo_dir: Path) -> str:
    for ref in ("HEAD", "refs/remotes/origin/edge", "refs/heads/edge"):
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
        return pc.commits_touching(repo_dir, since_ref, until_ref, files), True
    except subprocess.CalledProcessError:
        return [], False


def _render_io_box(title: str, items: list[dict]) -> str:
    lis = "".join(f"<li><b>{_esc(it['name'])}</b> {_esc(it['text'])}</li>" for it in items)
    return f'<div class="inputs"><h3>{_esc(title)}</h3><ul>{lis}</ul></div>'


def _render_refs(items: list[dict], step_num: dict[str, int]) -> str:
    parts = []
    for it in items:
        text = _esc(it["what"])
        steps = it.get("steps") or []
        if steps:
            links = [f'<a class="step-ref" href="#{_esc(sid)}">{step_num[sid]}</a>' for sid in steps if sid in step_num]
            if links:
                joined = ", ".join(links[:-1]) + " and " + links[-1] if len(links) > 1 else links[0]
                text = f"{text} ({joined})"
        parts.append(text)
    return "<p>" + "; ".join(parts) + "</p>" if parts else "<p>None</p>"


def _render_step_panel(
    step: dict,
    meta: dict,
    step_num: dict[str, int],
    edge_info: dict[str, dict],
    tested_tag: str,
    stamp_info: dict,
    pkg_roles: dict[str, str],
) -> str:
    sid = step["id"]
    repo = step.get("repo", "shapepipe")
    sha = edge_info[repo]["sha"]

    # Left column: text, failure notice (if stale), choices.
    paras = [p.strip() for p in str(step.get("text") or "").split("\n\n") if p.strip()]
    txt_html = "".join(f"<p>{_esc(p)}</p>" for p in paras)

    if meta["failed_checks"]:
        unique_details = list(dict.fromkeys(f["detail"] for f in meta["failed_checks"]))
        flist = "".join(f"<li>{_esc(d)}</li>" for d in unique_details)
        txt_html += (
            '<div class="stale-panel"><b>The newest code no longer matches this text.</b>'
            f"<ul>{flist}</ul></div>"
        )

    choices_html = ""
    if step.get("choices"):
        choices_html = "<h4>Choices in force</h4>"
        for ch, ch_fails in zip(step["choices"], meta["choice_failures"]):
            cls = "choice stale" if ch_fails else "choice"
            fail_note = (
                "".join(f'<span class="fail-msg">Check failed: {_esc(d)}</span>' for d in ch_fails)
                if ch_fails
                else ""
            )
            choices_html += (
                f'<div class="{cls}"><b>{_esc(ch["name"])}</b>'
                f'<span>{_esc(ch["why"])}</span>{fail_note}</div>'
            )

    # Right column: takes, gives, code, evidence, stamp caption, state of this text.
    takes_html = _render_refs(step.get("takes") or [], step_num)
    gives_html = _render_refs(step.get("gives") or [], step_num)

    files = step.get("files") or []
    files_ul = (
        "<ul>"
        + "".join(
            f'<li><a href="{_esc(_gh_blob(repo, sha, f))}"><code>{_esc(_short_file(f))}</code></a></li>'
            for f in files
        )
        + "</ul>"
        if files
        else ""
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
    sci_pkgs = [p for p in meta["outside_packages"] if p in pkg_roles or p not in BASE_PACKAGES]
    if sci_pkgs:
        code_bits.append("Outside packages: " + ", ".join(f"<code>{_esc(p)}</code>" for p in sci_pkgs) + ".")
    code_p = f"<p>{' '.join(code_bits)}</p>" if code_bits else ""

    ev_html = ""
    if step.get("evidence"):
        ev_links = ", ".join(f'<a href="{_esc(e["href"])}">{_esc(e["name"])}</a>' for e in step["evidence"])
        ev_html = f"<h4>Evidence</h4><p>{ev_links}</p>"

    cap_html = ""
    if stamp_info.get("caption"):
        cap_html = f"<h4>Stamp</h4><p>{_esc(stamp_info['caption'])}</p>"

    # State of this text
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
        f'<section class="panel" id="panel-{_esc(sid)}" role="region" aria-labelledby="step-h-{_esc(sid)}">'
        f'<div class="txt">{txt_html}{choices_html}</div>'
        f'<div class="fact">'
        f"<h4>Takes</h4>{takes_html}"
        f"<h4>Gives</h4>{gives_html}"
        f"<h4>Code</h4>{files_ul}{code_p}"
        f"{ev_html}{cap_html}"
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
        note_bits.append(req["note"])
    if req.get("decided"):
        note_bits.append(f"Decided otherwise: {req['decided']}")
    if req["hand"] and req.get("hand_reason"):
        note_bits.append(f"Entered by hand: {req['hand_reason']}")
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
                f"<details><summary>{_esc(req['what'])}{hand_badge}</summary>"
                f"<p>{_esc(full_note)}</p></details></div>"
            )
        else:
            body = f'<div class="req-title">{num_link}<b>{_esc(req["what"])}</b>{hand_badge}</div>'
        return f'<div class="row">{body}{marks_html}</div>'

    note_p = f"<p>{_esc(full_note)}</p>" if full_note else ""
    return f'<div class="row"><div>{num_link}<b>{_esc(req["what"])}</b>{hand_badge}{note_p}</div>{marks_html}</div>'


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
    out.textContent=ok&&ahead>0
      ?`Newest code is ${ahead} commit${ahead===1?'':'s'} ahead; this page follows within half an hour.`
      :'Newest code is ahead; this page follows within half an hour.';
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
    sp_dir = Path(shapepipe_dir).resolve()
    spv_dir = Path(sp_validation_dir).resolve()
    out_root = Path(out_dir).resolve() if out_dir else SITE_DIR

    steps_doc = yaml.safe_load((steps_path or HERE / "steps.yaml").read_text(encoding="utf-8"))
    asked_doc = yaml.safe_load((asked_path or HERE / "asked.yaml").read_text(encoding="utf-8")) or []
    stamps_file = stamps_path or (HERE / "stamps.json")
    stamps_meta = json.loads(stamps_file.read_text(encoding="utf-8")) if stamps_file.is_file() else {}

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
        pkg_roles: dict[str, str] = steps_doc.get("packages") or {}

        # Evaluate steps against edge and compute reachable packages & git history.
        step_meta: dict[str, dict] = {}
        pkg_to_steps: dict[str, list[str]] = {}

        for step in steps_list:
            sid = step["id"]
            repo = step.get("repo", "shapepipe")
            co = edge_repos[repo]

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

            entries: list[str] = []
            modules: list[str] = []
            for r in step.get("rules") or []:
                entries.extend(co.rule_entries(r))
                modules.extend(co.rule_modules(r))
            if not entries:
                entries = [f for f in (step.get("files") or []) if f.endswith(".py")]
            _, outside = co.reachable(entries)
            outside_pkgs = sorted(outside)
            for p in outside_pkgs:
                if sid not in pkg_to_steps.setdefault(p, []):
                    pkg_to_steps[p].append(sid)

            files = step.get("files") or []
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
                "outside_packages": outside_pkgs,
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
            hand_checks = [c["hand"] for c in all_checks if chk.is_hand(c)]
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

    lanes_html = []
    lanes_spec = steps_doc["lanes"]
    for li, lane in enumerate(lanes_spec):
        lid = lane["id"]
        lsteps = lanes_by_id.get(lid, [])
        buf = [f'<section class="lane wide"><h2>{_esc(lane["name"])} <span>{_esc(lane.get("note", ""))}</span></h2>']
        if li == 0 and steps_doc.get("inputs"):
            buf.append(_render_io_box("What comes in", steps_doc["inputs"]))
        for idx, step in enumerate(lsteps):
            sid = step["id"]
            meta = step_meta[sid]
            sinfo = stamps_meta.get(sid) or {}
            alt = sinfo.get("alt") or ""
            takes_ids = sorted({x for it in (step.get("takes") or []) for x in (it.get("steps") or []) if x in step_num})
            gives_ids = sorted({x for it in (step.get("gives") or []) for x in (it.get("steps") or []) if x in step_num})
            cls = "step"
            if idx == len(lsteps) - 1:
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
                f'<a class="{cls}" id="{_esc(sid)}" href="#{_esc(sid)}" '
                f'aria-expanded="false" aria-controls="panel-{_esc(sid)}" '
                f'data-takes="{_esc(",".join(takes_ids))}" data-gives="{_esc(",".join(gives_ids))}">'
                f'<span class="stamp"><img src="pipeline/stamps/{_esc(sid)}.webp" alt="{_esc(alt)}"></span>'
                f'<span class="card-body">'
                f'<h3 id="step-h-{_esc(sid)}"><b>{step_num[sid]}</b>{_esc(step["name"])}</h3>'
                f'<p>{_esc(step["card"])}</p>'
                f'<span class="code {_esc(kind)}">{_code_svg(kind)}{_esc(step["code"]["label"])}</span>'
                f'<span class="was">v2.0.1: {_esc(step["before"])}</span>'
                f"{stale_html}"
                f"</span></a>"
            )
            buf.append(_render_step_panel(step, meta, step_num, edge_info, tested_tag, sinfo, pkg_roles))
        if li == len(lanes_spec) - 1 and steps_doc.get("outputs"):
            buf.append(_render_io_box("What comes out", steps_doc["outputs"]))
        buf.append("</section>")
        lanes_html.append("".join(buf))

    # Outside code in the survey table.
    sci_rows = []
    base_loaded = []
    packages_json: dict[str, dict] = {}
    for pkg in sorted(pkg_to_steps):
        sids = pkg_to_steps[pkg]
        if pkg in pkg_roles or pkg not in BASE_PACKAGES:
            role = pkg_roles.get(pkg, "")
            packages_json[pkg] = {"steps": sids, "role": role}
            step_links = ", ".join(
                f'<a class="step-ref" href="#{_esc(s)}">{step_num[s]}&nbsp;{_esc(next(x["name"] for x in steps_list if x["id"] == s))}</a>'
                for s in sids
            )
            sci_rows.append(f"<tr><td><code>{_esc(pkg)}</code></td><td>{step_links}</td><td>{_esc(role)}</td></tr>")
        else:
            base_loaded.append(pkg)

    preferred_order = ["numpy", "scipy", "astropy"]
    base_sorted = [p for p in preferred_order if p in base_loaded] + sorted(p for p in base_loaded if p not in preferred_order)
    outside_section = ""
    if sci_rows or base_sorted:
        table_html = (
            '<div class="scroll wide"><table class="pkgs"><thead><tr><th>Package</th><th>Steps</th><th>Role</th></tr></thead>'
            f"<tbody>{''.join(sci_rows)}</tbody></table></div>"
            if sci_rows
            else ""
        )
        base_p = (
            f'<p class="pkgs-base">Numerical, plotting and file-format libraries also loaded: '
            f"{', '.join(f'<code>{_esc(p)}</code>' for p in base_sorted)}.</p>"
            if base_sorted
            else ""
        )
        outside_section = f"<h2>Outside code in the survey</h2>{table_html}{base_p}"

    # Requests grouped: not in, in part, new since tested, in tested (last in two columns, notes on click).
    g_not = [r for r in req_records if r["edge"] == "not"]
    g_part = [r for r in req_records if r["edge"] == "part"]
    g_new = [r for r in req_records if r["edge"] == "in" and r["tested"] != "in"]
    g_in = [r for r in req_records if r["edge"] == "in" and r["tested"] == "in"]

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
        asks_buf.append(f"<h3>In {_esc(tested_tag)} ({len(g_in)})</h3>")
        mini_head = f'<div class="row mini-head"><div></div><div>v2.0.1</div><div>{_esc(tested_tag)}</div><div>newest</div></div>'
        mini_head2 = f'<div class="row mini-head second"><div></div><div>v2.0.1</div><div>{_esc(tested_tag)}</div><div>newest</div></div>'
        asks_buf.append('<div class="asks-two">')
        asks_buf.append(mini_head)
        if len(g_in) > 1:
            asks_buf.append(mini_head2)
        asks_buf.extend(_render_request_row(r, step_num, tested_tag, compact=True) for r in g_in)
        asks_buf.append("</div>")
    asks_buf.append("</div>")

    # Live status line under the lede.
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
        '<p class="lede">Nine steps take UNIONS images to a calibrated shear catalog. The pictures follow one patch of sky through them. Choose a step to see how it works, which choices were made and what code runs.</p>'
        f"{live_html}"
        f'<div class="legend code-key wide">'
        f'<span class="code ours">{_code_svg("ours")}written for UNIONS</span>'
        f'<span class="code after">{_code_svg("after")}written for UNIONS after a published method</span>'
        f'<span class="code outside">{_code_svg("outside")}outside package</span></div>'
        f"{''.join(lanes_html)}"
        f"{outside_section}"
        "<h2>Requests and their state</h2>"
        "<p>A mark is filled where the code does what was asked. The two right columns are computed from the code each time this page is built.</p>"
        f"{''.join(asks_buf)}"
        "<h2>How this page stays current</h2>"
        "<p>The page is rebuilt from the code twice an hour when ShapePipe or sp_validation has moved. Each statement about a step is tied to a check on the code. If a check fails, the step says so here until its text is corrected.</p>"
    )

    # Copy pipeline.css alongside pages.css and write pipeline.html via shared page().
    (out_root / "pipeline.css").write_text((HERE / "pipeline.css").read_text(encoding="utf-8"), encoding="utf-8")

    # Temporarily redirect build.site if out_dir differs from SITE_DIR.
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
        "packages": packages_json,
        "requests": req_records,
    }
    (out_root / "pipeline.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build pipeline.html and pipeline.json from repository clones.")
    ap.add_argument("--shapepipe", required=True, help="Path to ShapePipe git clone")
    ap.add_argument("--sp-validation", required=True, help="Path to sp_validation git clone")
    ap.add_argument("--steps", type=Path, help="Path to steps.yaml")
    ap.add_argument("--asked", type=Path, help="Path to asked.yaml")
    ap.add_argument("--stamps", type=Path, help="Path to stamps.json")
    ap.add_argument("--out", type=Path, help="Output directory (defaults to site root)")
    args = ap.parse_args(argv)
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
