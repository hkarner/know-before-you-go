"""Bounded retrieval of public BeachWatch monitoring-search results.

Uses the public HTML search form observed at /public/result.php (POST, no
credentials), not a private API. Query each official monitoring area for
recent Enterococcus observations only. No claims of current compliance, QA,
or complete coverage; the form does not expose sample-type or QA fields.
"""
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
from html.parser import HTMLParser
from http.cookiejar import CookieJar
import argparse, json, re, time
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPCookieProcessor, Request
from .monitoring import clean, norm, number, coordinates, nearby, sample_day, unit
from .ceden import code_index
from .refresh import publish

URL='https://beachwatch.waterboards.ca.gov/public/result.php'
COUNTIES={'East Bay Parks District':'19','Humboldt':'3','Long Beach City':'4','Los Angeles':'5','Marin':'6','Mendocino':'7','Monterey':'8','Orange':'9','San Diego':'10','San Francisco':'11','San Luis Obispo':'12','San Mateo':'13','Santa Barbara':'14','Santa Cruz':'15','Sonoma':'16','Ventura':'17'}
HEAD=['Station Name','Sample Date','Sample Time','Parameter','Qualifier','Result','Unit','Method','County','Station Description','Latitude','Longitude','Beach Name']
COLUMNS=['sample_date','sample_time','value','qualifier','unit','method','id','station_code']
UA='KBYG public-data research (github.com/hkarner/know-before-you-go)'

class ResultParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.rows=[];self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='tr':self.row=[]
        elif tag in ('td','th') and self.row is not None:self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ('td','th') and self.row is not None and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()));self.cell=None
        elif tag=='tr' and self.row is not None:
            self.rows.append(self.row);self.row=None;self.cell=None

def read_results(html):
    parser=ResultParser();parser.feed(html)
    header=None
    for i,row in enumerate(parser.rows):
        if row==HEAD:header=i;break
    if header is None:
        # Never confuse a server error, login page, or changed schema with no records.
        raise ValueError('Missing exact public results header')
    return [dict(zip(HEAD,row)) for row in parser.rows[header+1:] if len(row)==len(HEAD)]

def parse(row, stations, index, county, today, cutoff):
    if norm(row.get('County'))!=norm(county): return None,'county_conflict'
    if norm(row.get('Parameter'))!='enterococcus': return None,'unexpected_indicator'
    code=clean(row.get('Station Name')); matches=index.get(code.casefold(),set())
    # Exact station name/code, exact county and beach name, valid coords within 1km.
    # If a code is shared, the explicit reported county and beach must identify one.
    matches=[sid for sid in matches if norm(stations[sid].get('county'))==norm(county) and norm(stations[sid].get('beach_name'))==norm(row.get('Beach Name'))]
    if len(matches)!=1: return None,'unmapped_or_ambiguous_station'
    sid=matches[0];st=stations[sid];p=coordinates(row.get('Latitude'),row.get('Longitude'))
    if p is None or not coordinates(st.get('latitude'),st.get('longitude')):return None,'unverified_coordinates'
    if not nearby([st],*p,radius_km=1):return None,'coordinate_conflict'
    try: day=sample_day(row.get('Sample Date'))
    except ValueError:return None,'invalid_date'
    if not cutoff<=day<=today:return None,'outside_recent_window'
    q=clean(row.get('Qualifier'));u=unit(row.get('Unit'));v=number(row.get('Result'));method=clean(row.get('Method'));sample_time=clean(row.get('Sample Time'))
    if q not in ('=','<','>','<=','>=','P'):return None,'unverified_qualifier'
    if not u:return None,'unsupported_unit'
    if v is None or v<0 or not method:return None,'invalid_value_or_method'
    if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d',sample_time): sample_time=''
    rid=sha256(json.dumps([sid,day.isoformat(),sample_time,q,u,v,method],separators=(',',':')).encode()).hexdigest()[:32]
    return {'id':rid,'station_id':sid,'sample_date':day.isoformat(),'sample_time':sample_time,'value':None if q=='P' else v,'qualifier':q,'unit':u,'method':method,'station_code':code},None

def county_query(county,year):
    data=urlencode({'County':COUNTIES[county],'stationID':'','parameter':'3','qualifier':'','method':'','created':'90','year':str(year),'sort':'`SampleDate`','sortOrder':'DESC','submit':'Search'}).encode()
    for attempt in range(2):
        try:
            opener=build_opener(HTTPCookieProcessor(CookieJar()))
            with opener.open(Request(URL,headers={'User-Agent':UA}),timeout=30) as r:r.read(2_000_000)
            with opener.open(Request(URL,data=data,headers={'User-Agent':UA,'Referer':URL,'Content-Type':'application/x-www-form-urlencoded'}),timeout=45) as r:
                body=r.read(12_000_001)
                if len(body)>12_000_000:raise ValueError('Results exceed bounded request size')
                return read_results(body.decode(r.headers.get_content_charset() or 'utf-8',errors='replace'))
        except (OSError,ValueError):
            if attempt==1:raise
            time.sleep(2)

def fetch(stations,today,query=county_query):
    cutoff=today-timedelta(days=90); years=sorted({today.year,cutoff.year})
    idx=code_index(stations);groups=defaultdict(list);seen=set();rejected=Counter();areas=[]
    for county in COUNTIES:
        raw=valid=0;latest=None
        for year in years:
            try:rows=query(county,year)
            except (OSError,ValueError) as exc:
                # Fail closed: never replace a good direct snapshot after a failed area query.
                raise ValueError(f'Public BeachWatch result query failed for {county}, {year}: {type(exc).__name__}') from exc
            raw+=len(rows)
            for row in rows:
                s,why=parse(row,stations,idx,county,today,cutoff)
                if why:rejected[why]+=1;continue
                if s['id'] in seen:rejected['duplicate_measurement']+=1;continue
                seen.add(s['id']);groups[s['station_id']].append(s);valid+=1;latest=max(latest or s['sample_date'],s['sample_date'])
            if query is county_query:time.sleep(.3)
        areas.append({'area':county,'raw_rows':raw,'accepted_rows':valid,'latest':latest})
    n=sum(map(len,groups.values()))
    if not n:raise ValueError('No accepted public BeachWatch results; refuse empty replacement')
    for rows in groups.values():rows.sort(key=lambda r:(r['sample_date'],r['sample_time'],r['id']),reverse=True)
    meta={'url':URL,'retrieved_at':datetime.now(timezone.utc).isoformat(),'window_start':cutoff.isoformat(),'accepted_rows':n,'mapped_stations':len(groups),'latest_mapped_sample_date':max(x['sample_date'] for r in groups.values() for x in r),'areas':areas,'rejections':dict(rejected),'quality_note':'Public BeachWatch search results. Original reported Enterococcus measurements; QA and sample type not included in this form. P is qualitative presence only. Overlap with archive, FIB and CEDEN is possible.'}
    print('Direct BeachWatch validation:',meta)
    return groups,meta

def augment(candidate):
    p=Path(candidate);m=json.loads((p/'manifest.json').read_text());index=json.loads((p/'stations.json').read_text())
    if m['schema_version'] not in (3,4) or len(index)!=m['station_count']:raise ValueError('Expected validated schema 3 or 4 candidate')
    stations={s['id']:s for s in index};today=datetime.now(ZoneInfo('America/Los_Angeles')).date();g,meta=fetch(stations,today)
    if meta['accepted_rows']<100 or meta['mapped_stations']<20:raise ValueError('Unexpectedly small direct result coverage; refuse replacement')
    # Write only to intermediate candidate; not published until all checks succeed.
    for s in index:
        sid=s['id'];rows=g.get(sid,[]);f=p/'stations'/f'{sid}.json';d=json.loads(f.read_text())
        if str(d['id'])!=sid:raise ValueError('Station identity mismatch')
        d['direct_reported_samples']=[[r[k] for k in COLUMNS] for r in rows]
        s['direct_reported_count']=len(rows);s['direct_latest']=max((r['sample_date'] for r in rows),default=None)
        publish(d,f)
    m.update(schema_version=4,as_of=today.isoformat(),built_at=datetime.now(timezone.utc).isoformat(),direct=meta,direct_columns=COLUMNS,direct_reported_count=meta['accepted_rows'])
    publish(index,p/'stations.json');publish(m,p/'manifest.json')
    print('Direct latest targets',[(s['id'],s['beach_name'],s['direct_reported_count'],s['direct_latest']) for s in index if s['id'] in ('743','738','754','755','636','307','571','599')])

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--candidate',default='generated/static-candidate');args=a.parse_args();augment(args.candidate)
