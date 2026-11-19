from pathlib import Path
from datetime import date,timedelta
from concurrent.futures import ThreadPoolExecutor
import subprocess,sys
root=Path(sys.argv[1]);root.mkdir(exist_ok=True)
def fetch(day):
 p=root/(str(day)+'.parquet')
 if p.exists():return
 url=f'https://performancedata.mbta.com/lamp/subway-on-time-performance-v1/{day}-subway-on-time-performance-v1.parquet'
 tmp=p.with_suffix('.partial')
 if subprocess.run(['curl','-fsSL','--max-time','45','--retry','2',url,'-o',str(tmp)]).returncode==0:tmp.rename(p)
 else:print('unavailable',day,flush=True)
days=[date(2026,1,1)+timedelta(days=i)for i in range(90)]
with ThreadPoolExecutor(4)as pool:list(pool.map(fetch,days))
