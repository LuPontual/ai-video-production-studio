import csv,re,json,statistics
from collections import defaultdict
from pathlib import Path
from datetime import date
from lxml import html
p=Path(__file__).parent
def read(n):return list(csv.DictReader((p/n).open()))
def write(n, rs):
 if not rs:return
 with (p/n).open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
def eligible(r):
 return int(r['duration_seconds'] or 0)>=1200 and bool(r['publication_date']) and int(r['age_days'])>=0
fields=defaultdict(dict)
videos={}
for r in read('discovery-hits.csv'):
 if not eligible(r):continue
 videos.setdefault(r['video_id'],r)
 fields[r['query_category']].setdefault(r['video_id'],r)
raw=(p/'brave.raw')
obsv={r["video_id"]:r for r in read("indexed-views.csv")} if (p/"indexed-views.csv").is_file() else {}
if raw.is_file():
 root=html.fromstring(raw.read_bytes())
 for a in root.xpath('//a[contains(@class,"enrichment-card-item") and contains(@href,"youtube.com/watch")]'):
  meta=a.xpath('.//*[contains(@class,"enrichment-card-metadata")]')
  if not meta or not meta[0].xpath('.//*[local-name()="svg"]'): continue
  label=meta[0].text_content().split()[-1]
  if not re.fullmatch(r'[0-9][\d.,]*[KMB]?',label):continue
  vid=a.get('href').split('v=',1)[1].split('&',1)[0]
  title=a.xpath('.//*[contains(@class,"line-clamp-2")]/text()')[0]
  obsv[vid]=dict(video_id=vid,video_url=a.get('href'),title_indexed=title,views_index_label=label,source='https://search.brave.com/search?q=christmas%20jazz%20fireplace%20ambience%203%20hours',observation_day='2026-12-10')
for vid, r in videos.items():
 r['views_index_label']=obsv.get(vid,{}).get('views_index_label','')
write('benchmarks-videos.csv',list(videos.values()))
write('indexed-views.csv',list(obsv.values()))
channels=defaultdict(list)
for r in videos.values():channels[r['channel']].append(r)
write('benchmarks-channels.csv',[dict(channel_display_name=k,videos_in_sample=len(v),subscribers='',first_indexed_upload=min(x['publication_date'] for x in v),latest_indexed_upload=max(x['publication_date'] for x in v),upload_frequency='',example_url=v[0]['video_url']) for k,v in sorted(channels.items())])
def aggregate(label, items):
 a=list(items)
 return dict(segment=label,videos=len(a),channel_names=len({x['channel'] for x in a}),
   uploaded_30d=sum(int(x['age_days'])<=29 for x in a),uploaded_90d=sum(int(x['age_days'])<=89 for x in a),
   uploaded_12m=sum(x['publication_date']>='2025-12-11' for x in a),uploaded_5y=sum(x['publication_date']>='2021-12-11' for x in a),
   median_minutes=round(statistics.median(int(x['duration_seconds']) for x in a)/60,1) if a else '')
summary=[aggregate('All',videos.values())]+[aggregate(k,v.values()) for k,v in fields.items()]
write('category-summary.csv',summary)
write('market-index-snapshot.csv',[aggregate(c,{r['video_id']:r for r in read('discovery-hits.csv') if r['market_hint']==c and eligible(r)}.values()) for c in ('US','CA','GB','DE','FR','JP','BR')])
print('WARNING: historical exact-date-only summary. Use recency.py with the original collection date for relative observations; see README.md.')
print(json.dumps(summary,ensure_ascii=False))
print('Indexed view labels',len(obsv))
