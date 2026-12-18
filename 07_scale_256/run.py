"""Scale comparison. Python 3.10+, Linux or Windows with Ubuntu WSL."""
from pathlib import Path
import argparse, csv, hashlib, itertools, os, re, subprocess
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BIN = ROOT / '06_sensitivity_experiments/hotspot_percentage_sensitivity_completed_20261125/02_booksim2_reproduction_environment/src/booksim'
DIGEST = 'f5e8b8b6e2e87ef9794558158464d292b58fd1eee14cd207aa9dcc7a1c59700a'
SEEDS = [101,202,303,404,505]
RATES = ['0.02','0.04','0.06','0.07','0.075','0.08','0.10']
ROUTING = dict(mesh='dor',torus='min_adapt',fattree='nca')
METRICS = dict(latency='Packet latency',injected_rate='Injected flit rate',accepted_rate='Accepted flit rate')

def require(condition, info):
    if not condition:
        raise ValueError(info)

def design():
    for phase, rates, targets, seeds in [
        ('check64',['0.04'],['uniform','0'],[101]),
        ('main',RATES,['uniform','0'],SEEDS),
        ('position',['0.06','0.075','0.08'],['7','119'],SEEDS)]:
        for rate,target,seed,top in itertools.product(rates,targets,seeds,ROUTING):
            n = 64 if phase=='check64' else 256
            pattern = 'uniform' if target=='uniform' else 'hotspotmix'
            suffix = '_0.04_seed101.conf' if top=='fattree' else '*base.conf'
            base, = ROOT.glob('02_booksim_main_experiments/0[12]*/configs/'+top+'*'+pattern+suffix)
            value = format(Decimal(rate)*64/n,'.5f')
            key = f'{phase}_{top}_{target}_{value}_{seed}'
            yield dict(run_id=key,phase=phase,endpoints=n,topology=top,routing=ROUTING[top],
                       destination=target,rate64=rate,rate=value,seed=seed,
                       base=base.relative_to(ROOT).as_posix())

def config(row):
    s = (ROOT/row['base']).read_text().strip()
    vals = dict(re.findall(r'^(\w+) = (.*);$',s,re.M))
    dest = row['destination']
    expected = 'uniform' if dest=='uniform' else 'hotspot_mix({0,20})'
    for key,value in dict(topology=row['topology'],traffic=expected,routing_function=row['routing'],
                          k='8',n='2',packet_size='1',sim_count='1',num_vcs='16',vc_buf_size='16',
                          warmup_periods='3',sample_period='1000').items():
        require(vals.get(key)==value,(row,key,vals))
    require('seed' not in vals,row)
    if row['endpoints']==256:
        s=s.replace('k = 8;', 'k = 16;')
    s=s.replace('hotspot_mix({0,20})','hotspot_mix({'+dest+',20})')
    return re.sub(r'^injection_rate = .*;$','injection_rate = '+row['rate']+';',s,flags=re.M)+'\n'

def parse(row,raw,rc):
    s=raw.decode('utf8').replace('\r\n','\n')
    key=row['run_id']
    require(config(row).strip() in s and 'OVERRIDE Parameter: seed='+str(row['seed']) in s,key)
    require(re.search(r'^Total run time [\d.eE+-]+\s*\Z',s,re.M),key+' incomplete')
    samples=len(re.findall(r'^latency change\s*=',s,re.M))
    threshold='Simulation unstable' in s
    require(rc==(0 if threshold else 255),(key,rc,threshold,s[-200:]))
    require(0<samples<=10 or (threshold and samples==0),(key,samples))
    status='T' if threshold else ('M' if samples==10 else 'C')
    results=dict(status=status,periods=samples,exit_code=rc)
    for name,metric in METRICS.items():
        v=re.findall('^'+metric+r' average = ([\d.eE+-]+) \(1 samples\)$',s,re.M)
        require(len(v)==int(not threshold),(key,name,v))
        results[name]=None if threshold else float(v[0])
        require(threshold or 0<results[name]<float('inf'),key)
    if row['phase']=='check64':
        name='fattree64' if row['topology']=='fattree' else 'mesh_torus'
        with (ROOT/f'paper_reproduction/data/{name}_raw_runs.csv').open(encoding='utf-8-sig') as f:
            ref,=[r for r in csv.DictReader(f) if r['topology']==row['topology']
                  and r['traffic']==('uniform' if row['destination']=='uniform' else 'hotspotmix')
                  and float(r['injection_rate'])==0.04 and r['seed']=='101']
        require(status=='C' and all(results[k]==float(ref[k]) for k in METRICS),(row,results,ref))
    return results

def execute(row):
    key=row['run_id']
    cfg=out/'configs'/(key+'.conf')
    log=out/'logs'/(key+'.txt')
    rcfile=log.with_suffix('.exitcode')
    if not log.exists():
        cfg.write_bytes(config(row).encode())
        cmd=['wsl.exe','-d','Ubuntu','--exec'] if os.name=='nt' else []
        cmd+=['./'+BIN.relative_to(ROOT).as_posix(),cfg.relative_to(ROOT).as_posix(),'seed='+str(row['seed'])]
        job=subprocess.run(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=300)
        try:
            parse(row,job.stdout,job.returncode)
        except Exception:
            (out/(key+'.diagnostic')).write_bytes(job.stdout)
            raise
        rcfile.write_bytes(f'{job.returncode}\n'.encode())
        log.write_bytes(job.stdout)
    require(cfg.read_text()==config(row),key)
    return parse(row,log.read_bytes(),int(rcfile.read_text()))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',help='New folder name under repository root, or resume a partial batch')
    p.add_argument('--jobs',type=int,default=6)
    args=p.parse_args()
    require(re.fullmatch('[A-Za-z0-9_-]+',args.directory),args.directory)
    out=ROOT/args.directory
    require(hashlib.sha256(BIN.read_bytes()).hexdigest()==DIGEST,'wrong binary')
    for folder in ['logs','configs']:
        (out/folder).mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(args.jobs) as pool:
        for phase in ['check64','main','position']:
            jobs=[r for r in design() if r['phase']==phase]
            for i,result in enumerate(pool.map(execute,jobs),1):
                if i%30==0 or i==len(jobs):
                    print(phase,i,len(jobs),result,flush=True)
