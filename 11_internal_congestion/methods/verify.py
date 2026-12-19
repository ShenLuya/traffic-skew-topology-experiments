"""Read-only archive checks, Python 3.12, standard library only."""

from common import *
import sys, subprocess, json

here = P(__file__).resolve().parents[1]
os.chdir(here)
paths = sorted(
    x
    for x in here.rglob("*")
    if x.is_file() and "__pycache__" not in x.parts and x.name != "SHA256SUMS.txt"
)
paths.sort(key=lambda x: x.relative_to(here).as_posix())
manifest = "".join(sha(x) + "  " + x.relative_to(here).as_posix() + "\n" for x in paths)
assert (
    manifest == P("SHA256SUMS.txt").read_text()
), "Unexpected files or checksum changes"
print(len(paths), "archive files checked")
meta = json.loads(P("environment.json").read_text())
assert meta["source_files"]["monitor.hpp"] == sha(P("methods/monitor.hpp"))
assert all(sha(f / "trafficmanager.diff") == meta["patch"] for f in apps)
assert sha(root / meta["source"] / "traffic.cpp") == meta["source_files"]["traffic.cpp"]
for name in ("analyse", "calibrate", "dashboard"):
    subprocess.run([sys.executable, "-B", f"methods/{name}.py", "--check"], check=True)
print(
    "PASS: archive, configuration controls, historical outcomes, counters, tables and dashboard"
)
