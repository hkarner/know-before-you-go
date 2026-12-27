from datetime import date
from pathlib import Path
import tempfile, json, unittest
from kbyg.ceden import collect, parse, code_index
from kbyg.advisories import collect as advisories
from kbyg.compact import compact
from kbyg.refresh import build_snapshot,build_directory
from test_monitoring import make_station,raw,TODAY

def directory():
    a=make_station(1,'Test Beach'); a.update(AgencyStationIdentifier='WP000001',BeachName_id='10')
    b=make_station(2,'Other Beach',lat=37,lon=-122); b.update(AgencyStationIdentifier='WP000002',BeachName_id='20')
    return build_directory([a,b])

def ceden(**updates):
    d={'_id':123,'Analyte':'Enterococcus','SampleDate':'2026-12-02','StationCode':'WP000001','StationName':'Test Beach','Unit':'CFU/100ml','MethodName':'Fixture','ResultQualCode':'<','Result':10,'Program':'BeachWatch','SampleTypeCode':'Grab','DataQuality':'Unknown data quality','DataQualityIndicator':'QACode:NR; BatchVerification:NR','Latitude':34.4,'Longitude':-119.8,'Datum':'NR'}
    d.update(updates); return d

def advisory(**updates):
    d={'Advisory id':'5','Station_id':'1','BeachName_id':'10','DateofAdvisory':'2026-03-01','DateOpened':'','AdvisoryType':'Posting','Advisories Contact Person':'DO NOT EXPORT'}
    d.update(updates); return d

class Sources(unittest.TestCase):
    def test_ceden_qa_and_censoring(self):
        stations=directory(); s,why=parse(ceden(),stations,code_index(stations),TODAY)
        self.assertIsNone(why); self.assertEqual(s['qualifier'],'<'); self.assertEqual(s['data_quality'],'Unknown data quality')
        self.assertEqual(s['station_id'],'1')
    def test_ceden_no_guesses(self):
        st=directory(); idx=code_index(st)
        for row,reason in [(ceden(StationCode='WP000003'),'unmapped_station_code'),(ceden(Latitude=37,Longitude=-122),'coordinate_conflict'),(ceden(Latitude=-88,Longitude=-88),'unverified_coordinates'),(ceden(DataQuality='Reject record'),'unreviewed_quality_category'),(ceden(SampleTypeCode='FieldBlank'),'not_grab_sample'),(ceden(ResultQualCode='ND'),'unverified_qualifier')]:
            self.assertEqual(parse(row,st,idx,TODAY)[1],reason)
    def test_ceden_ambiguous(self):
        st=directory(); st['2']['agency_station_code']='WP000001'
        self.assertEqual(parse(ceden(),st,code_index(st),TODAY)[1],'ambiguous_station_code')
    def test_advisory_scope_and_privacy(self):
        st=directory(); a,b,m=advisories([advisory(),advisory(**{'Advisory id':'6','Station_id':''}),advisory(**{'Advisory id':'7','BeachName_id':'20'})],st,TODAY)
        self.assertEqual(a['1'][0]['scope'],'station'); self.assertEqual(b['10'][0]['scope'],'beach')
        self.assertIsNone(a['1'][0]['date_opened_reported']); self.assertEqual(m['current_status'],'not verified')
        self.assertNotIn('DO NOT EXPORT',json.dumps(a)); self.assertEqual(m['counts']['station_beach_conflict'],1)
    def test_compact_preserves_sources_and_rollback(self):
        st=directory(); snap=build_snapshot(st,[raw()],TODAY,'fixture')
        c,cm=collect([ceden()],st,TODAY); a,b,am=advisories([advisory()],st,TODAY)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'candidate'; compact(snap,c,cm,a,b,am,p)
            m=json.loads((p/'manifest.json').read_text()); d=json.loads((p/'stations/1.json').read_text())
            self.assertEqual(m['historical_count'],1); self.assertEqual(m['ceden_reported_count'],1)
            self.assertEqual(len(d['historical_samples']),1); self.assertEqual(len(d['ceden_reported_samples']),1)
            self.assertEqual(d['official_current_status'],'not verified')
            with self.assertRaises(ValueError): compact(snap,c,cm,a,b,am,p)
            self.assertEqual(json.loads((p/'manifest.json').read_text()),m)
    def test_reject_non_result_sample(self):
        row=raw(); row['SampleType']='FieldBlank'; st=directory()
        with self.assertRaises(ValueError): build_snapshot(st,[row],TODAY,'fixture')

class AnnualResourceDiscovery(unittest.TestCase):
    def test_two_recent_published_resources_and_new_year(self):
        from kbyg.ceden import select_annual_resources
        def entry(year, i):
            return {'name':f'{year} CEDEN Water Chemistry Data','format':'CSV','datastore_active':True,'id':f'00000000-0000-0000-0000-{i:012d}'}
        a,b,c=entry(2024,1),entry(2025,2),entry(2026,3)
        p={'success':True,'result':{'resources':[a,b,c,{'name':'All Years','format':'ZIP'}]}}
        self.assertEqual(select_annual_resources(p,date(2026,12,26)),[(2026,c['id']),(2025,b['id'])])
        self.assertEqual(select_annual_resources(p,date(2027,1,1)),[(2026,c['id']),(2025,b['id'])])
        p['result']['resources'].append(entry(2027,4))
        self.assertEqual([x[0] for x in select_annual_resources(p,date(2027,1,1))],[2027,2026])
        self.assertRaises(ValueError,select_annual_resources,p,date(2029,1,1))
        p['result']['resources'].append(entry(2027,5))
        self.assertRaises(ValueError,select_annual_resources,p,date(2027,1,1))
    def test_source_year_not_hardcoded_on_rollover(self):
        st=directory(); d=date(2027,1,2)
        row=ceden(SampleDate='2027-01-01')
        s,why=parse(row,st,code_index(st),d,2027,'fixture-2027')
        self.assertIsNone(why); self.assertEqual(s['source_resource'],'fixture-2027')
        self.assertEqual(parse(row,st,code_index(st),d,2026)[1],'outside_source_year')
