"""Official historical advisory records only; no implied current status."""
from collections import Counter, defaultdict
from datetime import timedelta
from .monitoring import identifier, clean, sample_day, ADVISORY
from .refresh import BASE,PACKAGE,ADVISORY_RESOURCE,read_csv,open_url

URL=f'{BASE}/dataset/{PACKAGE}/resource/{ADVISORY_RESOURCE}/download/beach-advisories.csv'
FIELDS={'Advisory id','Station_id','BeachName_id','DateofAdvisory','DateOpened','AdvisoryType'}

def collect(rows, stations, today, days=1826):
    station_rows=defaultdict(list); beach_rows=defaultdict(list); counts=Counter(); seen=set()
    valid_beaches={s['beach_id'] for s in stations.values() if s['beach_id']}
    latest=None
    for row in rows:
        counts['raw_rows']+=1
        rid=identifier(row.get('Advisory id')); sid=identifier(row.get('Station_id')); bid=identifier(row.get('BeachName_id'))
        try: day=sample_day(row.get('DateofAdvisory'))
        except ValueError: counts['invalid_date']+=1; continue
        if day>today: counts['future_date']+=1; continue
        latest=max(latest or day,day)
        if day<today-timedelta(days=days): continue
        typ=clean(row.get('AdvisoryType'))
        if not rid or not typ: counts['missing_id_or_type']+=1; continue
        try: opened=sample_day(row.get('DateOpened')) if clean(row.get('DateOpened')) else None
        except ValueError: counts['invalid_opened_date']+=1; opened=None
        if opened and (opened<day or opened>today):
            counts['invalid_opened_date']+=1; opened=None
        if sid in stations:
            if bid and stations[sid]['beach_id'] and bid!=stations[sid]['beach_id']:
                counts['station_beach_conflict']+=1; continue
            scope='station'; key=sid; target=station_rows
        elif not sid and bid in valid_beaches:
            scope='beach'; key=bid; target=beach_rows
        else: counts['unmapped_scope']+=1; continue
        item={'id':rid,'date_reported':day.isoformat(),'date_opened_reported':opened.isoformat() if opened else None,'type':typ,'scope':scope}
        token=(scope,key,rid,day,opened,typ)
        if token in seen: counts['duplicate']+=1; continue
        seen.add(token)
        target[key].append(item); counts['accepted_rows']+=1
    if counts['raw_rows']==0: raise ValueError('Empty advisory export')
    print('Advisory history:',dict(counts),'latest reported:',latest)
    return station_rows,beach_rows,{'resource':ADVISORY_RESOURCE,'url':ADVISORY,'latest_reported_date':latest.isoformat() if latest else None,'counts':dict(counts),'current_status':'not verified'}

def fetch(stations,today):
    with open_url(URL) as r: return collect(read_csv(r,FIELDS),stations,today)
