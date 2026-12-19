"""Reconstruct directed read counts from Loghub HDFS v3. No host IDs are exported."""

import csv, hashlib, re, sys, zipfile
from pathlib import Path
from collections import Counter, defaultdict


def extract(z, clients):
    name = f"tracebench/NM_CL_r_{clients:02d}C_1to19B_0to120INT_50RT_10WT/event.csv"
    seek, send, recv, named = (Counter() for _ in range(4))
    failed = set()
    owners = defaultdict(set)
    with z.open(name) as f:
        header = next(f).strip().split(b",")
        assert header[5] == b"HostAddress" and header[8] == b"Description"
        for line in f:
            task, tid, op, start, end, host, role, agent, desc = line.rstrip().split(
                b",", 8
            )
            if op == b"checksumOk" and not desc.lower().startswith(b"success:"):
                failed.add(task)
            if op not in (b"blockSeekTo", b"sendBlock", b"OP: receive block"):
                continue
            assert desc.lower().startswith(b"success:")
            if op == b"blockSeekTo":
                src, blk = re.search(
                    rb"chosenNode = ([\d.]+):50010 for (blk_-?\d+_\d+)", desc
                ).groups()
                assert role.startswith(b"client") and src != host
                seek[task, src, blk, host] += 1
                owners[task].add(host)
            elif op == b"sendBlock":
                assert role.startswith(b"datanode")
                send[task, host] += 1
                if b"blk_" in desc:
                    named[task, host, desc.split()[-1]] += 1
                else:
                    assert desc.endswith(b"send a block")
            else:
                recv[task, host] += 1
    assert max(seek.values()) == 1 and all(len(x) == 1 for x in owners.values())
    assert send == Counter((t, s) for t, s, b, d in seek)
    assert recv == Counter((t, d) for t, s, b, d in seek)
    assert not (named - Counter((t, s, b) for t, s, b, d in seek))
    selected = [(s, d) for t, s, b, d in seek if t not in failed]
    sources = sorted(set(s for s, d in selected))
    dests = sorted(set(d for s, d in selected))
    assert (
        len(sources) == 50 and len(dests) == clients and set(sources).isdisjoint(dests)
    )
    nodes = sources + dests
    a = [[0] * 64 for _ in range(64)]
    for s, d in selected:
        a[nodes.index(s)][nodes.index(d)] += 1
    cols = list(map(sum, zip(*a)))
    assert sum(cols) == len(selected) and cols.count(max(cols)) == 1
    with open(f"reads{clients}.csv", "w", newline="") as f:
        csv.writer(f, lineterminator="\n").writerows(a)
    return [
        clients,
        len(owners),
        len(seek),
        sum(named.values()),
        len(failed),
        len(selected),
        cols.index(max(cols)),
        max(cols),
        max(cols) / sum(cols),
        " ".join(map(str, cols[50 : 50 + clients])),
    ]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    path = Path(sys.argv[1])
    assert (
        hashlib.md5(path.read_bytes()).hexdigest() == "c69999ff28933d2b163170d26c2faf64"
    )
    with zipfile.ZipFile(path) as z, open("audit.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "clients tasks reads named_sends excluded_tasks retained busiest busiest_reads share client_reads".split()
        )
        for n in (5, 10):
            row = extract(z, n)
            print(row)
            w.writerow(row)
