from pathlib import Path as P
import os, sys, subprocess as sp, re, hashlib, shutil, concurrent.futures as cf, csv, random, itertools, collections, statistics as st, platform, json

os.chdir(P(__file__).resolve().parent)
if not __debug__:
    raise RuntimeError("Enable assertions")
root = P(os.environ.get("REPO_ROOT", "..")).resolve()
src = next(root.glob("06*/*/02*/src"))
build = P("build")


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


for f in ("build", "configs", "logs", "schedules"):
    P(f).mkdir(exist_ok=True)


def compile_sim():
    shutil.copytree(
        src,
        build,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("booksim", "*.o", "*.d"),
    )
    with open("trafficmanager.diff") as patch:
        sp.run(["patch", "-p1"], cwd=build, stdin=patch, check=True)
    with open("build/compile.log", "w") as o:
        sp.run(
            ["make", "-j4", "-o", "config.y", "-o", "config.l", "all"],
            stdout=o,
            stderr=sp.STDOUT,
            cwd=build,
            check=True,
        )


topos = {"mesh": "dor", "torus": "min_adapt", "fattree": "nca"}
seeds = [101, 202, 303, 404, 505]


def config(t):
    c = (root / "07_scale_256/configs/check64_mesh_0_0.04000_101.conf").read_text()
    return re.sub(
        "injection_rate = .*?;",
        "injection_rate = 0.075;",
        c.replace("mesh", t).replace("dor", topos[t]),
    )


def check():
    for t in topos:
        cfg = P("configs", t + "_control.conf")
        cfg.write_text(config(t))
        log = P("logs", t + "_control.txt")
        r = sp.run(
            ["build/booksim", str(cfg), "seed=101"],
            capture_output=True,
            text=True,
            timeout=90,
        )
        log.write_text(r.stdout + r.stderr)
        f = "fattree64" if t == "fattree" else "mesh_torus"
        (row,) = [
            x
            for x in csv.DictReader(
                (root / "paper_reproduction/data" / (f + "_raw_runs.csv")).open(
                    encoding="utf-8-sig"
                )
            )
            if x["topology"] == t
            and x["traffic"] == "hotspotmix"
            and float(x["injection_rate"]) == 0.075
            and x["seed"] == "101"
        ]
        for var, k in [
            ("Packet latency", "latency"),
            ("Injected flit rate", "injected_rate"),
            ("Accepted flit rate", "accepted_rate"),
        ]:
            z = re.findall(
                "^" + var + r" average = ([0-9.eE+\-]+) \(1 samples\)", r.stdout, re.M
            )
            assert z and float(z[-1]) == float(row[k]), (t, k, z, row[k], r.returncode)
        print(t, "control PASS", row["latency"], r.returncode, flush=True)
        assert r.returncode == 255


def generate():
    import bisect

    with open("mappings.csv", "w", newline="") as m:
        w = csv.writer(m)
        w.writerow(
            [
                "case",
                "seed",
                "hot",
                "target",
                "nominal_rate",
                "logical_to_physical",
                "packets",
                "measured",
                "peak_offered_per_cycle",
                "plan_sha256",
            ]
        )
        batch = []
        for name in ["reads5", "reads10"]:
            a = [list(map(int, r)) for r in csv.reader(P(name + ".csv").open())]
            for i in range(64):
                a[i][i] = 0
            rows = list(map(sum, a))
            cols = list(map(sum, zip(*a)))
            hot = cols.index(max(cols))
            cum = [list(itertools.accumulate(x)) for x in a]
            for level, rate in [
                ("fixed", 0.075),
                ("matched", 0.96 * sum(rows) / 64 / max(cols)),
            ]:
                for seed in seeds:
                    g = random.Random(seed)
                    # Reserve three positions for the busiest client and two idle endpoints.
                    other = [i for i in range(64) if i not in (0, 3, 27)]
                    random.Random(seed + 10000).shuffle(other)
                    bg = [None] * 64
                    bg[hot], bg[62], bg[63] = 0, 3, 27
                    assert not any((rows[62], rows[63], cols[62], cols[63]))
                    for i in range(64):
                        if bg[i] is None:
                            bg[i] = other.pop()
                    prob = [64 * rate * x / sum(rows) for x in rows]
                    assert max(prob) < 1
                    events = []
                    for i in range(64):
                        import math

                        if not prob[i]:
                            continue
                        u = -1
                        while True:
                            u += 1 + int(math.log1p(-g.random()) / math.log1p(-prob[i]))
                            if u >= 12000:
                                break
                            j = bisect.bisect_right(cum[i], g.randrange(rows[i]))
                            events.append((u, i, j))
                    events.sort()
                    measured = sum(u >= 3000 for u, i, j in events)
                    peak = sum(j == hot for u, i, j in events) / 12000
                    for target in [0, 3, 27]:
                        place = bg.copy()
                        k = place.index(target)
                        place[hot], place[k] = place[k], place[hot]
                        assert sorted(place) == list(range(64)) and place[hot] == target
                        case = f"{name}_{level}_{seed}_{target}"
                        path = P("schedules", case + ".txt")
                        path.write_text(
                            "".join(
                                f"{u} {place[i]} {place[j]}\n" for u, i, j in events
                            ),
                            newline="\n",
                        )
                        w.writerow(
                            [
                                case,
                                seed,
                                hot,
                                target,
                                rate,
                                " ".join(map(str, place)),
                                len(events),
                                measured,
                                peak,
                                sha(path),
                            ]
                        )
                        for t in topos:
                            batch.append((case, t, rate, len(events), measured, peak))
    return batch


def run(args):
    case, t, rate, n, nm, peak = args
    name, level, seed, target = case.split("_")
    path = P("schedules", case + ".txt")
    f = case + "_" + t
    cfg = P("configs", f + ".conf")
    cfg.write_text(
        config(t)
        .replace("hotspot_mix({0,20})", "uniform")
        .replace("0.075;", f"{rate:.12f};")
        + f"seed = {seed};\n"
    )
    log = P("logs", f + ".txt")
    r = sp.run(
        ["build/booksim", str(cfg)],
        env=dict(os.environ, APP_PLAN=str(path)),
        capture_output=True,
        text=True,
        timeout=180,
    )
    log.write_text(
        "APP_PLAN="
        + str(path)
        + " sha256="
        + sha(path)
        + "\n"
        + r.stdout
        + r.stderr
        + f"\nEXIT_CODE={r.returncode}\n"
    )
    z = re.findall("^APP_COUNTS (.*)$", r.stdout, re.M)
    assert len(z) == 1 and r.returncode == 255 and "Total run time" in r.stdout, (
        case,
        t,
        r.returncode,
        r.stdout[-300:],
        r.stderr[-500:],
    )
    total, issued, received, atEnd, measured, latency, tail, cycles = map(
        int, z[0].split()
    )
    assert (
        n == total == issued == received
        and measured == nm
        and latency > 0
        and tail <= total - atEnd
    )
    return [
        name,
        level,
        seed,
        target,
        t,
        rate,
        peak,
        total,
        measured,
        latency,
        latency / measured,
        cycles,
        tail,
        tail / measured,
        r.returncode,
    ]


def main():
    if "--reuse" not in sys.argv:
        compile_sim()
    else:
        assert (
            sha(build / "booksim")
            == "2a5214162e35292ec5116ef93f1b97729d8ba5e4e6e0d1278d7af810c373c441"
        )
    check()
    jobs = generate()
    P("environment.json").write_text(
        json.dumps(
            {
                "os": platform.platform(),
                "python": sys.version,
                "compiler": sp.check_output(
                    ["g++", "--version"], text=True
                ).splitlines()[0],
                "binary": sha(build / "booksim"),
                "source": src.relative_to(root).as_posix(),
                "trafficmanager_original": sha(src / "trafficmanager.cpp"),
            },
            indent=2,
        )
    )
    print("jobs", len(jobs), flush=True)
    with open("runs.csv", "w", newline="") as f, cf.ThreadPoolExecutor(6) as pool:
        w = csv.writer(f)
        w.writerow(
            "workload level seed target topology nominal_rate offered_hot packets measured latency_sum latency_mean finish_cycle drained_measured drain_fraction exit".split()
        )
        for i, row in enumerate(pool.map(run, jobs)):
            w.writerow(row)
            if i % 15 == 0:
                print(i + 1, row, flush=True)
                f.flush()
    print("finished", flush=True)


if __name__ == "__main__":
    main()
