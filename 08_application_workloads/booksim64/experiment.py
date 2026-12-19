from pathlib import Path as P
import os,sys,subprocess as sp,re,hashlib,shutil,concurrent.futures as cf,csv,random,itertools,collections,statistics as st,platform,json
os.chdir(P(__file__).resolve().parent)
root=P('../..')
src=next(root.glob('06*/*/02*/src'))
build=P('build')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for l in P('../SHA256SUMS.txt').read_text().splitlines():
 h,f=l.split('  ')
 assert sha(P('..')/f)==h,(f,h)
for f in ('build','configs','logs','schedules'):P(f).mkdir(exist_ok=True)
def compile_sim():
 shutil.copytree(src,build,dirs_exist_ok=True,ignore=shutil.ignore_patterns('booksim','*.o','*.d'))
 t=(src/'trafficmanager.cpp').read_text()
 def insert(pattern,code):
  nonlocal t
  match=re.search(pattern,t)
  assert match,pattern
  t=t[:match.end()]+code+t[match.end():]
 t="""#include <cstdlib>
#include <fstream>
#include <stdexcept>
#include <vector>
#include <iostream>
namespace App {
struct Event {int time,dest;};
static std::vector<Event> plan[64];
static int index_[64]={},dest_[64]={},issued=0,received=0,total=0,measured=0,atEnd=0;
static long long latency=0,tail=0;
static bool enabled=false;
static int warm=3000,stop=12000;
}
"""+t
 insert(r'void\s+TrafficManager::_Inject\s*\([^)]*\)\s*\{',"""
 if(App::enabled) {
   for(int i=0;i<64;++i) {
     auto &v=App::plan[i];
     int &j=App::index_[i];
     if(j<(int)v.size() && v[j].time<=_time && _partial_packets[i][0].empty()){
       App::dest_[i]=v[j].dest;
       ++_requestsOutstanding[i];
       _GeneratePacket(i,1,0,v[j].time);
       ++j; ++App::issued;
     }
   }
   return;
 }
""")
 assert '_requestsOutstanding' in t.replace('++_requestsOutstanding[i];','')
 assert 'int packet_destination = _traffic_pattern[cl]->dest(source);' in t
 t=t.replace('int packet_destination = _traffic_pattern[cl]->dest(source);','int packet_destination = App::enabled ? App::dest_[source] : _traffic_pattern[cl]->dest(source);')
 insert(r'void\s+TrafficManager::_RetireFlit\s*\([^)]*\)\s*\{',"""
 if(App::enabled) {
   if(!f->head || !f->tail || f->dest!=dest) throw std::runtime_error("unexpected delivery");
   App::received++;
   if(f->ctime>=App::warm) {
     ++App::measured;
     App::latency += _time-f->ctime;
     if(_time>=App::stop) ++App::tail;
   }
 }
""")
 insert(r'bool\s+TrafficManager::_SingleSim\s*\([^)]*\)\s*\{',"""
 if(const char *path=std::getenv("APP_PLAN")) {
   App::enabled=true;
   if(_nodes!=64 || _time!=0) throw std::runtime_error("requires 64 endpoints and fresh clock");
   std::ifstream in(path);
   int a,b,c;
   while(in>>a>>b>>c) {
     if(a<0||a>=App::stop||b<0||b>=64||c<0||c>=64||b==c ||
       (!App::plan[b].empty() && App::plan[b].back().time>=a)) throw std::runtime_error("bad schedule");
     App::plan[b].push_back({a,c}); ++App::total;
   }
   if(!in.eof()||!App::total) throw std::runtime_error("empty schedule");
   _sim_state=warming_up;
   while(_time<App::warm) _Step();
   _ClearStats();
   _sim_state=running;
   while(_time<App::stop) _Step();
   App::atEnd=App::received;
   while(App::received<App::total && _time<60000) _Step();
   std::cout<<"APP_COUNTS "<<App::total<<" "<<App::issued<<" "<<App::received<<" "<<App::atEnd<<" "<<App::measured<<" "<<App::latency<<" "<<App::tail<<" "<<_time<<std::endl;
   if(App::received!=App::total || App::issued!=App::total) throw std::runtime_error("drain limit");
   return true;
 }
""")
 (build/'trafficmanager.cpp').write_text(t)
 P('trafficmanager.diff').write_text(''.join(__import__('difflib').unified_diff((src/'trafficmanager.cpp').read_text().splitlines(True),t.splitlines(True),fromfile='a/trafficmanager.cpp',tofile='b/trafficmanager.cpp')))
 with open('build/compile.log','w') as o:sp.run(['make','-j4','-o','config.y','-o','config.l','all'],stdout=o,stderr=sp.STDOUT,cwd=build,check=True)
 print('built',sha(build/'booksim'),flush=True)
topos={'mesh':'dor','torus':'min_adapt','fattree':'nca'}
seeds=[101,202,303,404,505]
def config(t):
 c=next(root.glob('02*/01*/configs/mesh_hot*')).read_text()
 return re.sub('injection_rate = .*?;', 'injection_rate = 0.075;',c.replace('mesh',t).replace('dor',topos[t]))
def check():
 for t in topos:
  cfg=P('configs',t+'_control.conf')
  cfg.write_text(config(t))
  log=P('logs',t+'_control.txt')
  r=sp.run(['build/booksim',str(cfg),'seed=101'],capture_output=True,text=True,timeout=90)
  log.write_text(r.stdout+r.stderr)
  f='fattree64' if t=='fattree' else 'mesh_torus'
  row,=[x for x in csv.DictReader((root/'paper_reproduction/data'/ (f+'_raw_runs.csv')).open(encoding='utf-8-sig')) if x['topology']==t and x['traffic']=='hotspotmix' and float(x['injection_rate'])==0.075 and x['seed']=='101']
  for var,k in [('Packet latency','latency'),('Injected flit rate','injected_rate'),('Accepted flit rate','accepted_rate')]:
   z=re.findall('^'+var+r' average = ([0-9.eE+\-]+) \(1 samples\)',r.stdout,re.M)
   assert z and float(z[-1])==float(row[k]),(t,k,z,row[k],r.returncode)
  print(t,'control PASS',row['latency'],r.returncode,flush=True)
  assert r.returncode==255
def generate():
 import bisect
 with open('mappings.csv','w',newline='') as m:
  w=csv.writer(m)
  w.writerow(['case','seed','hot','target','nominal_rate','logical_to_physical','packets','measured','peak_offered_per_cycle','plan_sha256'])
  batch=[]
  for name in ['pickup','dropoff','pair']:
   a=[list(map(int,r)) for r in csv.reader(P('../inputs/'+name+'_bytes.csv').open())]
   for i in range(64):a[i][i]=0
   rows=list(map(sum,a));cols=list(map(sum,zip(*a)))
   hot=cols.index(max(cols))
   cum=[list(itertools.accumulate(x)) for x in a]
   for level,rate in [('fixed',.075),('matched',.96*sum(rows)/64/max(cols))]:
    for seed in seeds:
     g=random.Random(seed)
     bg=list(range(64));random.Random(seed+10000).shuffle(bg)
     prob=[64*rate*x/sum(rows) for x in rows]
     assert max(prob)<1
     events=[]
     for i in range(64):
      import math
      u=-1
      while True:
       u+=1+int(math.log1p(-g.random())/math.log1p(-prob[i]))
       if u>=12000:break
       j=bisect.bisect_right(cum[i],g.randrange(rows[i]))
       events.append((u,i,j))
     events.sort()
     measured=sum(u>=3000 for u,i,j in events)
     peak=sum(j==hot for u,i,j in events)/12000
     for target in [0,3,27]:
      place=bg.copy()
      k=place.index(target)
      place[hot],place[k]=place[k],place[hot]
      assert sorted(place)==list(range(64)) and place[hot]==target
      case=f'{name}_{level}_{seed}_{target}'
      path=P('schedules',case+'.txt')
      path.write_text(''.join(f'{u} {place[i]} {place[j]}\n' for u,i,j in events))
      w.writerow([case,seed,hot,target,rate,' '.join(map(str,place)),len(events),measured,peak,sha(path)])
      for t in topos:batch.append((case,t,rate,len(events),measured,peak))
 return batch
def run(args):
 case,t,rate,n,nm,peak=args
 name,level,seed,target=case.split('_')
 path=P('schedules',case+'.txt')
 f=case+'_'+t
 cfg=P('configs',f+'.conf')
 cfg.write_text(config(t).replace('hotspot_mix({0,20})','uniform').replace('0.075;',f'{rate:.12f};')+f'seed = {seed};\n')
 log=P('logs',f+'.txt')
 r=sp.run(['build/booksim',str(cfg)],env=dict(os.environ,APP_PLAN=str(path)),capture_output=True,text=True,timeout=180)
 log.write_text('APP_PLAN='+str(path)+' sha256='+sha(path)+'\n'+r.stdout+r.stderr+f'\nEXIT_CODE={r.returncode}\n')
 z=re.findall('^APP_COUNTS (.*)$',r.stdout,re.M)
 assert len(z)==1 and r.returncode==255 and 'Total run time' in r.stdout,(case,t,r.returncode,r.stdout[-300:],r.stderr[-500:])
 total,issued,received,atEnd,measured,latency,tail,cycles=map(int,z[0].split())
 assert n==total==issued==received and measured==nm and latency>0 and tail<=total-atEnd
 return [name,level,seed,target,t,rate,peak,total,measured,latency,latency/measured,cycles,tail,tail/measured,r.returncode]
def main():
 if '--reuse' not in sys.argv:compile_sim()
 check()
 jobs=generate()
 P('environment.json').write_text(json.dumps({'os':platform.platform(),'python':sys.version,'compiler':sp.check_output(['g++','--version'],text=True).splitlines()[0],'binary':sha(build/'booksim'),'source':str(src),'trafficmanager_original':sha(src/'trafficmanager.cpp')},indent=2))
 print('jobs',len(jobs),flush=True)
 with open('runs.csv','w',newline='') as f,cf.ThreadPoolExecutor(4) as pool:
  w=csv.writer(f);w.writerow('workload level seed target topology nominal_rate offered_hot packets measured latency_sum latency_mean finish_cycle drained_measured drain_fraction exit'.split())
  for i,row in enumerate(pool.map(run,jobs)):
   w.writerow(row)
   if i%15==0:print(i+1,row,flush=True);f.flush()
 print('finished',flush=True)
if __name__=='__main__':main()
