"""Rebuild 60 schedules in a scratch directory and compare their hashes."""

import csv, hashlib, os, shutil, subprocess, sys, tempfile
from pathlib import Path

if not __debug__:
    raise RuntimeError("Enable assertions")
here = Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as folder:
    scratch = Path(folder)
    for name in ("reads5.csv", "reads10.csv", "experiment.py"):
        shutil.copyfile(here / name, scratch / name)
    env = dict(os.environ)
    env.setdefault("REPO_ROOT", str(here.parent))
    subprocess.run(
        [sys.executable, "-B", "-c", "import experiment; experiment.generate()"],
        cwd=scratch,
        env=env,
        check=True,
    )
    assert (scratch / "mappings.csv").read_text() == (here / "mappings.csv").read_text()
    with (here / "mappings.csv").open(newline="") as f:
        maps = list(csv.DictReader(f))
    assert len(maps) == 60
    samples = {}
    for row in maps:
        case = row["case"]
        path = scratch / "schedules" / (case + ".txt")
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["plan_sha256"]
        order = list(map(int, row["logical_to_physical"].split()))
        inv = {v: k for k, v in enumerate(order)}
        n = int(case.split("_")[0][5:])
        hot = int(row["hot"])
        digest = hashlib.sha256()
        measured = peak = 0
        for k, line in enumerate(path.read_bytes().splitlines(), 1):
            time, src, dst = map(int, line.split())
            a, b = inv[src], inv[dst]
            assert 0 <= time < 12000 and a < 50 and 50 <= b < 50 + n
            digest.update(time.to_bytes(2, "big") + bytes([a, b]))
            measured += time >= 3000
            peak += b == hot
        assert k == int(row["packets"]) and measured == int(row["measured"])
        assert peak / 12000 == float(row["peak_offered_per_cycle"])
        samples.setdefault(case.rsplit("_", 1)[0], set()).add(digest.hexdigest())
    assert len(samples) == 20 and all(len(group) == 1 for group in samples.values())
    print("Verified all 60 schedules and 20 matched triples.")
