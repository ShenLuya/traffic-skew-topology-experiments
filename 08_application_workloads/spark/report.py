from pathlib import Path
import csv
import hashlib

root = Path(__file__).resolve().parent.parent
with (root / 'spark/summary.csv').open(encoding='utf-8-sig') as stream:
    for row in csv.DictReader(stream):
        print(row['group'], row['shuffle_bytes'], format(float(row['offdiag_peak_share']), '.3%'))

paths = [root / name for name in ('README.md', 'verify.py', '.gitignore', '.gitattributes')]
paths += [p for p in (root / 'spark').iterdir() if p.suffix in {'.py','.md','.csv','.json','.java'}]
paths += [root / 'inputs' / f'{key}_{kind}.csv' for key in ('pickup','dropoff','pair')
          for kind in ('records','received','bytes')]
lines = [hashlib.sha256(p.read_bytes()).hexdigest() + '  ' + p.relative_to(root).as_posix()
         for p in sorted(paths)]
(root / 'SHA256SUMS.txt').write_bytes(('\n'.join(lines) + '\n').encode())
