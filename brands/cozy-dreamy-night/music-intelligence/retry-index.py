import csv,importlib.util,sys,time
from pathlib import Path
spec=importlib.util.spec_from_file_location('collector',Path(__file__).with_name('collect-public-index.py')); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
log=list(csv.DictReader(Path(__file__).with_name('discovery-log.csv').open()))
failed={(r['market_hint'],r['query']) for r in log if r['http']!='200'}
rows=list(csv.DictReader(Path(__file__).with_name('discovery-hits.csv').open()))
trials=[]
for q in mod.queries:
 if q[1:] not in failed:continue
 more,status=mod.read(q)
 rows.extend(more);trials.append(status)
 print(q[1:],status['http'],status['relevant_cards'],flush=True)
 time.sleep(0.7)
if trials:mod.write('retry-log.csv',trials)
mod.write('discovery-hits.csv', rows)
