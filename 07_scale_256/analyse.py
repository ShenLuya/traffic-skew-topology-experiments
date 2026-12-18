"""Recompute derived tables from the new batch and historical five-seed logs."""
from run import ROOT, HERE, METRICS, SEEDS, design, parse, config, require
import csv, io, math, re, statistics, sys
from collections import Counter, defaultdict

out = HERE if len(sys.argv)<2 or sys.argv[1]=='--verify' else ROOT/sys.argv[1]
check = '--verify' in sys.argv
records = []
def write(name,rows):
    stream=io.StringIO()
    w=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    path=out/name
    if check:
        require(path.read_text(encoding='utf8')==stream.getvalue(),name)
    else:
        path.write_bytes(stream.getvalue().encode())

def historical(row):
    top=row['topology']
    dest={'7':'3','119':'27'}.get(row['destination'],row['destination'])
    rate,seed = row['rate64'],row['seed']
    pattern='uniform' if dest=='uniform' else 'hotspotmix'
    if dest in ('3','27'):
        glob=f'05_supp*/logs/{top}_hotspot_node{dest}_rate{rate}_seed{seed}.txt'
    elif top=='fattree':
        glob=f'02_booksim*/02_fat*/logs/fattree64_{pattern}_{rate}_seed{seed}.txt'
    else:
        glob=f'02_booksim*/01_mesh*/logs/{top}_{pattern}_rate{rate}_seed{seed}.txt'
    paths=list(ROOT.glob(glob))
    require(len(paths)==1,glob)
    path=paths[0]
    s=path.read_text(encoding='utf8',errors='replace')
    samples=len(re.findall(r'^latency change\s*=',s,re.M))
    status='T' if 'Simulation unstable' in s else ('M' if samples>=10 else 'C')
    vals={}
    for k,v in METRICS.items():
        z=re.findall('^'+v+r' average = ([\d.eE+-]+) \(1 samples\)$',s,re.M)
        require(len(z)==int(status!='T'),(path,k))
        vals[k]=float(z[0]) if z else None
    return dict(row,endpoints=64,destination=dest,rate=rate,log=path.relative_to(ROOT).as_posix(),
                periods=samples,status=status,**vals)
    
batch=list(design())
require(len({r['run_id'] for r in batch})==306,'design')
for kind,ext in [('logs','txt'),('logs','exitcode'),('configs','conf')]:
    require({p.stem for p in (out/kind).glob('*.'+ext)}=={r['run_id'] for r in batch},(kind,ext))
groups=defaultdict(list)
for row in batch:
    key=row['run_id']
    file=out/'logs'/(key+'.txt')
    source=out/'configs'/(key+'.conf')
    require(source.read_text()==config(row),key)
    rc=int(file.with_suffix('.exitcode').read_text())
    raw=file.read_bytes()
    require(not re.search(rb'(?i)(?:/home/|/mnt/|[A-Z]:\\|@gmail|/Users/|deadlock|assertion failed)',raw),key)
    result=parse(row,raw,rc)
    records.append(dict(row,**result,log='logs/'+file.name,config='configs/'+source.name))
    if row['phase']=='check64':
        continue
    for x in [records[-1],historical(row)]:
        groups[x['endpoints'],x['topology'],x['rate64'],x['destination']].append(x)

require(len(groups)==120,'cells')
write('runs.csv',records)
summary={}
for k,rows in groups.items():
    count=Counter(x['status'] for x in rows)
    require(sorted(x['seed'] for x in rows)==SEEDS,k)
    n,t,r,d=k
    rate=float(rows[0]['rate'])
    lat=[x['latency'] for x in rows if x['status']!='T']
    ratios=[x['accepted_rate']/x['injected_rate'] for x in rows if x['status']!='T']
    mean=statistics.mean(lat) if len(lat)==5 else None
    sd=statistics.stdev(lat) if len(lat)==5 else None
    load=round(n*0.2*rate,6) if d!='uniform' else None
    summary[k]=dict(endpoints=n,topology=t,rate64=r,injection_rate=rows[0]['rate'],
        destination=d,hotspot_load=load,above_bound=int(load>1) if load else None,
        C=count['C'],M=count['M'],T=count['T'],mean_cycles=mean,sd_cycles=sd,
        ci95_half_width=sd*2.7764451051977987/math.sqrt(5) if sd is not None else None,
        mean_accepted_over_injected=statistics.mean(ratios) if len(lat)==5 else None,LDF=None)
for (n,t,r,d),a in summary.items():
    ref=summary[n,t,r,'uniform']['mean_cycles']
    if d!='uniform' and ref and a['mean_cycles']:
        a['LDF']=a['mean_cycles']/ref
write('comparison.csv',[summary[k] for k in sorted(summary)])
for phase in ['check64','main','position']:
    print(phase,Counter(x['status'] for x in records if x['phase']==phase))
for n in [64,256]:
    print(n,Counter(x['status'] for k,v in groups.items() if k[0]==n and k[3] in ('0','uniform') for x in v))
    for d in (['0','3','27'] if n==64 else ['0','7','119']):
        for t in ['mesh','torus','fattree']:
            a=summary[n,t,'0.075',d]
            print(n,t,d,[(v['latency'],v['status']) for v in groups[n,t,'0.075',d]],a['mean_cycles'],a['LDF'])
print('VERIFIED',len(records),'executions and',len(summary),'five-seed cells across two scales')

# Same pre-drain point for the position contrast, as a sensitivity check.
fixed=[]
for (n,t,r,d),rows in sorted(groups.items()):
    if r!='0.075' or d=='uniform':
        continue
    values=[]
    for row in rows:
        path=(ROOT if n==64 else out)/row['log']
        raw=path.read_text(encoding='utf8',errors='replace')
        periods=re.split(r'^latency change\s*=',raw,flags=re.M)
        require(len(periods)>=7,path)
        found=re.findall(r'^Packet latency average = ([\d.eE+-]+)\s*$',periods[5],re.M)
        require(len(found)==1,(path,found))
        values.append(float(found[0]))
    fixed.append(dict(endpoints=n,topology=t,destination=d,rate=rows[0]['rate'],
                      **{'seed_'+str(z):v for z,v in zip(SEEDS,values)},
                      mean_at_6000=statistics.mean(values)))
write('checkpoint6000.csv',fixed)
