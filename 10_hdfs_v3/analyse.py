"""Independently check all run logs, pairing and hot endpoint swaps."""

import csv, hashlib, itertools, re, statistics, sys, io
from pathlib import Path

base = Path(__file__).resolve().parent
if not __debug__:
    raise RuntimeError("Enable assertions")


def rows(name):
    with (base / name).open(newline="") as f:
        return list(csv.DictReader(f))


def table(name, data):
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fieldnames=list(data[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(data)
    if "--verify" in sys.argv:
        assert (base / name).read_bytes() == buf.getvalue().encode()
    else:
        (base / name).write_bytes(buf.getvalue().encode())


mappings = {r["case"]: r for r in rows("mappings.csv")}
audit = {int(r["clients"]): r for r in rows("audit.csv")}
data = rows("runs.csv")
assert len(data) == 180 and len(mappings) == 60
topologies = ["mesh", "torus", "fattree"]
seeds = [101, 202, 303, 404, 505]
targets = [0, 3, 27]
index = {}
for r in data:
    name = r["workload"]
    n = int(name[5:])
    level, seed, target, top = (
        r["level"],
        int(r["seed"]),
        int(r["target"]),
        r["topology"],
    )
    key = (n, level, seed, target, top)
    assert key not in index
    index[key] = r
    case = f"{name}_{level}_{seed}_{target}"
    m = mappings[case]
    stem = case + "_" + top
    log = (base / "logs" / (stem + ".txt")).read_text()
    cfg = (base / "configs" / (stem + ".conf")).read_text()
    assert cfg in log and f"topology = {top};" in cfg and f"seed = {seed};" in cfg
    assert log.startswith(f"APP_PLAN=schedules/{case}.txt sha256={m['plan_sha256']}\n")
    assert "Total run time" in log and log.strip().endswith("EXIT_CODE=255")
    (counts,) = re.findall("^APP_COUNTS (.*)$", log, re.M)
    total, issued, received, early, measured, cost, tail, finish = map(
        int, counts.split()
    )
    assert total == issued == received == int(r["packets"]) == int(m["packets"])
    assert (
        measured == int(r["measured"]) == int(m["measured"]) > 0
        and 0 <= tail <= total - early
    )
    assert cost == int(r["latency_sum"]) and cost / measured == float(r["latency_mean"])
    assert tail / measured == float(r["drain_fraction"]) and finish == int(
        r["finish_cycle"]
    )
    assert int(r["drained_measured"]) == tail and r["exit"] == "255"
    assert float(r["offered_hot"]) == float(m["peak_offered_per_cycle"])
    assert float(r["nominal_rate"]) == float(m["nominal_rate"])

summary, paired = [], []
for n, level in itertools.product([5, 10], ["fixed", "matched"]):
    with (base / f"reads{n}.csv").open() as f:
        matrix = [list(map(int, row)) for row in csv.reader(f)]
    cols = list(map(sum, zip(*matrix)))
    hot = cols.index(max(cols))
    share = max(cols) / sum(cols)
    assert share == float(audit[n]["share"]) and sum(cols) == int(audit[n]["retained"])
    rate = 0.075 if level == "fixed" else 0.96 * sum(cols) / 64 / max(cols)
    for seed in seeds:
        places = []
        for target in targets:
            m = mappings[f"reads{n}_{level}_{seed}_{target}"]
            p = list(map(int, m["logical_to_physical"].split()))
            assert (
                sorted(p) == list(range(64))
                and p[hot] == target
                and float(m["nominal_rate"]) == rate
            )
            places.append(tuple(p[j] for j in range(50 + n) if j != hot))
        assert len(set(places)) == 1
        delta = [
            float(index[n, level, seed, t, "mesh"]["latency_mean"])
            - float(index[n, level, seed, t, "torus"]["latency_mean"])
            for t in targets
        ]
        paired.append(
            dict(
                clients=n,
                level=level,
                seed=seed,
                mesh_minus_torus_0=delta[0],
                mesh_minus_torus_3=delta[1],
                mesh_minus_torus_27=delta[2],
                original_direction=int(delta[0] < 0 < delta[2]),
                opposite_direction=int(delta[0] > 0 > delta[2]),
            )
        )
    for target, top in itertools.product(targets, topologies):
        group = [index[n, level, seed, target, top] for seed in seeds]
        delays = [float(r["latency_mean"]) for r in group]
        summary.append(
            dict(
                clients=n,
                level=level,
                target=target,
                topology=top,
                mean_rate=rate,
                expected_hot=64 * rate * share,
                observed_hot=statistics.mean(float(r["offered_hot"]) for r in group),
                mean_latency=statistics.mean(delays),
                sd=statistics.stdev(delays),
                mean_drain_fraction=statistics.mean(
                    float(r["drain_fraction"]) for r in group
                ),
            )
        )
    print(
        n,
        level,
        "paired original",
        sum(x["original_direction"] for x in paired[-5:]),
        "opposite",
        sum(x["opposite_direction"] for x in paired[-5:]),
    )
    for row in summary[-9:]:
        print(
            row["target"],
            row["topology"],
            round(row["mean_latency"], 2),
            round(row["mean_drain_fraction"], 4),
        )
table("summary.csv", summary)
table("paired.csv", paired)
print("All packets received:", sum(int(r["packets"]) for r in data))
