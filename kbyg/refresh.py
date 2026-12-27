"""Read public BeachWatch CSVs, validate, and atomically publish a local JSON snapshot.

No credentials, email, user data or production deployment. Use --probe for small
read-only API and directory checks. Full refresh streams the official CSV.
"""
import argparse, csv, io, json, os, tempfile, time
from collections import Counter, defaultdict
from datetime import date, datetime, timezone, timedelta
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from .monitoring import *

BASE='https://publish.data.ca.gov'
PACKAGE='b9c8ce91-40ff-4ad3-8164-bc17c46afb44'
STATION_URL=f'{BASE}/dataset/{PACKAGE}/resource/{STATION_RESOURCE}/download/beach-monitoring-stations.csv'
RESULT_URL=f'{BASE}/dataset/{PACKAGE}/resource/{RESULT_RESOURCE}/download/beach-monitoring-results.csv'
ADVISORY_RESOURCE='d5cd6a23-829c-426d-a63e-689a55a3db9c'
STATION_FIELDS={'Station_id','Station_Name','AgencyStationIdentifier','Beach_Name','CountyName','NearestCityName','Station_UpperLat','Station_UpperLon','Station_LowerLat','Station_LowerLon'}
RESULT_FIELDS={'RESULTS id','Station_id','SampleDate','Parameter','Qualifier','Result','Unit','AnalysisMethod','SampleType'}
TARGETS=['Goleta Beach','Leadbetter','Refugio','Carpinteria','Santa Cruz Main Beach','Ocean Beach SF']

def open_url(url):
    for attempt in range(3):
        try: return urlopen(Request(url,headers={'User-Agent':'KBYG public-data research (github.com/hkarner/know-before-you-go)'}),timeout=60)
        except OSError:
            if attempt==2: raise
            time.sleep(2**attempt)

def read_csv(stream, required):
    reader=csv.DictReader(io.TextIOWrapper(stream,encoding='utf-8-sig',newline=''))
    if not required.issubset(reader.fieldnames or []):
        raise ValueError('Source schema changed: missing '+str(sorted(required-set(reader.fieldnames or []))))
    yield from reader

def build_directory(rows):
    stations={}
    for row in rows:
        s=station(row)
        if s['id'] in stations and stations[s['id']]!=s:
            raise ValueError('Conflicting station ID: '+s['id'])
        stations[s['id']]=s
    if not stations: raise ValueError('Empty station directory')
    return stations

def build_snapshot(stations, rows, as_of, retrieved_at, days=1826):
    seen={}; rejected=Counter(); observed=Counter(); parsed=0; total=0; in_range=0; dates=[]; invalid_dates=[]; latest_raw=None
    cutoff=as_of-timedelta(days=days)
    for row in rows:
        total+=1
        try: raw_date=sample_day(row.get('SampleDate'))
        except ValueError:
            rejected['invalid_date']+=1
            if len(invalid_dates)<5: invalid_dates.append(clean(row.get('SampleDate'))[:40])
            continue
        latest_raw=max(latest_raw,raw_date) if latest_raw else raw_date
        if len(dates)<5: dates.append(clean(row.get('SampleDate'))[:40])
        if raw_date<cutoff: continue
        in_range+=1
        observed[(clean(row.get('Parameter')),clean(row.get('Unit')),clean(row.get('Qualifier')),clean(row.get('SampleType')))]+=1
        s,why=parse_sample(row,as_of)
        if why: rejected[why]+=1; continue
        if s['station_id'] not in stations: rejected['unknown_station']+=1; continue
        if s['id'] in seen:
            if s!=seen[s['id']]: raise ValueError('Conflicting result ID: '+s['id'])
            rejected['duplicate_result_id']+=1; continue
        seen[s['id']]=s; parsed+=1
    print('Raw diagnostic:',{'rows_seen':total,'in_range':in_range,'latest_raw':str(latest_raw),'date_examples':dates,'invalid_date_examples':invalid_dates,'rejection_counts':dict(rejected)})
    print('Observed categories:',observed.most_common(30))
    if not parsed: raise ValueError('Zero validated results; refusing publication')
    grouped=defaultdict(list)
    for s in seen.values(): grouped[s['station_id']].append(s)
    data={}
    for sid,st in sorted(stations.items()):
        rows=sorted(grouped[sid],key=lambda s:(s['sample_date'],s['id']))
        data[sid]={'station':st,'summaries':summarize(rows,as_of),'samples':rows,
                   'official_advisory':{'status':'not verified','url':ADVISORY}}
    return {'schema_version':1,'retrieved_at':retrieved_at,'as_of':as_of.isoformat(),
            'history_start':cutoff.isoformat(),'source':DATASET,'license':'Open Data Commons Attribution License',
            'resources':{'stations':STATION_RESOURCE,'results':RESULT_RESOURCE,'advisories':ADVISORY_RESOURCE},
            'station_count':len(stations),'sample_count':parsed,'raw_rows_seen':total,'rejections':dict(rejected),
            'source_categories':[{'parameter':a,'unit':b,'qualifier':c,'sample_type':d,'count':n} for (a,b,c,d),n in observed.most_common(100)],
            'stations':data}

def publish(snapshot,path):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            json.dump(snapshot,f,ensure_ascii=False,allow_nan=False,separators=(',',':')); f.flush(); os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True); raise
    os.replace(tmp,path)

def load_directory():
    with open_url(STATION_URL) as response: return build_directory(read_csv(response,STATION_FIELDS))

def probe():
    stations=load_directory()
    print('Directory records:',len(stations))
    for q in TARGETS:
        print(q,[(r['station']['id'],r['station']['name'],r['station']['beach_name'],r['station']['city'],r['station']['county'],r['match_type']) for r in search(list(stations.values()),q,5)])
    url=BASE+'/api/3/action/datastore_search?'+urlencode({'resource_id':RESULT_RESOURCE,'limit':50})
    with open_url(url) as response: payload=json.load(response)
    if payload.get('success') is not True: raise ValueError('CKAN returned unsuccessful response')
    data=payload['result']; records=data['records']
    if not records or not RESULT_FIELDS.issubset(records[0]): raise ValueError('Missing expected result fields')
    print('Result total',data.get('total'))
    print('Observed categories (sample of 50 rows; no personal fields):',Counter((clean(r.get('Parameter')),clean(r.get('Unit')),clean(r.get('Qualifier')),clean(r.get('SampleType'))) for r in records))
    print('Sample dates:',min(clean(r.get('SampleDate')) for r in records),max(clean(r.get('SampleDate')) for r in records))

def main():
    p=argparse.ArgumentParser(); p.add_argument('--probe',action='store_true'); p.add_argument('--output',default='generated/monitoring.json'); a=p.parse_args()
    if a.probe: probe(); return
    from zoneinfo import ZoneInfo
    as_of=datetime.now(ZoneInfo("America/Los_Angeles")).date(); stations=load_directory()
    # Prevent publication if the source returns a truncated directory.
    if len(stations)<500: raise ValueError('Unexpectedly small statewide station directory')
    with open_url(RESULT_URL) as response:
        snapshot=build_snapshot(stations,read_csv(response,RESULT_FIELDS),as_of,datetime.now(timezone.utc).isoformat())
    snapshot['retrieved_at']=datetime.now(timezone.utc).isoformat()
    if snapshot['raw_rows_seen']<1000000 or snapshot['sample_count']<1000:
        raise ValueError('Unexpectedly small source or accepted dataset; refusing publication')
    publish(snapshot,a.output)
    print('Validated stations:',snapshot['station_count'],'samples:',snapshot['sample_count'],'rejected:',snapshot['rejections'])
    print('Observed categories:',snapshot['source_categories'])
if __name__=='__main__': main()
