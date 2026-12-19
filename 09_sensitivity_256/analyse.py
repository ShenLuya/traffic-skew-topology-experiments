"""Parse all logs, compare matched conditions and verify re-runs. Python 3.10+."""
import argparse, collections, csv, hashlib, io, statistics, math
from decimal import Decimal
from pathlib import Path
from run import ROOT, HERE, ARCHIVE, METRICS, require, design, config, parse, SEEDS

def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))

def save(path, data, verify):
    buf = io.StringIO(newline='')
    w = csv.DictWriter(buf, fieldnames=list(data[0]), lineterminator='\n')
    w.writeheader()
    w.writerows(data)
    if verify:
        require(path.read_bytes() == buf.getvalue().encode(),path)
    else:
        path.write_bytes(buf.getvalue().encode())

def aggregate(rows, suffix):
    require(sorted(int(x['seed']) for x in rows)==SEEDS,rows)
    counts = collections.Counter(x['status'] for x in rows)
    vals = [float(x['latency']) for x in rows if x['status']!='T']
    require(sum(counts[k] for k in 'CMT')==5 and len(vals)==5-counts['T'],counts)
    d = {k+suffix:counts[k] for k in 'CMT'}
    d['mean'+suffix] = '%.6f'%statistics.mean(vals) if len(vals)==5 else ''
    d['sd'+suffix] = '%.6f'%statistics.stdev(vals) if len(vals)==5 else ''
    return d

def analyse(out, verify):
    old = read(ARCHIVE/'raw_runs.csv')
    ref = {r['run_id']:r for r in read(ROOT/'07_scale_256/runs.csv')}
    statuses = dict(converged_stop='C',maximum_sample_stop='M',threshold_exit='T')
    runs, comparisons, checks = [],[],[]
    groups = collections.defaultdict(list)
    for row in design():
        key = row['run_id']
        cfg = Path('configs',key+'.conf')
        log = Path('logs',key+'.txt')
        require((out/cfg).read_text()==config(row),key)
        result = parse(row,(out/log).read_bytes(),int((out/log.with_suffix('.exitcode')).read_text()))
        require(Decimal(row['rate'])*4==Decimal(row['rate64']),key)
        r = dict(**row,**result,config=cfg.as_posix(),log=log.as_posix())
        runs.append(r)
        groups[row['topology'],row['percentage'],row['rate64'],row['rate'],row['expected_demand']].append(r)
        if row['percentage']==20 and row['rate64']!='0.03':
            k = f"main_{row['topology']}_0_{row['rate']}_{row['seed']}"
            prev = ref[k]
            require((ROOT/'07_scale_256'/prev['config']).read_text()==config(row),key)
            for name in ['status','periods','exit_code',*METRICS]:
                require(str(r[name])==prev[name],(key,name,r[name],prev[name]))
            checks.append(dict(run_id=key,reference=k,match=True))
    require(len(runs)==180 and len(groups)==36 and len(checks)==30,'coverage')
    for (top,p,rate64,rate,demand), batch in groups.items():
        hist = [dict(r,status=statuses[r['status']]) for r in old if r['topology']==top
                and int(r['hotspot_percentage'])==p and Decimal(r['injection_rate'])==Decimal(rate64)]
        require(all(math.isclose(float(r['hotspot_offered_load']),float(demand)) for r in hist),batch)
        comparisons.append(dict(topology=top,percentage=p,rate64=rate64,rate256=rate,
                          expected_demand=demand,**aggregate(hist,'64'),**aggregate(batch,'256')))
    for name, data in [('runs',runs),('comparison',comparisons),('overlap',checks)]:
        save(out/(name+'.csv'),data,verify)
    files = sorted(p for p in out.rglob('*') if p.is_file() and '__pycache__' not in p.parts
                   and p.name!='SHA256SUMS.txt')
    manifest = ''.join(f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(out).as_posix()}\n'
                       for p in files).encode()
    if verify:
        require((out/'SHA256SUMS.txt').read_bytes()==manifest,'checksums')
    else:
        (out/'SHA256SUMS.txt').write_bytes(manifest)
    print(len(runs),'runs,',len(checks),'exact replications,',collections.Counter(r['status'] for r in runs))
    for r in comparisons:
        if r['rate64']=='0.04': print(*r.values())

if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('directory',nargs='?',type=Path,default=HERE)
    parser.add_argument('--verify',action='store_true')
    args = parser.parse_args()
    analyse(args.directory,args.verify)

