"""Assemble public-only static data assets, public RSS feeds and app icons.
Requires a successfully validated compact candidate; no credentials.
"""
from pathlib import Path
from datetime import datetime
from email.utils import format_datetime
from xml.etree import ElementTree as ET
import json, shutil, struct, zlib, math, argparse

def emit_png(path,size):
    # Branded app icon: two simple stylized teal wave strokes on Pacific navy.
    def chunk(tag, data):
        return struct.pack('!I',len(data))+tag+data+struct.pack('!I',zlib.crc32(tag+data)&0xffffffff)
    bg=(16,59,70); teal=(46,196,182); green=(87,204,153)
    rows=[]
    for y in range(size):
        line=bytearray()
        for x in range(size):
            u=x/size; v=y/size; colors=[]
            for dx,dy in ((.25,.25),(.75,.25),(.25,.75),(.75,.75)):
                ux=(x+dx)/size; vy=(y+dy)/size
                first=.43+.075*math.sin((ux-.23)*2*math.pi/.54)
                second=first+.135
                colors.append(teal if .23<=ux<=.77 and abs(vy-first)<.029 else green if .23<=ux<=.77 and abs(vy-second)<.024 else bg)
            line.extend(round(sum(c[k] for c in colors)/4) for k in range(3))
        rows.append(b'\x00'+bytes(line))
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!2I5B',size,size,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(b''.join(rows),9))+chunk(b'IEND',b''))

def element(parent,key,value):
    e=ET.SubElement(parent,key);e.text=str(value);return e

def rss(station,records,manifest,path):
    # Stable GUIDs; no subscriber data, timestamps never pretend to be sample publication time.
    root=ET.Element('rss',{'version':'2.0'})
    ch=ET.SubElement(root,'channel')
    name=station['beach_name'] or station['name']
    element(ch,'title',f'KBYG — {name} ({station["id"]})')
    element(ch,'link',manifest['historical']['source'])
    element(ch,'description','Reported BeachWatch and Safe to Swim observations. Not real-time safety alerts. Check official county advisories.')
    element(ch,'lastBuildDate',format_datetime(datetime.fromisoformat(manifest['built_at'])))
    columns=manifest['historical_columns']; ccols=manifest['ceden_columns']
    hs=[dict(zip(columns,r)) for r in records['historical_samples']]
    ds=[dict(zip(manifest['direct_columns'],r)) for r in records['direct_reported_samples']]
    fs=[dict(zip(manifest['fib_columns'],r)) for r in records['fib_reported_samples']]
    for source,samples,url,qual in [('BeachWatch recent',ds,manifest['direct']['url'],'Publicly reported Enterococcus observation; QA not provided'),('Safe to Swim',fs,manifest['fib']['url'],'Standardized reported observation; source QA limitations'),('BeachWatch',hs,manifest['historical']['source'],'Historical measurement')]:
        for r in sorted(samples,key=lambda x:(x['sample_date'],str(x['id'])),reverse=True)[:10]:
            item=ET.SubElement(ch,'item')
            element(item,'title',f'{source} — {name}: sample dated {r["sample_date"]}')
            element(item,'link',url)
            guid=element(item,'guid',f'kbyg:{station["id"]}:{source}:{r["id"]}');guid.set('isPermaLink','false')
            value='Present (P; not quantified)' if r['qualifier']=='P' else f'{r["qualifier"]} {r["value"]} {r.get("unit","CFU/100 mL")}'
            element(item,'description',f'{qual}; {r.get("indicator","enterococcus")}, {value}, method {r["method"]}. Sample date {r["sample_date"]}. This is not a current advisory. Official agency information: https://www.waterboards.ca.gov/water_issues/programs/beaches/beach_water_quality/')
    ET.ElementTree(root).write(path,encoding='utf-8',xml_declaration=True)

def main():
    p=argparse.ArgumentParser();p.add_argument('--candidate',default='generated/static-candidate');p.add_argument('--preview',default='preview');args=p.parse_args()
    source=Path(args.candidate);preview=Path(args.preview)
    manifest=json.loads((source/'manifest.json').read_text());stations=json.loads((source/'stations.json').read_text())
    if len(stations)!=manifest['station_count'] or manifest['schema_version']!=4 or len(stations)<500:raise ValueError('Candidate manifest/size mismatch')
    feeds=source/'feeds';feeds.mkdir(exist_ok=False)
    for s in stations:
        sid=s['id']
        if not sid.isdecimal():raise ValueError('station id invalid')
        records=json.loads((source/'stations'/f'{sid}.json').read_text())
        if records['id']!=sid:raise ValueError('station id mismatch')
        # Compact first-party direct-source inputs for list-card summaries.
        s['direct_summary_rows']=[[r[0],r[2],r[3],r[4],r[5]] for r in records['direct_reported_samples']]
        rss(s,records,manifest,feeds/f'{sid}.xml')
    (source/'stations.json').write_text(json.dumps(stations,separators=(',',':'),ensure_ascii=False))
    target=preview/'dataset'
    if target.exists():shutil.rmtree(target)
    shutil.copytree(source,target)
    assets=preview/'assets';assets.mkdir(exist_ok=True)
    shutil.copyfile('assets/hk_creator_mark_blue.png',assets/'creator.png')
    for n in (192,512):emit_png(assets/f'icon-{n}.png',n)
    print('Published candidate',len(stations),'stations; static public feeds',len(list(feeds.glob('*.xml'))))
if __name__=='__main__':main()
