"""Water Boards Safe to Swim/FIB standardized daily export (reported observations).

Keep this source separate: it overlaps annual CEDEN and historical BeachWatch.
Only match unique official station codes with consistent reported coordinates.
Publish original Result/qualifier, never substituted values or source GMs.
"""
from collections import Counter, defaultdict
from datetime import timedelta
from hashlib import sha256
import json
from .refresh import BASE, open_url, read_csv
from .monitoring import clean, norm, number, coordinates, nearby, sample_day, indicator, unit
from .ceden import code_index

PACKAGE='6723ab78-4530-4e97-ba5e-6ffd17a4c139'
RESOURCE='15a63495-8d9f-4a49-b43a-3092ef3106b9'
SOURCE='https://publish.data.ca.gov/dataset/surface-water-fecal-indicator-bacteria-results'
CSV=f'{BASE}/dataset/{PACKAGE}/resource/{RESOURCE}/download/safetoswim_geomeans_2020-present.csv'
REQUIRED={'Program','ParentProject','StationCode','StationName','SampleDate','SampleDateTime','Analyte','Unit','Result','ResultQualCode','MethodName','SampleTypeCode','DataSource','DataQuality','DataQualityIndicator','TargetLatitude','TargetLongitude','Datum','ComplianceCode','CollectionReplicate','ResultsReplicate'}

def fib_indicator(value):
    return {'coliform total':'total_coliform','coliform fecal':'fecal_coliform'}.get(norm(value)) or indicator(value)

def parse(row, stations, index, today, cutoff):
    if norm(row.get('Program'))!='beachwatch' or norm(row.get('DataSource')) not in ('beachwatch','ceden'): return None,'not_coastal_beachwatch'
    if norm(row.get('SampleTypeCode'))!='grab': return None,'not_grab_sample'
    quality=clean(row.get('DataQuality'))
    if norm(quality) not in ('unknown data quality','passed qc') or norm(row.get('ComplianceCode')) in ('dnu','do not use','rejected'): return None,'unreviewed_quality_category'
    ind=fib_indicator(row.get('Analyte'))
    if not ind: return None,'unsupported_indicator'
    u=unit(row.get('Unit'))
    # Molecular copies are a different measurement method/unit; don't infer CFU or MPN.
    if not u: return None,'unsupported_unit'
    q=clean(row.get('ResultQualCode'))
    # P means Present in the official CEDEN result-qualifier vocabulary. It
    # may be shown qualitatively only, never as numeric concentration.
    if q not in ('=','<','>','<=','>=','P'): return None,'unverified_qualifier'
    value=number(row.get('Result')); method=clean(row.get('MethodName'))
    if value is None or value<0 or not method: return None,'invalid_result_or_method'
    try: day=sample_day(row.get('SampleDate'))
    except ValueError: return None,'invalid_date'
    if not cutoff<=day<=today: return None,'outside_recent_window'
    code=clean(row.get('StationCode')); matches=index.get(code.casefold(),set())
    if not matches: return None,'unmapped_station_code'
    if len(matches)!=1: return None,'ambiguous_station_code'
    sid=next(iter(matches)); st=stations[sid]
    p=coordinates(row.get('TargetLatitude'),row.get('TargetLongitude'))
    if p is None or not coordinates(st.get('latitude'),st.get('longitude')): return None,'unverified_coordinates'
    if not nearby([st],*p,radius_km=1): return None,'coordinate_conflict'
    project=clean(row.get('ParentProject'))
    # A reported explicit county is a further consistency check, not a join.
    if project.casefold().startswith('beachwatch_') and project.casefold().endswith(' county'):
        county=project[len('beachwatch_'):-len(' county')]
        if norm(county)!=norm(st.get('county')): return None,'county_conflict'
    source=clean(row.get('DataSource'))
    identity=[sid,source,code,day.isoformat(),clean(row.get('SampleDateTime')),ind,u,method,q,value,clean(row.get('CollectionReplicate')),clean(row.get('ResultsReplicate'))]
    rid=sha256(json.dumps(identity,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()[:32]
    return {'id':rid,'station_id':sid,'sample_date':day.isoformat(),'indicator':ind,'unit':u,'value':None if q=='P' else value,'qualifier':q,'method':method,'data_quality':quality,'data_source':source,'station_code':code},None

def collect(rows, stations, today, days=365):
    cutoff=today-timedelta(days=days); index=code_index(stations); groups=defaultdict(list)
    rejected=Counter(); raw_latest=None; total=0; recent=0; seen=set(); counts=Counter()
    for row in rows:
        total+=1
        try: day=sample_day(row.get('SampleDate')); raw_latest=max(day,raw_latest or day)
        except ValueError: rejected['invalid_date']+=1; continue
        if not cutoff<=day<=today: continue
        recent+=1
        s,why=parse(row,stations,index,today,cutoff)
        if why: rejected[why]+=1; continue
        if s['id'] in seen: rejected['duplicate_measurement']+=1; continue
        seen.add(s['id']); groups[s['station_id']].append(s)
        counts[(stations[s['station_id']]['county'],s['data_source'])]+=1
    for records in groups.values(): records.sort(key=lambda x:(x['sample_date'],x['id']))
    n=sum(map(len,groups.values()))
    meta={'url':SOURCE,'resource':RESOURCE,'window_start':cutoff.isoformat(),'raw_rows':total,'recent_rows':recent,'accepted_rows':n,'mapped_stations':len(groups),'latest_raw_sample_date':str(raw_latest) if raw_latest else None,'latest_mapped_sample_date':max((x['sample_date'] for a in groups.values() for x in a),default=None),'rejections':dict(rejected),'coverage_by_area_source':[{'area':k[0],'source':k[1],'records':v} for k,v in sorted(counts.items())],'quality_note':'Safe to Swim standardized source records, separately displayed. Unknown QA requires review. P is qualitative presence only. Original Result, not substituted numbers or geomeans.'}
    print('FIB validation:',meta)
    if not n: raise ValueError('No mapped FIB observations; refusing empty publication')
    return groups,meta

def fetch(stations,today):
    with open_url(CSV) as stream:
        groups,meta=collect(read_csv(stream,REQUIRED),stations,today)
    if meta['raw_rows']<100000 or meta['accepted_rows']<1000: raise ValueError('Unexpectedly small FIB export; refusing publication')
    return groups,meta
