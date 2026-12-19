"""Reconstruct all tables from counter logs and cross-check the original archive."""

from common import *
import gzip, io, re, statistics as st, json, itertools, collections, argparse

W = 3000


def records(text, tag):
    return [
        tuple(map(int, v.split())) for v in re.findall("^" + tag + " (.*)$", text, re.M)
    ]


def readone(base, j, binary, detail):
    group, case, t, cfg, old, m = j
    workload, level, seed, target = case.split("_")
    target = int(target)
    rid = runid(j)
    conf = base / "configs" / (rid + ".conf")
    assert conf.read_text() == config(j), rid
    text = gzip.decompress((base / "logs" / (rid + ".txt.gz")).read_bytes()).decode()
    plan = m["plan_sha256"] if m else "-"
    assert text.startswith(f"BINARY_SHA256 {binary}\nPLAN_SHA256 {plan}\n"), rid
    assert "Total run time" in text and records(text, "PROBE") == [(3000, 6000)]
    assert (
        text.split("BEGIN Configuration File: ")[1]
        .split("\n", 1)[1]
        .split("END Configuration File:")[0]
        .strip()
        == conf.read_text().strip()
    )
    prev = old.read_text(errors="replace")
    sig = signature(text, m)
    assert sig == signature(prev, m), rid
    rc = int(text.split("EXIT_CODE=")[-1])
    if m:
        n, i, r, a, k, s, d, c = map(int, sig.split())
        assert plan in prev and n == int(m["packets"]) and k == int(m["measured"])
        status = "drained"
        legacy = s / k
        tail = d / k
    else:
        status = sig[0]
        legacy = float(sig[1][-3]) if status == "completed" else ""
        tail = ""
        assert ("exceeded 500 cycles" in text) == (status == "threshold")
    assert rc == (0 if status == "threshold" else 255), (rid, rc, status)
    links = records(text, "LINK")
    ports = records(text, "INPUT")
    ep = records(text, "ENDPT")
    nrouters = 16 if t == "fattree" else 64
    nl = 128 if t == "fattree" else 256
    assert len(links) == nl and len(ports) == nl + 64 and len(ep) == 64
    assert {e[0] for e in ep} == set(range(64))
    assert {l[0] for l in links} == set(range(nl))
    assert len(set(p[:2] for p in ports)) == len(ports)
    assert sum(x[2] for x in ep) == sum(x[3] for x in ep)
    assert {p[0] for p in ports} == set(range(nrouters))
    hot = ep[target][1]
    byinput = {}
    active = []
    for idx, a, op, b, ip, count in links:
        # BookSim represents Mesh with unused wraparound channels.
        valid = t != "mesh" or abs(a // 8 - b // 8) + abs(a % 8 - b % 8) == 1
        assert 0 <= count <= W and (valid or count == 0)
        assert (b, ip) not in byinput
        byinput[b, ip] = valid
        if valid:
            active.append(count)
        detail["links"].append([rid, idx, a, op, b, ip, int(valid), count, count / W])
    assert len(active) == {"mesh": 224, "torus": 256, "fattree": 128}[t]
    usable = []
    for r, i, total, peak, hops, res, behind, late, longest in ports:
        valid = byinput.get((r, i), True)
        assert (
            0 <= total <= peak * W <= 256 * W
            and 0 <= behind <= res - hops
            and 0 <= late <= hops
        )
        assert 0 <= res <= hops * longest and (valid or (total == 0 and hops == 0))
        if valid:
            usable.append((r, i, total, peak, hops, res, behind, late, longest))
        detail["inputs"].append(
            [
                rid,
                r,
                i,
                int(valid),
                total,
                peak,
                hops,
                res,
                behind,
                late,
                longest,
                total / W / 256,
                (res - hops) / hops if hops else "",
                behind / hops if hops else "",
            ]
        )
    assert len(usable) == len(active) + 64
    for dest, r, inj, to, got, src, net in ep:
        assert 0 <= got <= W and 0 <= inj <= W and 0 <= to and src >= 0 and net >= 0
        detail["endpoints"].append([rid, dest, r, inj, to, got, src, net, got / W])
    _, _, _, hot_sent, hot_got, _, _ = ep[target]
    injected = sum(x[2] for x in ep)
    delivered = sum(x[4] for x in ep)
    source = sum(x[5] for x in ep)
    network = sum(x[6] for x in ep)
    sums = list(map(sum, zip(*usable)))
    hops = sums[4]
    excess = sums[5] - hops
    assert hops and delivered
    at_hot = [p for p in usable if p[0] == hot]
    away = [p for p in usable if p[0] != hot]
    busiest = max(usable, key=lambda p: p[2])
    return dict(
        run=rid,
        family=group,
        workload=workload,
        level=level,
        target=target,
        topology=t,
        routing=topos[t],
        seed=int(seed),
        rate=float(m["nominal_rate"] if m else level),
        status=status,
        exit_code=rc,
        archive_latency=legacy,
        archive_tail_fraction=tail,
        hot_router=hot,
        busiest_router=busiest[0],
        busiest_input=busiest[1],
        links=len(active),
        delivered=delivered,
        injected=injected,
        net_change=injected - delivered,
        hot_injected_per_cycle=hot_sent / W,
        hot_received_per_cycle=hot_got / W,
        hot_net_change=hot_sent - hot_got,
        mean_link_util=sum(active) / W / len(active),
        max_link_util=max(active) / W,
        mean_input_occupancy=sums[2] / W / 256 / len(usable),
        max_mean_input_occupancy=busiest[2] / W / 256,
        peak_input_occupancy=max(p[3] for p in usable) / 256,
        hot_max_mean_occupancy=max(p[2] for p in at_hot) / W / 256,
        other_max_mean_occupancy=max(p[2] for p in away) / W / 256,
        hot_router_excess_share=(
            sum(p[5] - p[4] for p in at_hot) / excess if excess else 0
        ),
        input_departures=hops,
        mean_residence=sums[5] / hops,
        queue_excess=excess / hops,
        same_vc_wait=sums[6] / hops,
        other_stall=(excess - sums[6]) / hops,
        delayed_fraction=sums[7] / hops,
        source_wait=source / delivered,
        network_delay=network / delivered,
        delivery_latency=(source + network) / delivered,
        archive_log=old.relative_to(root).as_posix(),
        plan_sha256=plan,
        binary_sha256=binary,
    )


headers = {
    "links": "run channel source out_port sink in_port usable flits utilization",
    "inputs": "run router input usable flit_cycles peak_flits departures residence_sum behind_sum delayed max_residence mean_occupancy queue_excess same_vc_wait",
    "endpoints": "run endpoint router injected injected_to received source_wait_sum network_sum receive_rate",
}
metrics = "hot_injected_per_cycle hot_received_per_cycle hot_net_change mean_link_util max_link_util mean_input_occupancy max_mean_input_occupancy peak_input_occupancy hot_max_mean_occupancy other_max_mean_occupancy hot_router_excess_share mean_residence queue_excess same_vc_wait other_stall delayed_fraction source_wait network_delay delivery_latency".split()


def tables(base, partial=False):
    binary = json.loads((base / "environment.json").read_text())["binary_sha256"]
    detail = {k: [] for k in headers}
    data = []
    for j in jobs():
        if partial and not (base / "logs" / (runid(j) + ".txt.gz")).exists():
            continue
        data.append(readone(base, j, binary, detail))
    print(
        "Checked",
        len(data),
        "runs",
        collections.Counter(r["status"] for r in data),
        flush=True,
    )
    if partial:
        return
    assert len(data) == len(set(r["run"] for r in data)) == 585
    for d, suffix in [("configs", ".conf"), ("logs", ".txt.gz")]:
        paths = {
            x.relative_to(base / d).as_posix() for x in (base / d).rglob("*" + suffix)
        }
        assert paths == {r["run"] + suffix for r in data}
    assert len({r["plan_sha256"] for r in data}) == 151
    cols = ["family", "workload", "level", "target", "topology", "routing", "rate"]
    groups = collections.defaultdict(list)
    for r in data:
        groups[tuple(r[k] for k in cols)].append(r)
    assert len(groups) == 117
    summary = []
    for key, rs in groups.items():
        assert sorted(r["seed"] for r in rs) == list(seeds)
        x = dict(zip(cols, key))
        x["n"] = len(rs)
        x["thresholds"] = sum(r["status"] == "threshold" for r in rs)
        for k in metrics:
            x[k] = st.mean(r[k] for r in rs)
            x[k + "_sd"] = st.stdev(r[k] for r in rs)
        summary.append(x)
    lookup = {
        (r["workload"], r["level"], r["topology"], r["seed"], r["target"]): r
        for r in data
    }
    diffs = []
    for r in data:
        if r["target"] != 0:
            continue
        key = tuple(r[k] for k in ["workload", "level", "topology", "seed"])
        z = lookup[key + (27,)]
        row = {k: r[k] for k in ["family", "workload", "level", "topology", "seed"]}
        row.update({k: z[k] - r[k] for k in metrics})
        diffs.append(row)
    assert len(diffs) == 195
    for name, arr in [
        ("runs", data),
        ("summary", summary),
        ("paired_27_minus_0", diffs),
    ]:
        yield name + ".csv", [list(arr[0])] + [list(r.values()) for r in arr]
    for name, arr in detail.items():
        yield name + ".csv.gz", [headers[name].split()] + arr


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--partial", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    out = P("results")
    if not args.check and not args.partial:
        out.mkdir(exist_ok=True)
    for name, arr in tables(P("."), args.partial):
        buf = io.StringIO(newline="")
        csv.writer(buf, lineterminator="\n").writerows(arr)
        raw = buf.getvalue().encode()
        path = out / name
        if args.check:
            b = path.read_bytes()
            assert (gzip.decompress(b) if name.endswith(".gz") else b) == raw, name
        elif name.endswith(".gz"):
            with path.open("wb") as f:
                with gzip.GzipFile(filename="", fileobj=f, mode="wb", mtime=0) as z:
                    z.write(raw)
        else:
            path.write_bytes(raw)
        print(name, len(arr) - 1)


if __name__ == "__main__":
    main()
