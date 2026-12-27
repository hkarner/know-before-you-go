"""Read-only current-year CEDEN observations. Never pool with BeachWatch results."""
import json
from collections import Counter, defaultdict
from urllib.parse import urlencode
from .refresh import BASE, open_url
from .monitoring import clean, norm, number, coordinates, nearby, sample_day, unit

RESOURCE='7c2faf29-d5d3-4ad6-a429-442ed337febb'
SOURCE='https://publish.data.ca.gov/dataset/surface-water-chemistry-results'
REQUIRED={'_id','Analyte','SampleDate','StationCode','StationName','Unit','MethodName','ResultQualCode','Result','Program','SampleTypeCode','DataQuality','DataQualityIndicator','Latitude','Longitude','Datum'}

def fetch_rows():
    offset=0; total=None; seen=set()
    while total is None or offset<total:
        params={'resource_id':RESOURCE,'filters':json.dumps({'Analyte':'Enterococcus'}),'limit':1000,'offset':offset,'sort':'_id asc'}
        with open_url(BASE+'/api/3/action/datastore_search?'+urlencode(params)) as response:
            payload=json.load(response)
        if payload.get('success') is not True: raise ValueError('CEDEN request failed')
        data=payload['result']; rows=data['records']
        if total is None: total=data['total']
        if data['total']!=total or not rows: raise ValueError('CEDEN changed during pagination or returned incomplete pages')
        for row in rows:
            if not REQUIRED.issubset(row): raise ValueError('CEDEN schema changed: '+str(REQUIRED-set(row)))
            if row['_id'] in seen: raise ValueError('Duplicate CEDEN row ID')
            seen.add(row['_id']); yield row
        offset+=len(rows)
        if offset>total: raise ValueError('CEDEN page overrun')
    if not total: raise ValueError('CEDEN returned no rows')

def code_index(stations):
    index=defaultdict(set)
    for sid, s in stations.items():
        for key in ('agency_station_code','name'):
            code=clean(s.get(key)).casefold()
            if code: index[code].add(sid)
    return index

def match_station(row, stations, index):
    # Exact code only, never a fuzzy name or nearest-only match. Geographic
    # proximity is a coarse consistency check, not a coordinate transformation.
    code=clean(row.get('StationCode')).casefold()
    matches=index.get(code,set())
    if not matches: return None,'unmapped_station_code'
    if len(matches)!=1: return None,'ambiguous_station_code'
    sid=next(iter(matches)); s=stations[sid]
    p=coordinates(row.get('Latitude'),row.get('Longitude'))
    if p is None or not coordinates(s.get('latitude'),s.get('longitude')): return None,'unverified_coordinates'
    if not nearby([s],*p,radius_km=1): return None,'coordinate_conflict'
    return sid,None

def parse(row, stations, index, today):
    if norm(row.get('Program'))!='beachwatch': return None,'not_beachwatch_program'
    if norm(row.get('SampleTypeCode'))!='grab': return None,'not_grab_sample'
    quality=clean(row.get('DataQuality'))
    if norm(quality) not in ('unknown data quality','passed qc'): return None,'unreviewed_quality_category'
    if norm(row.get('Analyte'))!='enterococcus': return None,'unsupported_indicator'
    u=unit(row.get('Unit'))
    if u!='CFU/100 mL': return None,'unsupported_unit'
    q=clean(row.get('ResultQualCode'))
    if q not in ('=','<','>','<=','>='): return None,'unverified_qualifier'
    v=number(row.get('Result')); method=clean(row.get('MethodName'))
    if v is None or v<0 or not method: return None,'invalid_result_or_method'
    try: day=sample_day(row.get('SampleDate'))
    except ValueError: return None,'invalid_date'
    if day>today or day.year!=2026: return None,'outside_source_year'
    sid,why=match_station(row,stations,index)
    if why: return None,why
    return {'id':str(row['_id']),'station_id':sid,'sample_date':day.isoformat(),'indicator':'enterococcus','unit':u,'value':v,'qualifier':q,'method':method,'sample_type':'Grab','source_resource':RESOURCE,'data_quality':quality,'data_quality_indicator':clean(row.get('DataQualityIndicator')),'station_code':clean(row.get('StationCode')),'datum':clean(row.get('Datum'))},None

def collect(rows, stations, today):
    idx=code_index(stations); groups=defaultdict(list); rejected=Counter(); unmapped=Counter(); total=0; latest_raw=None
    for row in rows:
        total+=1
        try: d=sample_day(row.get('SampleDate')); latest_raw=max(latest_raw or d,d)
        except ValueError: pass
        s,why=parse(row,stations,idx,today)
        if why:
            rejected[why]+=1
            if why in ('unmapped_station_code','ambiguous_station_code','coordinate_conflict','unverified_coordinates'): unmapped[clean(row.get('StationCode'))]+=1
        else: groups[s['station_id']].append(s)
    if not total: raise ValueError('No CEDEN observations received')
    for records in groups.values(): records.sort(key=lambda x:(x['sample_date'],x['id']))
    count=sum(map(len,groups.values()))
    print('CEDEN crosswalk:',{'rows':total,'mapped_rows':count,'mapped_stations':len(groups),'latest_raw':str(latest_raw),'latest_mapped':max((s['sample_date'] for g in groups.values() for s in g),default=None),'rejected':dict(rejected),'top_unmapped_codes':unmapped.most_common(12)})
    # If codes do not align, do not fabricate a crosswalk. The manifest exposes
    # the zero coverage and the source requires a documented crosswalk.
    return groups,{'resource':RESOURCE,'url':SOURCE,'source_year':2026,'raw_rows':total,'accepted_rows':count,'mapped_stations':len(groups),'latest_raw_sample_date':str(latest_raw) if latest_raw else None,'latest_mapped_sample_date':max((s['sample_date'] for g in groups.values() for s in g),default=None),'rejections':dict(rejected),'quality_note':'Reported CEDEN observations; unknown QA means project review needed. Never combine with BeachWatch series or infer safety.'}
