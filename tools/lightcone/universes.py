"""Write the universes of each analysis into the landing page.

    python universes.py <index.html> <name>=<astra.yaml>...

Replaces the <dl> that follows the `<!-- universes: ... -->` marker with one
entry per universe, labelled by the analysis that declares it.
"""

import html
import re
import sys

import yaml

page, *specs = sys.argv[1:]
rows = []
for spec in specs:
    name, path = spec.split("=", 1)
    for uid, u in (yaml.safe_load(open(path)).get("universes") or {}).items():
        first = " ".join((u.get("description") or "").split()).split(". ")[0]
        first = re.split(r": | \(", first)[0] if len(first) > 200 else first
        about = f" &mdash; {html.escape(first.rstrip('.'))}." if first else ""
        rows.append(
            f"    <dt>{uid}</dt>\n    <dd><b>{html.escape(u.get('label', uid))}</b>{about} "
            f'<span class="where">{name}</span></dd>\n'
        )
with open(page) as f:
    text = f.read()
text = re.sub(
    r"(<!-- universes:[^>]*-->\n).*?(  </dl>)",
    lambda m: m[1] + "".join(rows) + m[2],
    text,
    flags=re.S,
)
with open(page, "w") as f:
    f.write(text)
