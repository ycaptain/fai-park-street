"""Post-test sensitivity. Remove non-revenue labels before fitting or replay."""
from tempfile import TemporaryDirectory
import json,gzip,subprocess,shutil,sys
from pathlib import Path
with TemporaryDirectory() as td:
 for p in Path().glob('*.py'):shutil.copy(p,td)
 for s in ('dev','test'):
  with gzip.open(s+'.gz','rt') as src,gzip.open(Path(td,s+'.gz'),'wt') as out:
   for line in src:
    day,events=json.loads(line)
    out.write(json.dumps([day,[v for v in events if 'NONREV' not in v[1].upper()]])+'\n')
 for params in ('routes.py dev','routes.py test','fit.py test'):
  subprocess.run([sys.executable,*params.split()],cwd=td,check=True)
 shutil.copyfile(Path(td,'test-results.json'),'service.json')
