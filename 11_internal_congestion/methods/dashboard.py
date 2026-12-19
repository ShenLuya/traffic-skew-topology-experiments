"""Offline viewer built only from the numerical result tables."""

from common import *
import collections, gzip, json, sys


def render():
    peaks = collections.defaultdict(dict)
    with gzip.open("results/inputs.csv.gz", "rt", newline="") as f:
        for r in csv.DictReader(f):
            if r["usable"] != "1":
                continue
            d = peaks[r["run"]]
            router = int(r["router"])
            d[router] = max(d.get(router, 0), float(r["mean_occupancy"]))
    fields = "hot_received_per_cycle max_link_util max_mean_input_occupancy queue_excess same_vc_wait source_wait network_delay".split()
    data = {}
    for r in rows(P("results/runs.csv")):
        p = peaks[r["run"]]
        assert len(p) == (16 if r["topology"] == "fattree" else 64)
        indexes = (
            r["workload"] + "_" + r["level"],
            r["topology"],
            r["target"],
            r["seed"],
        )
        key = "/".join(indexes)
        data[key] = dict(
            hot=int(r["hot_router"]),
            stop=int(r["status"] == "threshold"),
            v=[round(float(r[k]), 9) for k in fields],
            rate=float(r["rate"]),
            h=[round(p[i], 9) for i in range(len(p))],
        )
    assert len(data) == 585
    return (
        P(__file__)
        .with_name("viewer.html")
        .read_text(encoding="utf8")
        .replace("__DATA__", json.dumps(data, separators=(",", ":")))
    )


if __name__ == "__main__":
    dest = P("congestion.html")
    text = render()
    if "--check" in sys.argv:
        assert dest.read_text(encoding="utf8") == text
    else:
        dest.write_text(text, encoding="utf8", newline="\n")
