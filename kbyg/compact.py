"""Build a self-contained, versioned candidate static dataset, offline after refresh."""
import argparse, json, shutil, tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from .refresh import publish, TARGETS
from .monitoring import search
from .ceden import collect_recent
from .advisories import fetch as fetch_advisories
from .fib import fetch as fetch_fib

# Explicit fixed schemas; small date/value arrays with dictionary-coded methods.
SAMPLE_COLUMNS=['sample_date','indicator','unit','value','qualifier','method','id']
CEDEN_COLUMNS=['sample_date','value','qualifier','method','id','data_quality','data_quality_indicator','station_code','datum']
FIB_COLUMNS=['sample_date','indicator','unit','value','qualifier','method','id','data_quality','data_source','station_code']

def stamp(): return datetime.now(timezone.utc).isoformat()

def compact(snapshot, ceden, cmeta, advisory_stations, advisory_beaches, ameta, output, fib=None, fmeta=None):
    output=Path(output)
    if output.exists(): raise ValueError('Choose a new output directory; existing snapshot will not be overwritten')
    output.parent.mkdir(parents=True,exist_ok=True)
    staging=Path(tempfile.mkdtemp(prefix='.candidate-',dir=output.parent))
    try:
        fib=fib or {}; fmeta=fmeta or {'accepted_rows':0}; index=[]; history_count=0; ceden_count=0; fib_count=0
        for sid, v in snapshot['stations'].items():
            if not sid.isdecimal(): raise ValueError('Invalid station ID')
            s=v['station']; hs=v['samples']; cs=ceden.get(sid,[]); fs=fib.get(sid,[])
            adv=advisory_stations.get(sid,[])+advisory_beaches.get(s.get('beach_id'),[])
            adv=sorted(adv,key=lambda a:(a['date_reported'],a['id']),reverse=True)
            history_count+=len(hs); ceden_count+=len(cs); fib_count+=len(fs)
            entry={**s,'history_count':len(hs),'ceden_reported_count':len(cs),
                   'fib_reported_count':len(fs),'fib_latest':max((x['sample_date'] for x in fs),default=None),
                   'history_latest':max((x['sample_date'] for x in hs),default=None),
                   'ceden_latest':max((x['sample_date'] for x in cs),default=None),'advisory_history_count':len(adv)}
            index.append(entry)
            publish({'id':sid,'historical_samples':[[x[k] for k in SAMPLE_COLUMNS] for x in hs],
                     'ceden_reported_samples':[[x[k] for k in CEDEN_COLUMNS] for x in cs],
                     'fib_reported_samples':[[x[k] for k in FIB_COLUMNS] for x in fs],
                     'advisory_history':adv,'official_current_status':'not verified'},staging/'stations'/f'{sid}.json')
        if history_count!=snapshot['sample_count'] or ceden_count!=cmeta['accepted_rows'] or fib_count!=fmeta['accepted_rows']: raise ValueError('Candidate count mismatch')
        publish(index,staging/'stations.json')
        manifest={'schema_version':3,'candidate_only':True,'as_of':snapshot['as_of'],'built_at':stamp(),
                  'station_count':len(index),'historical_count':history_count,'ceden_reported_count':ceden_count,'fib_reported_count':fib_count,
                  'historical':{k:snapshot[k] for k in ('source','license','resources','retrieved_at','history_start','rejections','raw_rows_seen')},
                  'ceden':cmeta,'fib':fmeta,'advisories':ameta,'historical_columns':SAMPLE_COLUMNS,'ceden_columns':CEDEN_COLUMNS,'fib_columns':FIB_COLUMNS,
                  'warning':'Historical reported records are not current conditions. Check official county advisories. CEDEN QA is not independently verified.'}
        publish(manifest,staging/'manifest.json')
        total=sum(p.stat().st_size for p in staging.rglob('*.json'))
        if total>80_000_000: raise ValueError('Candidate size exceeds 80 MB budget')
        staging.rename(output)
        print('Candidate static snapshot:',len(index),'stations;',history_count,'historical rows;',ceden_count,'CEDEN reported rows;',fib_count,'FIB reported rows;',total,'bytes')
        for q in TARGETS:
            print('Coverage',q,[(r['station']['id'],r['station']['name'],r['station']['county'],r['station']['history_count'],r['station']['ceden_reported_count'],r['station']['fib_reported_count'],r['station']['fib_latest'],r['station']['advisory_history_count']) for r in search(index,q,5)])
    finally:
        if staging.exists(): shutil.rmtree(staging)

def main():
    p=argparse.ArgumentParser(); p.add_argument('--input',default='generated/monitoring.json'); p.add_argument('--output',default='generated/static-candidate'); a=p.parse_args()
    with open(a.input) as f: snapshot=json.load(f)
    stations={sid:v['station'] for sid,v in snapshot['stations'].items()}
    today=date.fromisoformat(snapshot['as_of'])
    c,cm=collect_recent(stations,today); cm['retrieved_at']=stamp()
    sa,ba,am=fetch_advisories(stations,today); am['retrieved_at']=stamp()
    f,fm=fetch_fib(stations,today); fm['retrieved_at']=stamp()
    compact(snapshot,c,cm,sa,ba,am,a.output,f,fm)

if __name__=='__main__': main()
