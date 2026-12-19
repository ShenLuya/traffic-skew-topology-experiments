import subprocess as sp
from pathlib import Path
import concurrent.futures as cf,json,urllib.request as u, tarfile,hashlib,shutil
Path('runtime').mkdir(exist_ok=True)
versions=json.loads(Path('spark/provenance.json').read_text())
def download(url,dest,sha):
 p=Path('runtime')/dest
 if not p.exists() or hashlib.file_digest(p.open('rb'),'sha256').hexdigest()!=sha:
  with u.urlopen(url,timeout=60) as f,p.open('wb') as w:shutil.copyfileobj(f,w)
 assert hashlib.file_digest(p.open('rb'),'sha256').hexdigest()==sha
 print(dest,p.stat().st_size,flush=True)
 return p
def spark():
 v=versions['spark']
 p=download(v['url'],'spark.tar.gz',v['digests']['sha256'])
 d=Path('runtime/jars')
 d.mkdir(exist_ok=True)
 with tarfile.open(p) as t:
  for f in t:
   if '/deps/jars/' in f.name and f.name.endswith('.jar') and f.isfile():
    (d/Path(f.name).name).write_bytes(t.extractfile(f).read())
 print(len(list(d.glob('*.jar'))),'spark jars')
def java():
 import re
 v=versions['java']
 p=download(v['link'],'jdk.tar.gz',v['checksum'])
 Path('runtime/jdk').mkdir(exist_ok=True)
 sp.run(['wsl','-d','Ubuntu','--exec','tar','-xzf',p.as_posix(),'-C','runtime/jdk','--strip-components=1','--no-same-owner'],check=True)
 sp.run(['wsl','-d','Ubuntu','--exec','runtime/jdk/bin/java','-version'],check=True)
with cf.ThreadPoolExecutor(2) as ex:
 jobs=[ex.submit(f) for f in [java,spark]]
 for j in jobs:
  try:j.result()
  except Exception as e:import traceback;traceback.print_exc();raise