from datetime import date,timedelta
import json,tempfile,unittest
from pathlib import Path
from kbyg.fib import parse,collect,fib_indicator
from kbyg.ceden import code_index
from kbyg.compact import compact
from kbyg.refresh import build_snapshot
from test_sources import directory
from test_monitoring import raw,TODAY

def record(**changes):
    r={'Program':'BeachWatch','ParentProject':'BeachWatch_Santa Barbara County','StationCode':'WP000001','StationName':'Test Beach','SampleDate':'2026-10-26','SampleDateTime':'2026-10-26T12:00:00','Analyte':'Enterococcus','Unit':'MPN/100 mL','Result':63,'ResultQualCode':'=','MethodName':'Enterolert','SampleTypeCode':'Grab','DataSource':'BeachWatch','DataQuality':'Unknown data quality','DataQualityIndicator':'BatchVerification:NR; QACode:NR','TargetLatitude':34.4,'TargetLongitude':-119.8,'Datum':'NR','ComplianceCode':'NR','CollectionReplicate':1,'ResultsReplicate':1,'ResultSub':999,'GeoMean_30Day':888,'LabSampleID':'DO NOT EXPORT'}
    r.update(changes);return r

class FIB(unittest.TestCase):
    def test_original_value_unit_and_source_preserved(self):
        st=directory();st['1']['county']='Santa Barbara';r,why=parse(record(),st,code_index(st),TODAY,TODAY-timedelta(days=365))
        self.assertIsNone(why);self.assertEqual(r['value'],63);self.assertEqual(r['unit'],'MPN/100 mL');self.assertEqual(r['data_source'],'BeachWatch');self.assertEqual(r['data_quality'],'Unknown data quality')
        self.assertNotIn('DO NOT EXPORT',json.dumps(r));self.assertNotIn('GeoMean_30Day',r);self.assertNotIn('ResultSub',r)
    def test_qualifiers_and_mixed_units(self):
        st=directory();st['1']['county']='Santa Barbara';idx=code_index(st);start=TODAY-timedelta(days=365)
        r,why=parse(record(ResultQualCode='P'),st,idx,TODAY,start);self.assertIsNone(why);self.assertIsNone(r['value']);self.assertEqual(r['qualifier'],'P')
        self.assertEqual(parse(record(ResultQualCode='ND'),st,idx,TODAY,start)[1],'unverified_qualifier')
        self.assertEqual(parse(record(Unit='copies/100 mL'),st,idx,TODAY,start)[1],'unsupported_unit')
        self.assertEqual(fib_indicator('Coliform, Total'),'total_coliform')
        self.assertEqual(parse(record(ComplianceCode='DNU'),st,idx,TODAY,start)[1],'unreviewed_quality_category')
    def test_identity_window_and_county(self):
        st=directory();st['1']['county']='Santa Barbara';idx=code_index(st);start=TODAY-timedelta(days=365)
        for changes,reason in [({'StationCode':'MISSING'},'unmapped_station_code'),({'TargetLatitude':37,'TargetLongitude':-122},'coordinate_conflict'),({'ParentProject':'BeachWatch_San Mateo County'},'county_conflict'),({'SampleDate':'2024-12-01'},'outside_recent_window'),({'SampleDate':'2027-01-01'},'outside_recent_window')]:
            self.assertEqual(parse(record(**changes),st,idx,TODAY,start)[1],reason)
    def test_compact_separate_source_and_duplicate_dedup(self):
        st=directory();st['1']['county']='Santa Barbara'
        f,m=collect([record(),record(),record(DataSource='CEDEN',Unit='CFU/100 mL')],st,TODAY)
        self.assertEqual(m['accepted_rows'],2);self.assertEqual(m['rejections']['duplicate_measurement'],1)
        snap=build_snapshot(st,[raw()],TODAY,'fixture')
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'candidate';compact(snap,{},dict(accepted_rows=0),{},{},{},p,f,m)
            idx=json.loads((p/'stations.json').read_text());d=json.loads((p/'stations/1.json').read_text());manifest=json.loads((p/'manifest.json').read_text())
            self.assertEqual(manifest['schema_version'],3);self.assertEqual(manifest['fib_reported_count'],2);self.assertEqual(idx[0]['fib_latest'],'2026-10-26')
            self.assertEqual(len(d['fib_reported_samples']),2);self.assertEqual(len(d['historical_samples']),1);self.assertEqual(d['official_current_status'],'not verified')
