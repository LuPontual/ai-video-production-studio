"""Enrich public benchmark IDs via YouTube Data API; never expose the API key."""
import csv
import json
import os
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from datetime import datetime, timezone

here = Path(__file__).parent
key = os.environ.get('YOUTUBE_API_KEY')
if not key:
    raise SystemExit('YOUTUBE_API_KEY ausente; nenhuma consulta autenticada executada.')
stamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def get(resource, parts, ids):
    url = f'https://www.googleapis.com/youtube/v3/{resource}?' + urlencode(dict(part=parts,id=','.join(ids)))
    try:
        req = Request(url, headers={'X-Goog-Api-Key':key})
        with urlopen(req,timeout=20) as r:
            return json.load(r)['items']
    except HTTPError as exc:
        raise SystemExit(f'YouTube Data API: HTTP {exc.code} em {resource}.') from None
    except URLError:
        raise SystemExit(f'YouTube Data API: falha de conexão em {resource}.') from None

def batches(ids):
    for p in range(0,len(ids),50):
        yield ids[p:p+50]

def snapshot(name, header, rows):
    out=here/f'{name}-{stamp.replace(":","")}.csv'
    with out.open('x',newline='') as f:
        writer=csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)

with (here/'benchmarks-videos.csv').open(newline='') as f:
    ids=list(dict.fromkeys(r['video_id'] for r in csv.DictReader(f)))
videos=[v for ids_batch in batches(ids) for v in get('videos','snippet,contentDetails,statistics',ids_batch)]
channels_ids=sorted({v['snippet']['channelId'] for v in videos})
channels=[c for ids_batch in batches(channels_ids) for c in get('channels','snippet,statistics,contentDetails',ids_batch)]
snapshot('youtube-video', ['snapshot_utc','video_id','channel_id','title','published_at','duration_iso','views','thumbnail_url'],(
    (stamp,v['id'],v['snippet']['channelId'],v['snippet']['title'],v['snippet']['publishedAt'],v['contentDetails'].get('duration',''),
     v.get('statistics',{}).get('viewCount',''),next((v['snippet']['thumbnails'][size]['url'] for size in ('maxres','high','default') if size in v['snippet'].get('thumbnails',{})),''))
    for v in videos))
snapshot('youtube-channel',['snapshot_utc','channel_id','name','published_at','subscribers_rounded','subscribers_hidden','public_video_count','uploads_playlist_id'],(
    (stamp,c['id'],c['snippet']['title'],c['snippet']['publishedAt'],c['statistics'].get('subscriberCount',''),
     c['statistics'].get('hiddenSubscriberCount',''),c['statistics'].get('videoCount',''),c['contentDetails']['relatedPlaylists']['uploads'])
    for c in channels))
print(f'{len(videos)} videos e {len(channels)} canais enriquecidos.')
