from pathlib import Path
import pyarrow.parquet as pq,numpy as np,hashlib,json
src=Path('sources/yellow_tripdata_2024-01.parquet')
assert hashlib.file_digest(src.open('rb'),'sha256').hexdigest()==json.loads(Path('spark/provenance.json').read_text())['tlc']['sha256']
z=pq.read_table(src,columns=['PULocationID','DOLocationID'])
assert not any(c.null_count for c in z.columns)
a,b=[c.to_numpy().astype('int64') for c in z.columns]
assert min(a.min(),b.min())>=1 and max(a.max(),b.max())<=265
rows=np.arange(len(a))
Path('runtime/input').mkdir(parents=True, exist_ok=True)
Path('inputs').mkdir(exist_ok=True)
for i in range(64):
 np.column_stack([a[i::64],b[i::64]]).astype('>i4').tofile(f'runtime/input/{i}.bin')
for name,key in [('pickup',a),('dropoff',b),('pair',a*1000+b)]:
 m=np.bincount(rows%64*64+key%64,minlength=4096).reshape(64,64)
 print(name,len(a),m.sum(),m.sum(0).argmax(),m.sum(0).max()/m.sum())
 np.savetxt(f'inputs/{name}_records.csv',m,fmt='%d',delimiter=',')
