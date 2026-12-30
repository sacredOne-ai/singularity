# Checks a replay engine against every folder in tests/. Run from W2Guide01:
#   python verify.py                        (checks reference/replay.py)
#   python verify.py Rscript reference/replay.R
#   python verify.py ./demo                 (Windows: .\demo.exe)
#   python verify.py python my_engine.py    (your own engine)
import subprocess
import sys
import tempfile
from pathlib import Path

engine = sys.argv[1:] or [sys.executable, "reference/replay.py"]
must_fail = {"duplicate", "missing", "overweight"}
failures = 0


def run(prices, weights, fee=".001", slip="0"):
    return subprocess.run(engine + [str(prices), str(weights), fee, slip],
                          capture_output=True, text=True)


def report(name, ok, detail=""):
    global failures
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  " + detail))
    failures += not ok


for folder in sorted(p for p in Path("tests").iterdir() if p.is_dir()):
    result = run(folder / "prices.csv", folder / "weights.csv",
                 *(folder / "rates.txt").read_text().split())
    if folder.name in must_fail:
        report(folder.name, result.returncode != 0, "should have stopped with an error, but it ran")
        continue
    got = result.stdout.splitlines()
    want = (folder / "expected.txt").read_text().splitlines()
    if result.returncode != 0:
        report(folder.name, False, "stopped with: " + (result.stderr.strip().splitlines() or ["?"])[-1])
        continue
    if got == want:
        report(folder.name, True)
        continue
    i = next(i for i in range(max(len(got), len(want)))
             if i >= len(got) or i >= len(want) or got[i] != want[i])
    seen = got[i] if i < len(got) else "(nothing)"
    wanted = want[i] if i < len(want) else "(nothing)"
    report(folder.name, False, f"line {i + 1}: got '{seen}', expected '{wanted}'")

# Look-ahead check: raise A's close on 8 January from 95 to 130. The crossover
# signals change from 8 January on, but nothing before 8 January may change,
# and the fill at the 8 January open must stay the same.
with tempfile.TemporaryDirectory() as tmp:
    runs = []
    for high, close in [(100, 95), (131, 130)]:
        p, w = Path(tmp) / "p.csv", Path(tmp) / "w.csv"
        p.write_text(Path("prices.csv").read_text().replace("99,100,94,95", f"99,{high},94,{close}"))
        subprocess.run([sys.executable, "strategy", "--data", str(p), "--out", str(w), "--mode", "cross"], check=True)
        result = run(p, w)
        runs.append((w.read_text().splitlines()[1:], result.stdout.splitlines(), result.returncode))
    signals_changed = runs[0][0] != runs[1][0]
    early = lambda lines: [l for l in lines if l.split()[1] < "2026-01-08" or l.startswith("FILL 2026-01-08")]
    early_signals = lambda rows: [r for r in rows if r[:10] < "2026-01-08"]
    same_past = (early(runs[0][1]) == early(runs[1][1]) and early_signals(runs[0][0]) == early_signals(runs[1][0])
                 and runs[0][2] == runs[1][2] == 0)
    report("changed close, unchanged past", signals_changed and same_past,
           "a later price changed an earlier decision or fill")

print("\nAll checks passed." if failures == 0 else f"\n{failures} check(s) failed.")
sys.exit(1 if failures else 0)
