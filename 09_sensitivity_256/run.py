"""256-endpoint hotspot probability sweep. Python 3.10+, Linux or Windows with Ubuntu WSL."""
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

ARCHIVE = BIN.parents[2] / '01_results'
def design():
    for top,p,rate64,seed in itertools.product(ROUTING, [10,20,30,40], ['0.02','0.03','0.04'], SEEDS):
        rate = format(Decimal(rate64)/4,'.5f')
        key = f'{top}_hotspot{p}_rate{rate}_seed{seed}'
        src = ARCHIVE / 'configs' / f'{top}_hotspot{p}_rate{rate64}_seed{seed}.conf'
        yield dict(run_id=key,endpoints=256,topology=top,routing=ROUTING[top],
                   destination=0,percentage=p,rate64=rate64,rate=rate,seed=seed,
                   expected_demand=str(Decimal(rate)*256*p/100),
                   base=src.relative_to(ROOT).as_posix())

def config(row):
    original = (ROOT/row['base']).read_text()
    result = original.replace('k = 8;', 'k = 16;').replace(
        'injection_rate = '+row['rate64']+';', 'injection_rate = '+row['rate']+';')
    template = ROOT / '07_scale_256/configs' / f"main_{row['topology']}_0_0.00500_{row['seed']}.conf"
    check = template.read_text().replace('0.00500',row['rate']).replace(
        'hotspot_mix({0,20})','hotspot_mix({0,'+str(row['percentage'])+'})')
    require(result == check, row)
    return result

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
        jobs=list(design())
        for i,result in enumerate(pool.map(execute,jobs),1):
            if i%15==0:
                print(i,len(jobs),result,flush=True)
