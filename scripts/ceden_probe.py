"""Read-only source discovery: 2026 CEDEN enterococcus records, no publication."""
from collections import Counter
from urllib.parse import urlencode
import json
from kbyg.refresh import open_url, BASE
from kbyg.monitoring import clean, sample_day

RESOURCE='7c2faf29-d5d3-4ad6-a429-442ed337febb'
def main():
    offset=0; total=None; dates=[]; stations=set(); categories=Counter(); seen=set()
    while total is None or offset<total:
        params={'resource_id':RESOURCE,'filters':json.dumps({'Analyte':'Enterococcus'}),'limit':1000,'offset':offset,'sort':'_id asc'}
        with open_url(BASE+'/api/3/action/datastore_search?'+urlencode(params)) as response: payload=json.load(response)
        if payload.get('success') is not True: raise ValueError('CKAN request failed')
        data=payload['result']; rows=data['records']
        if total is None: total=data['total']; print('Filtered source total:',total)
        if data['total']!=total: raise ValueError('Source changed during pagination')
        if not rows:
            if offset<total: raise ValueError('Incomplete result pages')
            break
        required={'_id','Analyte','SampleDate','StationCode','Unit','MethodName','ResultQualCode','Program'}
        if not required.issubset(rows[0]): raise ValueError('Missing fields: '+str(required-set(rows[0])))
        for row in rows:
            if row['_id'] in seen: raise ValueError('Duplicate API row ID')
            seen.add(row['_id'])
            stations.add(clean(row['StationCode']))
            try: dates.append(sample_day(row['SampleDate']))
            except ValueError: pass
            categories[(clean(row['Program']),clean(row['Unit']),clean(row['ResultQualCode']),clean(row.get('SampleTypeCode')),clean(row.get('DataQuality')),clean(row.get('DataQualityIndicator')))]+=1
        offset+=len(rows)
    print('Fetched:',offset,'stations:',len(stations),'latest sample:',max(dates) if dates else None)
    print('Observed categories:',categories.most_common(40))
    if not dates: raise ValueError('No valid dates')
if __name__=='__main__': main()
