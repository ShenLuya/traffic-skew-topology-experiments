"""A single isolated flit must cross one more input than internal links."""

from common import *
from analyse import records
import gzip, subprocess as sp, sys, json

check = "--check" in sys.argv
d = P("calibration")
if not check:
    d.mkdir(exist_ok=True)
    (d / "single.txt").write_text("4000 0 27\n")
assert (d / "single.txt").read_bytes() == b"4000 0 27\n"
binary = json.loads(P("environment.json").read_text())["binary_sha256"]
for t in topos:
    cfg = P("configs/hdfs/reads5_fixed_101_0_" + t + ".conf")
    path = d / (t + ".txt")
    if not check:
        assert sha(P("build/booksim")) == binary
        r = sp.run(
            ["build/booksim", str(cfg)],
            env=dict(os.environ, APP_PLAN="calibration/single.txt"),
            capture_output=True,
            text=True,
            timeout=180,
        )
        assert r.returncode == 255
        path.write_text("BINARY_SHA256 " + binary + "\n" + r.stdout + r.stderr)
    text = path.read_text()
    assert text.startswith("BINARY_SHA256 " + binary + "\n")
    assert (
        cfg.read_text().strip()
        == text.split("BEGIN Configuration File: ")[1]
        .split("\n", 1)[1]
        .split("END Configuration File:")[0]
        .strip()
    )
    links = records(text, "LINK")
    ports = records(text, "INPUT")
    ep = records(text, "ENDPT")
    n = sum(l[-1] for l in links)
    assert (
        n > 0
        and len(ep) == 64
        and ep[0][2] == ep[27][3] == ep[27][4] == 1
        and ep[27][5] == 0
    )
    assert sum(x[4] for x in ep) == sum(x[2] for x in ep) == 1
    assert all(sum(p[i] for p in ports) == n + 1 for i in (2, 4, 5))
    assert all(p[6] == p[7] == 0 and p[8] <= 1 for p in ports)
    assert records(text, "APP_COUNTS") == [(1, 1, 1, 1, 1, ep[27][6], 0, 12000)]
    print(t, n, "internal hops,", n + 1, "buffer cycles; zero excess waiting")
