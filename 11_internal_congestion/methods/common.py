from pathlib import Path as P
import os, hashlib, csv

if not __debug__:
    raise RuntimeError("Run with Python assertions enabled")
root = P(os.environ.get("REPO", P(__file__).resolve().parents[2])).resolve()
apps = [root / "10_hdfs_v3", root / "08_application_workloads/booksim64"]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rows(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


topos = {"mesh": "dor", "torus": "min_adapt", "fattree": "nca"}
seeds = (101, 202, 303, 404, 505)


def jobs():
    pos = next(root.glob("05_supp*"))
    base = next(root.glob("02_book*"))
    mt = next(base.glob("01*"))
    ft = next(base.glob("02*"))
    for rate in ("0.06", "0.075", "0.08"):
        for seed in seeds:
            for target in (0, 3, 27):
                for t in topos:
                    tag = f"{t}_hotspot_node{target}_rate{rate}_seed{seed}"
                    if target:
                        cfg = pos / "configs" / (tag + ".conf")
                        log = pos / "logs" / (tag + ".txt")
                    elif t == "fattree":
                        stem = f"fattree64_hotspotmix_{rate}_seed{seed}"
                        cfg = ft / "configs" / (stem + ".conf")
                        log = ft / "logs" / (stem + ".txt")
                    else:
                        cfg = next((mt / "configs").glob(t + "_hot*conf"))
                        log = mt / "logs" / f"{t}_hotspotmix_rate{rate}_seed{seed}.txt"
                    yield (
                        "synthetic",
                        f"single_{rate}_{seed}_{target}",
                        t,
                        cfg,
                        log,
                        None,
                    )
    for folder, group in zip(apps, ["hdfs", "taxi"]):
        for m in rows(folder / "mappings.csv"):
            for t in topos:
                stem = m["case"] + "_" + t
                yield group, m["case"], t, folder / "configs" / (
                    stem + ".conf"
                ), folder / "logs" / (stem + ".txt"), m


def runid(j):
    return "/".join([j[0], j[1] + "_" + j[2]])


def config(j):
    group, case, t, path, _, m = j
    _, level, seed, target = case.split("_")
    import re

    text = path.read_text()
    if group == "synthetic":
        text = re.sub(r"injection_rate = [^;]+;", f"injection_rate = {level};", text)
        text = text.rstrip() + f"\nseed = {seed};\n"
    fields = dict(re.findall(r"(\w+)\s*=\s*([^;]+);", text))
    expected = dict(
        topology=t,
        k="8",
        n="2",
        routing_function=topos[t],
        num_vcs="16",
        vc_buf_size="16",
        vc_allocator="islip",
        sw_allocator="islip",
        alloc_iters="2",
        credit_delay="2",
        routing_delay="0",
        vc_alloc_delay="1",
        sw_alloc_delay="1",
        st_final_delay="1",
        input_speedup="1",
        output_speedup="1",
        internal_speedup="1.0",
        sim_type="latency",
        warmup_periods="3",
        sample_period="1000",
        sim_count="1",
        packet_size="1",
        traffic="uniform" if m else "hotspot_mix({" + target + ",20})",
        injection_rate=f"{float(m['nominal_rate']):.12f}" if m else level,
        seed=seed,
    )
    assert fields == expected, (case, t, fields, expected)
    return text


def signature(text, app):
    import re

    if app:
        (counts,) = re.findall("^APP_COUNTS (.*)$", text, re.M)
        n, i, r, a, m, s, d, c = map(int, counts.split())
        assert n == i == r and 0 <= d <= n - a and s > 0 and c >= 12000
        return counts
    values = re.findall(
        r"^(?:Packet latency|Injected packet rate|Accepted packet rate) average\s*=\s*([0-9.eE+-]+)",
        text,
        re.M,
    )
    assert len(values) >= 18
    return ("threshold" if "Simulation unstable" in text else "completed", values)
