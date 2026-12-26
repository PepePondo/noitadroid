"""Moves this port's facts about one build of noita.exe to another build made from (nearly) the same source.

Between two such builds the linker only shifts blocks of code. The addresses the port already knows (functions in the
profile, indirect call sites and their targets) show by how much: each must be a function or an indirect call in the new
build too. A Viterbi search finds the fewest shifts that explain them. It needs only the new noita.exe, not the old one.

  uv run tools/discover.py noita && uv run tools/discover.py msvcp120        the new build
  uv run tools/remap.py --profdata <llvm-profdata> [--write] [ADDRESS ...]   the map, and where these addresses went

--write rewrites tools/icall_targets.txt, tools/icache_sites.txt and tools/noitadroid.profdata. Run it once, with the
old build's files in place. The literals in tools/prefetch.py, tools/luasurvey.py, tools/atomictest.py, runtime/main.c,
runtime/bench.c, runtime/sdl2_stdlib.c and GameState.java are moved by hand; GameState's are data, which this map
doesn't cover.
"""
import argparse
import bisect
import pickle
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DLLS = 0x18000000  # msvcp120.dll and up: the same file in every build
TEXTS = [ROOT / "tools/icall_targets.txt", ROOT / "tools/icache_sites.txt"]
PROFILE = ROOT / "tools/noitadroid.profdata"
RUN, NEAR = 10, (-0x1000, 0x5000)  # a candidate shift holds for RUN neighbours, and lies in this range
MISS, SWITCH = 4, 14


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profdata", required=True, help="llvm-profdata (the NDK's)")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("addresses", nargs="*", type=lambda s: int(s, 16))
    args = ap.parse_args()
    d = pickle.load(open(ROOT / "build/noita/discover.pkl", "rb"))
    starts = set(d["calls"])
    icalls = {a for a, (_, m, o) in d["insns"].items() if m in ("call", "jmp") and not o.startswith("0x")}
    with tempfile.TemporaryDirectory() as t:
        text = Path(t) / "p.txt"
        subprocess.run([args.profdata, "merge", "-text", str(PROFILE), "-o", str(text)], check=True)
        profile = text.read_text()
    fns = sorted(a for a in {int(x, 16) for x in re.findall(r"^F_([0-9a-f]{8})$", profile, re.M)} if a < DLLS)
    sites, targets = set(), set()
    for f in TEXTS:
        for line in f.read_text().splitlines():
            w = [int(x, 16) for x in line.split("#")[0].split()]
            sites.update(a for a in w[:1] if a < DLLS)
            targets.update(a for a in w[1:] if a < DLLS)

    ss, votes = sorted(starts), Counter()
    for k in range(0, len(fns) - RUN, 3):
        v = Counter()
        for a in fns[k:k + RUN]:
            j = bisect.bisect_left(ss, a + NEAR[0])
            while j < len(ss) and ss[j] <= a + NEAR[1]:
                v[ss[j] - a] += 1
                j += 1
        votes.update(s for s, n in v.items() if n >= RUN - 1)
    shifts = [s for s, _ in votes.most_common(400)]
    anchors = sorted([(a, starts) for a in fns] + [(a, icalls) for a in sites], key=lambda x: x[0])
    cost, back = [0] * len(shifts), []
    for a, ok in anchors:
        best = min(range(len(shifts)), key=cost.__getitem__)
        limit, new, frm = cost[best] + SWITCH, [], []
        for i, s in enumerate(shifts):
            c, p = (cost[i], i) if cost[i] <= limit else (limit, best)
            new.append(c + (0 if a + s in ok else MISS))
            frm.append(p)
        cost = new
        back.append(frm)
    i, path = min(range(len(shifts)), key=cost.__getitem__), []
    for frm in reversed(back):
        path.append(shifts[i])
        i = frm[i]
    path.reverse()
    segs = []
    for (a, _), s in zip(anchors, path):
        if not segs or segs[-1][1] != s:
            segs.append((a, s))
    lows = [a for a, _ in segs]

    def move(a):
        return a if a >= DLLS else a + segs[max(bisect.bisect_right(lows, a) - 1, 0)][1]

    missed = sum(a + s not in ok for (a, ok), s in zip(anchors, path))
    print(f"{len(segs)} blocks; {len(anchors) - missed:,} of {len(anchors):,} known addresses found; "
          f"{sum(move(t) in starts for t in targets):,} of {len(targets):,} call targets are functions")
    for a, s in segs:
        print(f"  from {a:#x}: {'-' if s < 0 else '+'}{abs(s):#x}")
    for a in args.addresses:
        b = move(a)
        print(f"{a:#x} -> {b:#x} {d['insns'].get(b, ('', '(not an instruction)', ''))[1:]}")
    if not args.write:
        return

    for f in TEXTS:
        out, dropped = [], 0
        for line in f.read_text().splitlines():
            facts, hash_, comment = line.partition("#")
            w = [int(x, 16) for x in facts.split()]
            if not w:
                out.append(line)
                continue
            site, ts = move(w[0]), [t for t in map(move, w[1:]) if t >= DLLS or t in starts]
            if (site >= DLLS or site in icalls) and ts:
                out.append(" ".join(f"{x:#x}" for x in (site, *ts)) + (f"  #{comment}" if hash_ else ""))
            else:
                dropped += 1
        f.write_text("\n".join(out) + "\n", newline="\n")
        print(f"{f.name}: {dropped} dropped")
    blocks, seen, dropped = [], set(), 0
    for b in re.split(r"\n\n+", profile.rstrip()):
        lines = b.split("\n")
        k = next((i for i, x in enumerate(lines) if re.fullmatch(r"F_[0-9a-f]{8}", x)), None)
        if k is not None:
            a = move(int(lines[k][2:], 16))
            key = (a, lines[k + 2])
            if a < DLLS and a not in starts or key in seen:
                if k:  # the file's header comes with the first function
                    blocks.append("\n".join(lines[:k]))
                dropped += 1
                continue
            seen.add(key)
        blocks.append(re.sub(r"\bF_([0-9a-f]{8})\b", lambda m: f"F_{move(int(m[1], 16)):08x}", b))
    with tempfile.TemporaryDirectory() as t:
        text = Path(t) / "p.txt"
        text.write_text("\n\n".join(blocks) + "\n", newline="\n")
        subprocess.run([args.profdata, "merge", str(text), "-o", str(PROFILE)], check=True)
    print(f"{PROFILE.name}: {dropped} functions dropped")


if __name__ == "__main__":
    sys.exit(main())
