"""Line map: every line of an upstream Three.js file, and the CAD lines that do its work. The check is the rule.

  python mop-linemap/linemap.py show <upstream file>            numbered upstream text (upstream/main)
  python mop-linemap/linemap.py check <upstream file> [...]     exit 1 and one line per fault
  python mop-linemap/linemap.py --cases                         self-check (cases.json)

Map file: mop-linemap/maps/<upstream path with / as __>.tsv, tab separated, no header, one row per range, in order:
  up_start  up_end  kind  cad_path  cad_start  cad_end  note        ('-' for an empty cad_path, cad_start, cad_end)
Kinds:
  NONE    only blank lines, comments, imports, type declarations, brackets
  SAME    no three.js in these upstream lines; the CAD lines do the same with the same values
  CAD     three.js lines; the CAD lines do the same work with build123d or cad
  VIEWER  these lines, or the named viewer lines, run for the CAD room too; cad_path is the viewer file that runs them
  GAP     the CAD side lacks it or gives another result. note starts with 'fix: ' (CAD can do it) or 'limit: ' (CAD or GLB cannot)
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_UP, MAX_CAD = 25, 60
KINDS = {"NONE", "SAME", "CAD", "VIEWER", "GAP"}
TRIVIAL = re.compile(r"^\s*(//.*|/\*.*|\*.*|import\b.*|\}?\s*from\s.*|(export\s+)?(type|interface)\b.*|[\s(){}\[\];,>]*)$")
MEMBER = re.compile(r"^\s*(readonly\s+)?\w+\??:\s*[^=]*;?\s*(//.*)?$|^\s*[\w\s,]+,?\s*$")  # inside a type or a multi-line import
THREE = re.compile(r"\bTHREE\.|three/addons|\bRoundedBoxGeometry\b|\bmergeGeometries\b")
NUM = re.compile(r"(?<![\w.#])(?:0x[0-9a-fA-F]+|\d+\.?\d*(?:e-?\d+)?|\.\d+(?:e-?\d+)?)(?![\w.])")
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")


def strip(text):
    """Code without comments: a number in a comment is not a value."""
    return re.sub(r"/\*.*?\*/|(?<![:'\"])//[^\n]*|(?m:(?<=\s)#\s.*$)", "", text, flags=re.S)


def values(text):
    text = strip(text)
    nums = {float(int(n, 16)) if n.startswith("0x") else float(n) for n in NUM.findall(HEX.sub(" ", text))}
    return nums, {h.lower() for h in HEX.findall(text)}


def has(n, nums):
    return any(abs(m - k) <= 1e-9 * max(1, abs(k)) for m in nums for k in (n, n * 1000))


def check(up, rows, read):
    """up: upstream lines; rows: parsed rows; read(path) -> lines or None. Returns the faults."""
    bad, at, in_decl = [], 1, False
    for i, r in enumerate(rows, 1):
        if len(r) != 7:
            bad.append(f"row {i}: {len(r)} columns, 7 needed")
            continue
        a, b, kind, path, c, d, note = r
        if not (a.isdigit() and b.isdigit()):
            bad.append(f"row {i}: up_start and up_end must be numbers")
            continue
        a, b = int(a), int(b)
        where = f"row {i} ({a}-{b} {kind})"
        if a != at:
            bad.append(f"{where}: starts at {a}, {at} expected")
        if b < a or b > len(up):
            bad.append(f"{where}: range outside the file (1-{len(up)})")
            continue
        at = b + 1
        text = "\n".join(up[a - 1:b])
        if kind not in KINDS:
            bad.append(f"{where}: unknown kind")
            continue
        if kind != "NONE" and b - a + 1 > MAX_UP:
            bad.append(f"{where}: {b - a + 1} lines, {MAX_UP} at most")
        if kind == "NONE":
            for n, line in enumerate(up[a - 1:b], a):
                decl = re.match(r"^\s*(export\s+)?(type|interface)\b|^\s*import\s*(type\s*)?\{", line)
                in_decl = (in_decl or bool(decl)) and not re.match(r"^\s*\}", line)
                if not TRIVIAL.match(line) and not (in_decl and MEMBER.match(line)):
                    bad.append(f"{where}: line {n} is code: {line.strip()[:60]}")
            continue
        in_decl = False
        if kind == "SAME" and THREE.search(strip(text)):
            bad.append(f"{where}: has three.js, so it is CAD, VIEWER or GAP")
        if kind == "GAP":
            if not re.match(r"(fix|limit): \S.{14,}", note):
                bad.append(f"{where}: note must start with 'fix: ' or 'limit: ' and say what is missing")
            continue
        lines = read(path)
        if lines is None:
            bad.append(f"{where}: no file {path}")
            continue
        if not (c.isdigit() and d.isdigit() and 1 <= int(c) <= int(d) <= len(lines)):
            bad.append(f"{where}: {path} has no lines {c}-{d}")
            continue
        c, d = int(c), int(d)
        if d - c + 1 > MAX_CAD:
            bad.append(f"{where}: {d - c + 1} CAD lines, {MAX_CAD} at most")
        cad = "\n".join(lines[c - 1:d])
        if not strip(cad).strip():
            bad.append(f"{where}: the CAD lines hold no code")
        if kind == "VIEWER":
            if not path.endswith((".ts", ".mjs")):
                bad.append(f"{where}: a VIEWER row names a viewer .ts file")
            continue
        un, uh = values(text)
        cn, ch = values(cad)
        for n in sorted(un):
            if n not in (0, 1, 2) and not has(n, cn) and f"num {n:g}:" not in note:
                bad.append(f"{where}: upstream value {n:g} is not in the CAD lines (explain as 'num {n:g}: why' or make it a GAP)")
        for h in sorted(uh - ch):
            bad.append(f"{where}: upstream color {h} is not in the CAD lines")
    if at != len(up) + 1:
        bad.append(f"map ends at line {at - 1}, the file has {len(up)}")
    return bad


def upstream(path):
    return subprocess.run(["git", "show", f"upstream/main:{path}"], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8").splitlines()


def read(path):
    p = ROOT / path
    return p.read_text(encoding="utf-8").splitlines() if path != "-" and p.is_file() else None


def load(path):
    f = ROOT / "mop-linemap/maps" / (path.replace("/", "__") + ".tsv")
    return [l.split("\t") for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.is_file() else None


def main(args):
    sys.stdout.reconfigure(encoding="utf-8")
    if args == ["--cases"]:
        cases = json.loads((Path(__file__).parent / "cases.json").read_text(encoding="utf-8"))
        wrong = 0
        for c in cases:
            got = check(c["up"], c["rows"], lambda p, c=c: c["files"].get(p))
            ok = (not got) if c["fault"] is None else any(c["fault"] in g for g in got)
            wrong += not ok
            print("ok  " if ok else "FAIL", c["name"], "" if ok else got)
        return 1 if wrong or not cases else 0
    if args[:1] == ["show"]:
        for n, line in enumerate(upstream(args[1]), 1):
            print(f"{n:5} {line}")
        return 0
    if args[:1] != ["check"] or len(args) < 2:
        print(__doc__)
        return 2
    total = 0
    for path in args[1:]:
        rows = load(path)
        bad = ["no map file"] if rows is None else check(upstream(path), rows, read)
        total += len(bad)
        kinds = {} if rows is None else {k: sum(int(r[1]) - int(r[0]) + 1 for r in rows if len(r) == 7 and r[2] == k and r[0].isdigit() and r[1].isdigit()) for k in sorted(KINDS)}
        print(f"{path}: {len(bad)} faults, lines per kind {kinds}")
        for b in bad:
            print("  " + b)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
