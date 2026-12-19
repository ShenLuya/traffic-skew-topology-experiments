import json, numpy as np, csv,hashlib,shutil
from pathlib import Path
events=max((p for p in Path('runtime/events').glob('local-*') if p.is_file() and not p.name.endswith('.inprogress')),key=lambda p:p.stat().st_mtime)
done={}
with events.open(encoding='utf8') as f:
 for line in f:
  e=json.loads(line)
  if e['Event']!='SparkListenerTaskEnd':continue
  assert e['Task End Reason']['Reason']=='Success'
  t=e['Task Info']
  sw=e['Task Metrics']['Shuffle Write Metrics']
  if sw['Shuffle Records Written']>0:
   done[t['Task ID']]=(t['Index'],sw['Shuffle Records Written'],sw['Shuffle Bytes Written'])
assert len(done)==192
out=[]
for name in ['pickup','dropoff','pair']:
 a,b,c=[np.loadtxt('inputs/'+name+'_'+m+'.csv',dtype=np.int64,delimiter=',') for m in ['records','received','bytes']]
 assert a.shape==c.shape==(64,64) and a.sum()==2964624 and np.array_equal(a,b) and np.all(c>=0) and np.array_equal(a>0,c>0)
 for i in range(64):
  k=int(Path('runtime/maps/'+name+'_'+str(i)).read_text())
  assert done.pop(k)==(i,int(a[i].sum()),int(c[i].sum()))
 D=c.sum(0)
 j=int(D.argmax())
 net=c.copy()
 np.fill_diagonal(net,0)
 idx=net.sum(0).argmax()
 out.append([name,a.sum(),c.sum(),j,D[j],D[j]/c.sum(),net.sum(),idx,net.sum(0)[idx]/net.sum()])
 print(out[-1])
assert not done
with open('spark/summary.csv','w',newline='') as f:
 w=csv.writer(f)
 w.writerow(['group','rows','shuffle_bytes','peak_index_zero_based','peak_bytes','peak_share','offdiag_bytes','offdiag_peak_index','offdiag_peak_share'])
 w.writerows(out)
with open('spark/task_bytes.csv','w',newline='') as f:
 w=csv.writer(f)
 w.writerow(['group','map_partition','task_id','records','shuffle_bytes'])
 for l in events.open(encoding='utf8'):
  e=json.loads(l)
  if e['Event']!='SparkListenerTaskEnd':continue
  t=e['Task Info']
  sw=e['Task Metrics']['Shuffle Write Metrics']
  if sw['Shuffle Records Written']>0:
   i=t['Index']
   label,=[s for s in ('pickup','dropoff','pair') if int(Path('runtime/maps/'+s+'_'+str(i)).read_text())==t['Task ID']]
   w.writerow([label,i,t['Task ID'],sw['Shuffle Records Written'],sw['Shuffle Bytes Written']])
print('PASS 12288 cells, 192 map tasks, 3 byte totals cross-checked')
