"""Reported advisory events & official-link reachability; not live county status.

The public BeachWatch Advisory Search provides dates, type and location, but
may be incomplete/delayed. Never infer "open", or clear a missing event.
"""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPCookieProcessor, urlopen
from http.cookiejar import CookieJar
import argparse, json, time
from .direct import COUNTIES, ResultParser, UA
from .monitoring import norm, clean, sample_day
from .refresh import publish

URL='https://beachwatch.waterboards.ca.gov/public/advisory.php'
HEAD=['Type','County','Station Name','Description','Beach','Cause','Source','Substance','Start Date','End Date','Indicators']
TYPES={'Posting','Closure','Rain'}

def stamp():return datetime.now(timezone.utc).isoformat()

def parse_html(html):
    p=ResultParser();p.feed(html)
    try:i=p.rows.index(HEAD)
    except ValueError:raise ValueError('Advisory results schema not recognized')
    return [dict(zip(HEAD,r)) for r in p.rows[i+1:] if len(r)==len(HEAD)]

def query(county,year):
    data=urlencode({'County':COUNTIES[county],'stationID':'','type':'','cause':'','source':'','substance':'','created':'90','year':str(year),'sort':'`Start Date`','sortOrder':'DESC','submit':'Search'}).encode()
    for attempt in range(2):
        try:
            o=build_opener(HTTPCookieProcessor(CookieJar()))
            with o.open(Request(URL,headers={'User-Agent':UA}),timeout=25) as r:r.read(1_000_000)
            with o.open(Request(URL,data=data,headers={'User-Agent':UA,'Referer':URL,'Content-Type':'application/x-www-form-urlencoded'}),timeout=35) as r:
                b=r.read(8_000_001)
                if len(b)>8_000_000:raise ValueError('Advisory response exceeds bound')
                return parse_html(b.decode(r.headers.get_content_charset() or 'utf-8',errors='replace'))
        except (OSError,ValueError):
            if attempt:raise
            time.sleep(1)

def normalize(row,area,stations,today):
    if norm(row.get('County'))!=norm(area) or row.get('Type') not in TYPES:return None
    try:
        start=sample_day(row.get('Start Date'))
        end=sample_day(row.get('End Date')) if clean(row.get('End Date')) else None
    except ValueError:return None
    if start>today or end and (end<start or end>today):return None
    name=clean(row.get('Station Name'));beach=clean(row.get('Beach'));typ=row['Type']
    candidates=[s for s in stations if s['county']==area and norm(s['beach_name'])==norm(beach) and norm(name) in (norm(s['name']),norm(s.get('agency_station_code')))] if name and beach else []
    sid=candidates[0]['id'] if len(candidates)==1 else None
    # Exact beach-name match only: no blanket county/nearby inference.
    known_beach=any(s['county']==area and norm(s['beach_name'])==norm(beach) for s in stations) if beach else False
    explicit_countywide=typ=='Rain' and norm(name) in ('all stations','countywide','all beaches') and norm(beach) in ('','all beaches','countywide')
    scope='station' if sid else 'beach-area' if known_beach else 'county' if explicit_countywide else 'unmapped'
    if scope=='unmapped':return None
    return {'county':area,'type':typ,'station_name':name,'station_id':sid,'beach':beach if known_beach else None,'scope':scope,'start_date':start.isoformat(),'end_date':end.isoformat() if end else None}

def event_key(e):return (e['county'],e['type'],norm(e['station_name']),norm(e['beach']),e['start_date'])

def scan(stations,today,previous=None,fetch=query):
    previous=previous or {};areas={};events={event_key(e):e for e in previous.get('events',[]) if not e.get('end_date') or e['end_date']>=(today-timedelta(days=90)).isoformat()}
    years=sorted({today.year,(today-timedelta(days=90)).year})
    for area in COUNTIES:
        try:
            rows=[]
            for year in years:rows.extend(fetch(area,year))
            checked=stamp();counts=Counter()
            # If a report appears with an explicit end, do not overwrite it with
            # a duplicated blank end from a second query.
            new={}
            for row in rows:
                e=normalize(row,area,stations,today)
                if not e:counts['unmapped_or_invalid']+=1;continue
                k=event_key(e);old=new.get(k) or events.get(k)
                if old and old.get('end_date') and not e['end_date']:continue
                new[k]=e
            events.update(new)
            areas[area]={'ok':True,'checked_at':checked,'returned_rows':len(rows),'mapped_rows':len(new),'rejected':dict(counts)}
        except (OSError,ValueError):
            areas[area]={'ok':False,'checked_at':previous.get('areas',{}).get(area,{}).get('checked_at'),'attempted_at':stamp()}
        if fetch is query:time.sleep(.3)
    print('Advisory area checks:',{a:{'ok':v['ok'],'rows':v.get('returned_rows')} for a,v in areas.items()})
    return {'schema_version':1,'source':URL,'attempted_at':stamp(),'areas':areas,'events':sorted(events.values(),key=lambda e:e['start_date'],reverse=True),'note':'State-reported events; source may be incomplete or delayed; a missing report or end date never establishes actual current status.'}

def link_check(item):
    area,(_,url)=item
    try:
        with urlopen(Request(url,headers={'User-Agent':UA}),timeout=12) as r:
            r.read(4096);return area,{'checked_at':stamp(),'url':url,'http_status':r.status,'ok':200<=r.status<300}
    except (OSError,ValueError) as exc:
        return area,{'checked_at':stamp(),'url':url,'http_status':getattr(exc,'code',None),'ok':False}

def main():
    p=argparse.ArgumentParser();p.add_argument('--candidate',default='generated/static-candidate');p.add_argument('--previous',default='preview/dataset/advisory-status.json');a=p.parse_args()
    root=Path(a.candidate);stations=json.loads((root/'stations.json').read_text());prior=Path(a.previous)
    previous=json.loads(prior.read_text()) if prior.exists() else {}
    today=datetime.now(ZoneInfo('America/Los_Angeles')).date()
    data=scan(stations,today,previous)
    links=json.loads(Path('preview/agency-links.json').read_text());assert set(links)==set(COUNTIES)
    prev_links=previous.get('links',{})
    fresh=all((today-date.fromisoformat(v['checked_at'][:10])).days<7 for v in prev_links.values() if v.get('checked_at')) and set(prev_links)==set(links) and all(prev_links[k].get('url')==v[1] for k,v in links.items())
    if fresh:data['links']=prev_links
    else:
        with ThreadPoolExecutor(max_workers=4) as pool:data['links']=dict(pool.map(link_check,links.items()))
    publish(data,root/'advisory-status.json')
    print('Advisory unresolved reports:',sum(not e['end_date'] for e in data['events']),'local link checks OK:',sum(x['ok'] for x in data['links'].values()))
if __name__=='__main__':main()
