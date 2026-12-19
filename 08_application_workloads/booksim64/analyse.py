import csv, os, hashlib, re, sys, itertools
from pathlib import Path as P
import numpy as np
import pandas as pd
os.chdir(P(__file__).resolve().parent)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
X=pd.read_csv('runs.csv')
M=pd.read_csv('mappings.csv')
assert len(X)==270 and len(M)==90 and M.case.nunique()==90
names=['pickup','dropoff','pair']
labels=['上车区','下车区','起终点组合']
levels=['fixed','matched']
seeds=[101,202,303,404,505]
nodes=[0,3,27]
ts=['mesh','torus','fattree']
assert set(X.iloc[:,:5].itertuples(index=False,name=None))==set(itertools.product(names,levels,seeds,nodes,ts))
assert len(list(P('logs').glob('*.txt')))==273
paired={}
for r in M.itertuples():
 name,level,seed,target=r.case.split('_')
 p=P('schedules',r.case+'.txt')
 assert sha(p)==r.plan_sha256
 perm=np.array(list(map(int,r.logical_to_physical.split())))
 assert sorted(perm)==list(range(64)) and perm[r.hot]==int(target)
 a=np.loadtxt(p,dtype=np.int32)
 assert a.shape==(r.packets,3)
 assert (a[:,0]>=0).all() and (a[:,0]<12000).all() and (a[:,1:]>=0).all() and (a[:,1:]<64).all() and (a[:,1]!=a[:,2]).all()
 assert len(np.unique(a[:,0]*64+a[:,1]))==len(a)
 assert np.count_nonzero(a[:,0]>=3000)==r.measured
 assert abs((a[:,2]==int(target)).sum()/12000-r.peak_offered_per_cycle)<1e-10
 a[:,1:]=np.argsort(perm)[a[:,1:]]
 h=hashlib.sha256(a.tobytes()).hexdigest()
 assert paired.setdefault((name,level,seed),h)==h
 for t in ts:
  f=r.case+'_'+t
  log=P('logs',f+'.txt').read_text(errors='replace')
  assert r.plan_sha256 in log and 'EXIT_CODE=255' in log and 'Total run time' in log
  line,=re.findall(r'^APP_COUNTS (.+)$',log,re.M)
  n,i,k,end,m,lat,tail,fin=map(int,line.split())
  z=X[(X.workload==name)&(X.level==level)&(X.seed==int(seed))&(X.target==int(target))&(X.topology==t)].iloc[0]
  assert n==i==k==r.packets==z.packets and m==r.measured==z.measured and lat==z.latency_sum and tail==z.drained_measured and fin==z.finish_cycle and abs(lat/m-z.latency_mean)<1e-8
  assert 0<=tail<=n-end and fin>=12000 and fin<=60000
print('verified',len(paired),'logical plans',len(M),'placements',len(X),'runs')
g=X.groupby(['workload','level','target','topology'])
summary=g.agg(n=('seed','size'),mean=('latency_mean','mean'),sd=('latency_mean','std'),min_latency=('latency_mean','min'),max_latency=('latency_mean','max'),rate=('nominal_rate','mean'),max_drain=('drain_fraction','max')).reset_index()
assert (summary.n==5).all()
summary['ci95_half']=summary.sd*2.776445105/np.sqrt(5)
summary.to_csv('summary.csv',index=False)
z=X.pivot(index=['workload','level','seed'],columns=['target','topology'],values='latency_mean')
D=pd.DataFrame({str(i):z[i,'mesh']-z[i,'torus'] for i in nodes})
D['same_direction_reversal']=(D['0']<0)&(D['27']>0)
D['opposite_direction_reversal']=(D['0']>0)&(D['27']<0)
D.to_csv('paired.csv')
table=['|分区键|负载|每端点注入率|热点位置|Mesh|Torus|Fat-Tree|Mesh 延迟更低的配对数（对 Torus）|','|---|---|---:|---:|---:|---:|---:|---:|']
ratios=[]
for name,label in zip(names,labels):
 for level,desc in zip(levels,['固定注入率','匹配热点压力']):
  d=D.loc[name,level]
  roll=[]
  for i in nodes:
   sub=summary[(summary.workload==name)&(summary.level==level)&(summary.target==i)].set_index('topology')
   v=[sub.loc[t,'mean'] for t in ts]
   cnt=int((d[str(i)]<0).sum())
   table.append(f'|{label}|{desc}|{sub.rate.iloc[0]:.6f}|{i}|{v[0]:.3f}|{v[1]:.3f}|{v[2]:.3f}|{cnt}/5|')
   roll.append(v[0]-v[1])
  ratios.append([name,level,*roll,int(d.same_direction_reversal.sum()),int(d.opposite_direction_reversal.sum())])
print('\n'.join(table))
print(ratios)
print('max drain',X.drain_fraction.max(),'total',X.packets.sum(),'measured',X.measured.sum(),'drain',X.groupby(['workload','level']).drain_fraction.max())
pd.DataFrame(ratios,columns='workload level mesh_minus_torus_0 mesh_minus_torus_3 mesh_minus_torus_27 same_dir_pairs opposite_dir_pairs'.split()).to_csv('rankings.csv',index=False)
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig,axs=plt.subplots(2,3,figsize=(11,6.7),constrained_layout=True)
for col,name in enumerate(names):
 for row,level in enumerate(levels):
  ax=axs[row,col];d=D.loc[name,level].iloc[:,:3].values
  ax.axhline(0,ls='--',color='0.4',lw=1)
  ax.plot(np.arange(3),d.T,'o-',lw=1,color='#85a5c6',ms=3,alpha=.8)
  ax.plot(np.arange(3),d.mean(0),'o-',lw=2.2,color='#aa4115',ms=5)
  ax.set_xticks(range(3),['0','3','27']);ax.set_xlim(-.2,2.2)
  ax.spines[['right','top']].set_visible(False)
  ax.set_title(['Pickup','Drop-off','Origin and destination'][col]+'  |  '+['Fixed rate','Matched pressure'][row],fontsize=10)
  if not col:ax.set_ylabel('Mesh minus Torus (cycles)')
  if row:ax.set_xlabel('Peak destination node')
fig.suptitle('Positive values favor Torus   •   Negative values favor Mesh\nBlue: paired runs     Orange: five-run mean',fontsize=13)
fig.savefig('paired.png',dpi=180)
fig.savefig('paired.pdf')
body="""# Spark 分区通信驱动的 64 端点仿真

这组实验检验 20% 合成热点下观察到的方向能否在三张应用矩阵中复现。原方向要求节点 0 的 Mesh 平均延迟低于 Torus，节点 27 的 Mesh 平均延迟高于 Torus。下面是每个条件五次运行的平均包延迟（周期），最后一列统计同一位置下 Mesh 比 Torus 更快的次数。读 paired.csv 可核实每对种子是否在两个位置同时满足条件。

"""+'\n'.join(table)+'\n\n'
for r in ratios:
 body+=f"- {labels[names.index(r[0])]}，{['固定注入率','匹配热点压力'][levels.index(r[1])]}，均值{'符合' if r[2]<0<r[4] else '未复现'}原方向，同方向反转 {r[5]}/5，反方向 {r[6]}/5。\n"
body+="""
## 方法与适用范围

使用上级目录 inputs 的三张 64×64 Spark 压缩字节矩阵。同号发送与接收分区共置，剔除本地对角线。按每行总字节量分配源端注入概率，按该行字节权重抽目的地，每个源按伯努利过程生成单 flit 包。每张矩阵分别采用平均注入率 0.075 和期望热点流量 0.96 flit/周期（平均率为 0.96 除以 64 倍最大列占比）。后者给全网带来的负载不同，部分条件可能发生网络内部过载。两种时间过程均为假设，原始 Spark 测量没有逐包时间。单机采得的分区交换量只支持应用驱动的网络模拟。

每个种子用另一条随机流打乱背景任务，再交换最忙分区和目标位置所占的分区，同步置换行列。每次交换涉及另一个分区，结果是放置方案整体差异。每个种子对应一次发包计划和一套背景映射，两种变异没有分开。每组三个位置的时间和逻辑源、目的完全相同，每个位置三种拓扑重用同一份发包计划。每个条件五个配对样本，101、202、303、404、505。几何角落和内部仅适用于 Mesh。Mesh/dor、Torus/min_adapt、Fat-Tree/nca，其他参数参照归档。拓扑和路由共同变化，不推断纯拓扑因果效应。

每次计划覆盖 12000 个周期，前 3000 预热。统计计划生成于 [3000,12000) 的包，延迟从计划时刻计到实际接收，纳入源头等待。停止生成后继续运行到收齐。即使出现积压也保留有限批次结果。drain_fraction 记录测量包中在 12000 周期后才收到的比例，较高时应视作有限压力测试。该协议与历史自适应停止的结果不能直接相除。五次均值、样本标准差、近似 Student t 区间半宽在 summary.csv。区间描述不同种子与放置的变化，不是稳态证明。

## 复核与复现

在副本中用 Ubuntu、Python 3、GNU make、g++ 运行 python3 experiment.py，再用安装了 numpy、pandas、matplotlib 的 Python 运行 analyse.py。输入依赖上级目录及原 06_sensitivity_experiments 中的 BookSim2 归档。运行前请保留已完成的副本。experiment.py 在独立 build 目录编译，改动见 trafficmanager.diff。APP_PLAN 覆盖配置文件里的 uniform 占位项，单独运行配置无法重放矩阵。应用日志采用 APP_COUNTS 行，依次为计划、生成、收到、截至停止时收到、测量包数、延迟和、排空阶段收到的测量包数、结束周期。忽略默认 BookSim 汇总。该归档成功时 main 返回 -1，在 Linux 记录为 255，以三组对照、日志完整性和收齐校验为准。

旧热点配置 0.075、种子 101 的延迟、注入率、接收率按三种拓扑核对原表。逐条核验 90 张时间表的摘要和逻辑映射以及 270 份日志。发包计划由 experiment.py 在本地生成到 schedules 目录，仓库仅保存计划校验值。mappings.csv 是位置索引，runs.csv 是原始结果，rankings.csv 是排名核查，paired.png 和 paired.pdf 为配对图。以上均不代表真实部署性能。
"""
P('README.md').write_text(body,encoding='utf8')
with P('SHA256SUMS.txt').open('w') as f:
 for p in sorted([*P('logs').glob('*.txt'),*P('configs').glob('*.conf'),*(p for p in P('.').iterdir() if p.suffix in ['.csv','.md','.py','.png','.pdf','.diff','.json'])]):
  print(sha(p),p.as_posix(),sep='  ',file=f)
