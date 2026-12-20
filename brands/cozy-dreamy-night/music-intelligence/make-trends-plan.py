"""Generate comparable Google Trends YouTube Search slices for manual export."""
import csv
from pathlib import Path
from urllib.parse import urlencode
here = Path(__file__).parent
keywords = [line.split('|') for line in (here / 'keywords.txt').read_text().splitlines()]
markets = dict(Global='', Estados_Unidos='US', Canadá='CA', Reino_Unido='GB', Alemanha='DE', França='FR', Japão='JP', Brasil='BR')
windows = {'30 dias':'2026-11-11 2026-12-10','90 dias':'2026-09-12 2026-12-10','12 meses':'2025-12-11 2026-12-10','5 anos':'2021-12-11 2026-12-10'}
anchor='sleep music'
pending=[t for _,*terms in keywords for t in terms if t!=anchor]
with (here/'trends-plan.csv').open('w',newline='') as f:
    w=csv.writer(f)
    w.writerow(['market','geo','window','dates','anchor','term_2','term_3','term_4','term_5','link','result'])
    for market,geo in markets.items():
        for window,dates in windows.items():
            for i in range(0,len(pending),4):
                batch=pending[i:i+4]
                links='https://trends.google.com/trends/explore?'+urlencode(dict(date=dates,gprop='youtube',geo=geo,q=','.join([anchor,*batch])))
                w.writerow([market,geo,window,dates,anchor,*batch,*(['']*(4-len(batch))),links,'pending'])
