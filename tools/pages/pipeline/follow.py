#!/usr/bin/env python3
"""Start the site's deploy if the code has moved since the pipeline page was read from it.

A systemd user timer on lensing, `unions-pipeline-page`, runs this every ten minutes. GitHub's own
schedule in .github/workflows/pages.yml does the same, but GitHub skips scheduled runs.

    follow.py --install     writes and starts the timer
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

SITE = "UNIONS-WL/unions-wl.github.io"


def heads(repo, pattern):
    out = subprocess.run(["git", "ls-remote", "--refs", f"https://github.com/CosmoStat/{repo}.git", pattern],
                         capture_output=True, text=True, check=True).stdout
    return {ref.rsplit("/", 1)[1]: sha for sha, ref in (line.split("\t") for line in out.splitlines())}


def follow():
    url = f"https://unions-wl.github.io/pipeline.json?{time.time():.0f}"
    page = json.load(urllib.request.urlopen(url, timeout=60))
    moved = [r for r in ("shapepipe", "sp_validation") if heads(r, "refs/heads/edge")["edge"] != page["edge"][r]["sha"]]
    newest = max(heads("shapepipe", "refs/tags/survey-*"), key=lambda t: int(t.split("-")[1]) if t.split("-")[1].isdigit() else -1)
    if newest != page["tested"]["tag"]:
        moved.append(newest)
    if moved:
        subprocess.run(["gh", "workflow", "run", "pages.yml", "-R", SITE], check=True)
    print("rebuild for " + ", ".join(moved) if moved else "the page has the newest code")


def install():
    units = Path.home() / ".config/systemd/user"
    units.mkdir(parents=True, exist_ok=True)
    (units / "unions-pipeline-page.service").write_text(
        f"[Unit]\nDescription=Rebuild the UNIONS pipeline page when the code has moved\n[Service]\nType=oneshot\n"
        f"Environment=PATH=/usr/local/bin:/usr/bin:/bin:{Path.home()}/.local/bin\nExecStart={sys.executable} {Path(__file__).resolve()}\n")
    (units / "unions-pipeline-page.timer").write_text(
        "[Unit]\nDescription=Every ten minutes: does the UNIONS pipeline page have the newest code?\n"
        "[Timer]\nOnCalendar=*:0/10\n[Install]\nWantedBy=timers.target\n")
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "--user", "enable", "--now", "unions-pipeline-page.timer"], check=True)


install() if "--install" in sys.argv else follow()
