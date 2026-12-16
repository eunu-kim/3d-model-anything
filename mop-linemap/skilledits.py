"""The edits that turn the upstream skill text into scan-to-cad, one verdict each.
  python mop-linemap/skilledits.py <port_skill.py> show     numbered edits, upstream text and our text
  python mop-linemap/skilledits.py <port_skill.py> check    mop-linemap/maps/skill-edits.tsv: n, kind, note; exit 1 on a fault
Kinds: THREE  the upstream words name Three.js or a .ts file, ours say the same thing for build123d, cad or a .py file
       EXTRA  ours says something upstream does not say. note = our words that are extra
       LOSS   upstream says something that ours does not say. note = the upstream words that are lost
       BOTH   EXTRA and LOSS. note = both"""
import runpy
import sys
from pathlib import Path

edits = [(f, a, b) for f, pairs in runpy.run_path(sys.argv[1])["EDITS"].items() for a, b in pairs]
sys.stdout.reconfigure(encoding="utf-8")
if sys.argv[2] == "show":
    for n, (f, a, b) in enumerate(edits, 1):
        print(f"--- {n} {f}\nUPSTREAM: {a}\nOURS: {b}")
    sys.exit(0)
rows = [l.split("\t") for l in (Path(__file__).parent / "maps/skill-edits.tsv").read_text(encoding="utf-8").splitlines() if l.strip()]
bad = [] if [r[0] for r in rows] == [str(n) for n in range(1, len(edits) + 1)] else [f"rows must be 1..{len(edits)} in order"]
for r in rows:
    if len(r) != 3 or r[1] not in {"THREE", "EXTRA", "LOSS", "BOTH"} or (r[1] != "THREE" and len(r[2]) < 10):
        bad.append(f"row {r[0]}: three columns, a known kind, and words in the note")
print(f"{len(rows)} rows, {len(bad)} faults", *bad, sep="\n")
sys.exit(1 if bad else 0)
