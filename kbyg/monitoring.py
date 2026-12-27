"""Conservative normalization and descriptive summaries; never a safety rating."""
from datetime import date, datetime, timedelta
from math import exp, log, isfinite, radians, sin, cos, asin, sqrt
import re
from difflib import SequenceMatcher

DATASET = 'https://publish.data.ca.gov/dataset/beach-water-quality-postings-and-closures'
ADVISORY = 'https://beachwatch.waterboards.ca.gov/'
STATION_RESOURCE = '98e628ff-d012-4982-ad32-b9f9ad8ab524'
RESULT_RESOURCE = '7bd961cf-abe4-433b-8033-378161237ff3'

def clean(value):
    return str(value).strip() if value is not None else ''

def identifier(value):
    v = clean(value)
    return re.sub(r'\.0+$', '', v) if re.fullmatch(r'\d+(?:\.0+)?', v) else ''

def number(value):
    try:
        n = float(value)
        return n if isfinite(n) else None
    except (TypeError, ValueError):
        return None

def coordinates(lat, lon):
    a, b = number(lat), number(lon)
    return (a,b) if a is not None and b is not None and 32 <= a <= 42 and -125 <= b <= -114 else None

def station(row):
    sid = identifier(row.get('Station_id'))
    name = clean(row.get('Station_Name'))
    if not sid or not name:
        raise ValueError('Missing station ID or station name')
    # A valid upper/lower pair is a station extent, not necessarily a point.
    upper = coordinates(row.get('Station_UpperLat'),row.get('Station_UpperLon'))
    lower = coordinates(row.get('Station_LowerLat'),row.get('Station_LowerLon'))
    point = tuple((a+b)/2 for a,b in zip(upper, lower)) if upper and lower else upper or lower
    return {'id':sid,'name':name,'beach_name':clean(row.get('Beach_Name')),
            'beach_id':identifier(row.get('BeachName_id')),'county':clean(row.get('CountyName') or row.get('Beach_County')),
            'city':clean(row.get('NearestCityName')),'agency':clean(row.get('Agency_Name')),'agency_station_code':clean(row.get('AgencyStationIdentifier')),
            'status':clean(row.get('Status')),'water_body_type':clean(row.get('WaterBodyType')),
            'latitude':point[0] if point else None,'longitude':point[1] if point else None,
            'coordinate_type':'extent midpoint' if upper and lower else 'reported endpoint' if point else 'unavailable',
            'source_resource':STATION_RESOURCE}

def norm(s):
    return ' '.join(re.findall(r'[a-z0-9]+', clean(s).lower()))

def indicator(value):
    s=norm(value)
    return {'enterococcus':'enterococcus','enterococci':'enterococcus','enterococcus bacteria':'enterococcus',
            'e coli':'e_coli','escherichia coli':'e_coli','fecal coliform':'fecal_coliform','fecal coliforms':'fecal_coliform','total coliform':'total_coliform','total coliforms':'total_coliform'}.get(s)

def unit(value):
    s=re.sub(r'\s+', '',clean(value).lower())
    return {'cfu/100ml':'CFU/100 mL','mpn/100ml':'MPN/100 mL','cfu/100milliliters':'CFU/100 mL','mpn/100milliliters':'MPN/100 mL'}.get(s)

def sample_day(value):
    s=clean(value)
    try: return date.fromisoformat(s[:10])
    except ValueError: pass
    for fmt in ('%m/%d/%Y','%m/%d/%Y %H:%M:%S','%m/%d/%Y %I:%M:%S %p','%Y-%m-%d %H:%M:%S'):
        try: return datetime.strptime(s,fmt).date()
        except ValueError: pass
    raise ValueError('Unrecognized sample date format')

def parse_sample(row, today):
    rid=identifier(row.get('RESULTS id')); sid=identifier(row.get('Station_id'))
    ind=indicator(row.get('Parameter')); u=unit(row.get('Unit')); v=number(row.get('Result'))
    method=clean(row.get('AnalysisMethod')); q=clean(row.get('Qualifier'))
    try: day=sample_day(row.get('SampleDate'))
    except ValueError: return None,'invalid_date'
    if not rid or not sid or day>today: return None,'invalid_identity_or_date'
    if not ind: return None,'unsupported_indicator'
    if not u: return None,'unsupported_unit'
    if v is None or v<0: return None,'invalid_result'
    # Only explicit equality and documented inequality symbols are accepted.
    if q not in ('=','<','>','<=','>='): return None,'unverified_qualifier'
    if not method: return None,'missing_method'
    if clean(row.get('SampleType')).casefold()!='results': return None,'unsupported_sample_type'
    return {'id':rid,'station_id':sid,'sample_date':day.isoformat(),'indicator':ind,'unit':u,
            'value':v,'qualifier':q,'method':method,'sample_type':clean(row.get('SampleType')),
            'source_resource':RESULT_RESOURCE},None

def date_range(samples, start, end):
    return [s for s in samples if start.isoformat()<=s['sample_date']<=end.isoformat()]

def summarize(samples, as_of, freshness_days=14):
    """Descriptive only. No regulatory compliance/advisory inference.

    Distinct days, consistent method/unit/indicator and one exact positive result/day.
    Deliberately withhold GM if any censoring, replicate ambiguity or zero is present.
    Five distinct days is a conservative app display rule, not a regulatory claim.
    """
    groups={}
    for s in samples: groups.setdefault((s['indicator'],s['unit'],s['method']),[]).append(s)
    out=[]
    for (ind,u,method), rows in sorted(groups.items()):
        rows=sorted(rows,key=lambda s:(s['sample_date'],s['id']))
        last=date.fromisoformat(rows[-1]['sample_date']); age=(as_of-last).days
        window=date_range(rows,as_of-timedelta(days=41),as_of)
        days={s['sample_date'] for s in window}
        eligible=all(s.get('source_resource')==RESULT_RESOURCE and s.get('sample_type','').casefold()=='results' for s in window) and len(days)>=5 and len(days)==len(window) and all(s['qualifier']=='=' and s['value']>0 for s in window)
        gm=round(exp(sum(log(s['value']) for s in window)/len(window)),3) if eligible and age<=freshness_days else None
        out.append({'indicator':ind,'unit':u,'method':method,'latest_sample_date':last.isoformat(),
                    'sample_age_days':age,'freshness':'stale' if age>freshness_days else 'recent historical',
                    'window_start':(as_of-timedelta(days=41)).isoformat(),'window_end':as_of.isoformat(),
                    'window_count':len(window),'distinct_days':len(days),'geometric_mean':gm,
                    'summary_status':'descriptive' if gm is not None else 'insufficient or non-comparable data',
                    'latest_measurements':[s for s in rows if s['sample_date']==last.isoformat()]})
    return out

def search(stations, query, limit=10):
    q=norm(query).replace('ocean beach sf','ocean beach san francisco'); qt=set(q.split()); generic={'beach','state','park','ca','california','the','main','ocean'}
    if not q: return []
    results=[]
    for s in stations:
        names=[norm(s.get('name')),norm(s.get('beach_name'))]; loc=norm(' '.join([s.get('city',''),s.get('county','')]))
        combined=' '.join(names+[loc]); tokens=set(combined.split()); specific=qt-generic
        name_tokens=set(' '.join(names).split())
        has_beach_word=bool(qt & {'beach','state','park'})
        # City/county context must not turn another named beach into an exact match.
        if q==s['id'] or q in names: score=100
        elif any(q in n for n in names) and specific: score=97
        elif (qt<=tokens or (has_beach_word and qt-{'beach'}<=tokens and bool(name_tokens & {'main','ocean'}))) and (specific or q in names):
            if has_beach_word and not (qt & name_tokens & {'beach','main','ocean'}): continue
            if has_beach_word and specific and not (specific & name_tokens):
                # Allow generic Ocean Beach + city disambiguation only if its exact
                # beach phrase appears in the official names.
                if not (('ocean beach' in q and any('ocean beach' in n for n in names)) or ('main beach' in q and 'main' in name_tokens)): continue
            score=90 if specific & name_tokens or (has_beach_word and name_tokens & {'main','ocean'}) else 75
        elif not has_beach_word and q in loc and specific: score=75
        else:
            if qt & {'main','ocean'} and not (qt & name_tokens & {'main','ocean'}): continue
            candidates=name_tokens-generic
            if not specific or not candidates: continue
            if not all(any(SequenceMatcher(None,t,c).ratio()>=.84 for c in candidates) for t in specific): continue
            score=round(max(SequenceMatcher(None,q,n).ratio() for n in names)*65)
            if score<35: continue
        results.append({'station':s,'score':score,'match_type':'exact' if score==100 else 'tokens' if score>=85 else 'location' if score>=75 else 'suggestion'})
    return sorted(results,key=lambda r:(-r['score'],r['station']['name'],r['station']['id']))[:limit]

def nearby(stations,lat,lon,radius_km=25):
    if not coordinates(lat,lon): return []
    out=[]
    for s in stations:
        p=coordinates(s.get('latitude'),s.get('longitude'))
        if p is None: continue
        a,b,c,d=map(radians,(lat,lon,*p)); h=sin((c-a)/2)**2+cos(a)*cos(c)*sin((d-b)/2)**2
        distance=6371*2*asin(sqrt(min(1,h)))
        if distance<=radius_km: out.append((distance,s))
    return sorted(out,key=lambda x:(x[0],x[1]['id']))
