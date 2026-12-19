"""Read-only checks of the published Spark measurements and BookSim2 results."""
import csv
import hashlib
import itertools
import math
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SIM = ROOT / 'booksim64'
KEYS = ('pickup', 'dropoff', 'pair')
LEVELS = ('fixed', 'matched')
SEEDS = ('101', '202', '303', '404', '505')
TARGETS = ('0', '3', '27')
ROUTES = {'mesh': 'dor', 'torus': 'min_adapt', 'fattree': 'nca'}


def check(test, context):
    if not test:
        raise ValueError(context)


def table(path, *cols):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        data = list(csv.DictReader(stream))
    indexed = {tuple(r[c] for c in cols): r for r in data}
    check(len(indexed) == len(data), f'Duplicate keys in {path}')
    return indexed


def close(field, value):
    check(math.isclose(float(field), value, rel_tol=1e-9, abs_tol=1e-9), (field, value))


def checksums(folder):
    for line in (folder / 'SHA256SUMS.txt').read_text().splitlines():
        expected, name = line.split('  ', 1)
        check(hashlib.sha256((folder / name).read_bytes()).hexdigest() == expected, name)


def matrix(key, kind):
    path = ROOT / 'inputs' / f'{key}_{kind}.csv'
    with path.open() as stream:
        data = [list(map(int, row)) for row in csv.reader(stream)]
    check(len(data) == 64 and all(len(r) == 64 and min(r) >= 0 for r in data), path)
    return data


def verify_spark():
    tasks = table(ROOT / 'spark/task_bytes.csv', 'group', 'map_partition')
    totals = table(ROOT / 'spark/summary.csv', 'group')
    check(len(tasks) == 192 and len(totals) == 3, 'Spark coverage')
    for key in KEYS:
        counts = matrix(key, 'records')
        check(counts == matrix(key, 'received'), key)
        sizes = matrix(key, 'bytes')
        for i in range(64):
            task = tasks[key, str(i)]
            check(int(task['records']) == sum(counts[i]), task)
            check(int(task['shuffle_bytes']) == sum(sizes[i]), task)
        result = totals[key,]
        check(sum(map(sum, counts)) == int(result['rows']) == 2964624, key)
        for i in range(2):
            if i:
                for j in range(64):
                    sizes[j][j] = 0
            cols = list(map(sum, zip(*sizes)))
            check(sum(cols) == int(result['offdiag_bytes' if i else 'shuffle_bytes']), key)
            check(cols.index(max(cols)) == int(result['offdiag_peak_index' if i else 'peak_index_zero_based']), key)
            close(result['offdiag_peak_share' if i else 'peak_share'], max(cols) / sum(cols))
    return totals


def verify_runs(totals):
    maps = table(SIM / 'mappings.csv', 'case')
    data = table(SIM / 'runs.csv', 'workload', 'level', 'seed', 'target', 'topology')
    check(len(maps) == 90 and len(data) == 270, 'Simulation coverage')
    for folder, suffix in [('configs','conf'), ('logs','txt')]:
        check(len(list((SIM / folder).glob('*.' + suffix))) == 273, folder)
    for key, level, seed, node, topo in itertools.product(KEYS, LEVELS, SEEDS, TARGETS, ROUTES):
        case = '_'.join((key, level, seed, node))
        name = case + '_' + topo
        row = data[key, level, seed, node, topo]
        plan = maps[case,]
        peak = totals[key,]
        perm = list(map(int, plan['logical_to_physical'].split()))
        check(sorted(perm) == list(range(64)) and perm[int(peak['offdiag_peak_index'])] == int(node), case)
        rate = 0.075 if level == 'fixed' else 0.96 / (64 * float(peak['offdiag_peak_share']))
        close(row['nominal_rate'], rate)
        close(plan['nominal_rate'], rate)
        cfg = (SIM / 'configs' / (name + '.conf')).read_text()
        log = (SIM / 'logs' / (name + '.txt')).read_text()
        check(cfg.strip() in log and f'topology = {topo};' in cfg and f'seed = {seed};' in cfg, name)
        check(f'routing_function = {ROUTES[topo]};' in cfg and f'injection_rate = {rate:.12f};' in cfg, name)
        check(plan['plan_sha256'] in log and 'EXIT_CODE=255' in log and 'Total run time' in log, name)
        line, = re.findall(r'^APP_COUNTS (.+)$', log, re.M)
        n, issued, received, end, measured, latency, tail, finish = map(int, line.split())
        check(n == issued == received == int(plan['packets']) == int(row['packets']), name)
        check(measured == int(row['measured']) == int(plan['measured']) and latency == int(row['latency_sum']), name)
        check(0 <= tail == int(row['drained_measured']) <= n-end and finish == int(row['finish_cycle']), name)
        close(row['latency_mean'], latency / measured)
        close(row['drain_fraction'], tail / measured)
    for topo in ROUTES:
        log = (SIM / 'logs' / (topo + '_control.txt')).read_text()
        ref = 'fattree64' if topo == 'fattree' else 'mesh_torus'
        path = ROOT.parent / 'paper_reproduction/data' / (ref + '_raw_runs.csv')
        with path.open(encoding='utf-8-sig') as stream:
            row, = [r for r in csv.DictReader(stream) if r['topology'] == topo and r['traffic'] == 'hotspotmix'
                    and float(r['injection_rate']) == 0.075 and r['seed'] == '101']
        for label, key in [('Packet latency','latency'),('Injected flit rate','injected_rate'),('Accepted flit rate','accepted_rate')]:
            value, = re.findall('^' + label + r' average = ([\d.eE+-]+) \(1 samples\)', log, re.M)
            close(row[key], float(value))
    return data


def verify_results(data):
    summary = table(SIM / 'summary.csv', 'workload', 'level', 'target', 'topology')
    pairs = table(SIM / 'paired.csv', 'workload', 'level', 'seed')
    ranks = table(SIM / 'rankings.csv', 'workload', 'level')
    check((len(summary), len(pairs), len(ranks)) == (54, 30, 6), 'Derived tables')
    for key, level in itertools.product(KEYS, LEVELS):
        rank = ranks[key, level]
        same = opposite = 0
        for seed in SEEDS:
            row = pairs[key, level, seed]
            for node in TARGETS:
                m, t = [float(data[key, level, seed, node, top]['latency_mean']) for top in ('mesh','torus')]
                close(row[node], m-t)
            a, z = float(row['0']), float(row['27'])
            check(row['same_direction_reversal'] == str(a < 0 < z), row)
            check(row['opposite_direction_reversal'] == str(z < 0 < a), row)
            same += int(a < 0 < z)
            opposite += int(z < 0 < a)
        check((same, opposite) == (int(rank['same_dir_pairs']), int(rank['opposite_dir_pairs'])), rank)
        for node in TARGETS:
            means = {}
            for topo in ROUTES:
                x = [float(data[key, level, seed, node, topo]['latency_mean']) for seed in SEEDS]
                row = summary[key, level, node, topo]
                means[topo] = statistics.mean(x)
                close(row['mean'], means[topo])
                close(row['sd'], statistics.stdev(x))
            close(rank['mesh_minus_torus_' + node], means['mesh'] - means['torus'])


if __name__ == '__main__':
    checksums(ROOT)
    checksums(SIM)
    verify_results(verify_runs(verify_spark()))
    print('Verified 9 matrices, 192 tasks, 90 mappings, 270 simulations, 3 controls and 30 pairs.')
