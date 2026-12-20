import csv,re,json,sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date,datetime,timezone
from pathlib import Path
from urllib.parse import urlencode,urlsplit,parse_qs
from urllib.request import Request,urlopen
from lxml import html
base=Path(__file__).parent
terms=[l.split('|') for l in (base/'keywords.txt').read_text().splitlines()]
marker=r'\b(jazz|lo.?fi|jazzhop|piano|bossa|samba|blues|music|música|musik|musique|instrumental|lounge|soundscape|ambient|classical)\b|音楽|ジャズ|ピアノ'
local=[('CA','smooth jazz instrumental relaxing'),('GB','late night jazz instrumental'),('DE','entspannende jazz musik zum einschlafen'),('FR','jazz doux pour dormir musique'),('JP','睡眠用 ジャズ ピアノ 作業用BGM'),('BR','bossa nova instrumental relaxante'),('US','christmas jazz fireplace ambience 3 hours')]
queries=[(t[0],'',keyword) for t in terms for keyword in t[1:]]+[('Localizado',c,q) for c,q in local]+[('Sleep piano','','relaxing piano deep sleep music')]
today=datetime.now(timezone.utc).date()
def find(n,cls):
 x=n.xpath(f'.//*[contains(concat(" ",normalize-space(@class)," ")," {cls} ")]')
 return ' '.join(x[0].text_content().split()) if x else ''
def read(query):
 category,market,q=query
 url='https://search.brave.com/videos?'+urlencode(dict(q=q,**({'country':market.lower()} if market else {})))
 try:
  with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=18) as r: data=r.read()
  root=html.fromstring(data)
  hits=[]
  for n in root.xpath('//*[contains(concat(" ",normalize-space(@class)," ")," result-wrapper ")]'):
   links=n.xpath('.//a[contains(@href,"youtube.com/watch")]')
   if not links:continue
   vid=parse_qs(urlsplit(links[0].get('href')).query).get('v',[''])[0]
   title=find(n,'title')
   if not re.fullmatch('[A-Za-z0-9_-]{11}',vid) or not re.search(marker,title,re.I):continue
   channel=find(n,'site-name-content').split('›',1)[-1].strip()
   if channel in ('YouTube',''):continue
   meta=find(n,'metadata'); match=re.search(r'[A-Za-z]+ \d{1,2}, \d{4}',meta)
   try: day=datetime.strptime(match[0],'%B %d, %Y').date() if match else None
   except ValueError: day=None
   views=re.search(r'View[s]?:?\s*([\d.,]+[KMB]?)|([\d.,]+[KMB]?)\s*views',meta,re.I)
   view_label=next((v for v in views.groups() if v), '') if views else ''
   duration=find(n,'duration')
   seconds=sum(int(part)*60**i for i,part in enumerate(reversed(duration.split(':')))) if re.fullmatch(r'\d+(?::\d\d){1,2}',duration) else ''
   hits.append(dict(video_id=vid,title=title,channel=channel,publication_date=day.isoformat() if day else '',age_days=(today-day).days if day else '',
                    duration_seconds=seconds,views_index_label=view_label,subscribers='',query_category=category,market_hint=market,query=q,
                    audiovisual_proxy=find(n,'description'),metadata_raw=meta,source=url,video_url='https://www.youtube.com/watch?v='+vid,
                    thumbnail_url='https://i.ytimg.com/vi/'+vid+'/hqdefault.jpg',collection_date=today.isoformat()))
  return hits,dict(query=q,market_hint=market,source=url,http='200',relevant_cards=len(hits))
 except Exception as e:
  return [],dict(query=q,market_hint=market,source=url,http=str(e),relevant_cards=0)
def write(name,rows):
 if rows:
  with (base/name).open('w',newline='') as f:
   w=csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for row in rows for k in row)));w.writeheader();w.writerows(rows)
if __name__=='__main__':
 with ThreadPoolExecutor(max_workers=5) as ex: results=list(ex.map(read,queries))
 unique={}; channels=defaultdict(list)
 for rows,_ in results:
  for row in rows:unique.setdefault(row['video_id'],row)
 for row in unique.values():channels[row['channel']].append(row)
 write('benchmarks-videos.csv',list(unique.values()))
 write('benchmarks-channels.csv',[dict(channel=k,video_count_in_sample=len(v),subscribers='',first_observed_upload=min((r['publication_date'] for r in v if r['publication_date']),default=''),latest_observed_upload=max((r['publication_date'] for r in v),default=''),frequency='',example_url=v[0]['video_url']) for k,v in sorted(channels.items())])
 write('discovery-log.csv',[log for _,log in results])
 write('discovery-hits.csv',[row for rows,_ in results for row in rows])
 print(len(unique),len(channels),sum(bool(x['views_index_label']) for x in unique.values()),sum(bool(x['publication_date']) for x in unique.values()))
