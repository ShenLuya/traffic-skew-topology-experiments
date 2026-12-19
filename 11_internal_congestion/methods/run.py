from common import *
import re, sys, random, math, itertools, bisect, subprocess as sp, json, gzip, concurrent.futures as cf, time


def schedule(pair):
    base, m = pair
    name = m["case"].split("_")[0]
    f = (
        base / (name + ".csv")
        if name.startswith("reads")
        else base.parent / "inputs" / (name + "_bytes.csv")
    )
    with f.open() as fp:
        a = [list(map(int, r)) for r in csv.reader(fp)]
    for i in range(64):
        a[i][i] = 0
    weights = list(map(sum, a))
    place = list(map(int, m["logical_to_physical"].split()))
    assert sorted(place) == list(range(64)) and place[int(m["hot"])] == int(m["target"])
    g = random.Random(int(m["seed"]))
    events = []
    for i, w in enumerate(weights):
        if not w:
            continue
        p = 64 * float(m["nominal_rate"]) * w / sum(weights)
        cum = list(itertools.accumulate(a[i]))
        u = -1
        while True:
            u += 1 + int(math.log1p(-g.random()) / math.log1p(-p))
            if u >= 12000:
                break
            j = bisect.bisect_right(cum, g.randrange(w))
            events.append((u, i, j))
    path = P("plans", m["case"] + ".txt")
    path.write_text(
        "".join(f"{u} {place[i]} {place[j]}\n" for u, i, j in sorted(events))
    )
    assert sha(path) == m["plan_sha256"] and len(events) == int(m["packets"]), path


def simulate(j):
    group, case, t, _, log, m = j
    name = runid(j)
    cfg = P("configs", name + ".conf")
    cfg.write_text(config(j))
    out = P("logs", name + ".txt.gz")
    env = dict(os.environ)
    env.pop("APP_PLAN", None)
    if m:
        env["APP_PLAN"] = "plans/" + case + ".txt"
    result = sp.run(
        ["build/booksim", str(cfg)],
        env=env,
        stdout=sp.PIPE,
        stderr=sp.STDOUT,
        text=True,
        timeout=480,
    )
    text = result.stdout
    raw = (
        "BINARY_SHA256 "
        + binary
        + "\nPLAN_SHA256 "
        + (m["plan_sha256"] if m else "-")
        + "\n"
        + text
        + f"\nEXIT_CODE={result.returncode}\n"
    )
    assert (
        "Total run time" in text
        and text.count("PROBE 3000 6000") == 1
        and result.returncode in (0, 255)
    ), (name, result.returncode, text[-500:])
    a = signature(text, m)
    b = signature(log.read_text(errors="replace"), m)
    assert a == b, (name, a, b)
    with out.open("wb") as f:
        with gzip.GzipFile(fileobj=f, filename="", mode="wb", mtime=0) as z:
            z.write(raw.encode())
    return name


alljobs = list(jobs())
assert len(set(map(runid, alljobs))) == len(alljobs) == 585
for j in alljobs:
    config(j)
    assert j[4].is_file(), j
    for d in ("logs", "configs"):
        P(d, j[0]).mkdir(parents=True, exist_ok=True)
P("plans").mkdir(exist_ok=True)
binary = sha(P("build/booksim"))
assert binary == json.loads(P("environment.json").read_text())["binary_sha256"]
pilots = [
    j
    for j in alljobs
    if j[1] in ("single_0.075_101_27", "reads5_fixed_101_0", "pickup_fixed_101_0")
]
assert len(pilots) == 9
n = int(os.getenv("WORKERS", 12))
start = time.monotonic()
for phase, batch in [
    ("pilot", pilots),
    ("remaining", [j for j in alljobs if j not in pilots]),
]:
    plans = {j[1]: (j[3].parents[1], j[5]) for j in batch if j[5]}
    print(phase, "checking plans", len(plans), flush=True)
    with cf.ProcessPoolExecutor(min(6, n)) as pool:
        list(pool.map(schedule, plans.values()))
    print(phase, "starting", len(batch), flush=True)
    batch.sort(key=lambda j: (not j[1].startswith("pair_matched"), j[1], j[2]))
    with cf.ThreadPoolExecutor(n) as pool:
        futures = [pool.submit(simulate, j) for j in batch]
        for i, future in enumerate(cf.as_completed(futures), 1):
            try:
                name = future.result()
            except BaseException:
                for f in futures:
                    f.cancel()
                raise
            if i % 15 == 0 or i == len(batch) or phase == "pilot":
                print(phase, i, name, round(time.monotonic() - start, 1), flush=True)
assert sha(P("build/booksim")) == binary
print("PASS all 585", flush=True)
