import unittest, tempfile, json
from datetime import date,timedelta
from pathlib import Path
from kbyg.monitoring import *
from kbyg.refresh import build_directory,build_snapshot,publish

TODAY=date(2026,12,26)
def make_station(i,name,city='',county='',lat=34.4,lon=-119.8):
    return {'Station_id':i,'Station_Name':name,'Beach_Name':name,'NearestCityName':city,'CountyName':county,'Station_UpperLat':lat,'Station_UpperLon':lon}
def raw(i=1,sid=1,day=TODAY,value=10,qual='=',u='CFU/100mL',parameter='Enterococcus',method='fixture culture'):
    return {'RESULTS id':i,'Station_id':sid,'SampleDate':day.isoformat(),'Result':value,'Qualifier':qual,'Unit':u,'Parameter':parameter,'AnalysisMethod':method,'SampleType':'Results'}
def sample(**kwargs): return parse_sample(raw(**kwargs),TODAY)[0]
class Tests(unittest.TestCase):
    def test_coordinate_sentinel(self):
        self.assertIsNone(station(make_station(1,'Bad',lat=-88,lon=-88))['latitude'])
        self.assertEqual(station(make_station(1,'Good'))['longitude'],-119.8)
    def test_search_targets(self):
        names=['Goleta Beach','Leadbetter','Refugio','Carpinteria','Santa Cruz Main Beach','Ocean Beach']
        rows=[station(make_station(i+1,n,'San Francisco' if i==5 else '', 'San Francisco' if i==5 else '')) for i,n in enumerate(names)]
        rows.append(station(make_station(7,'Crown Beach','Alameda','Alameda')))
        rows.append(station(make_station(8,'Ocean Beach','San Diego','San Diego')))
        for i,q in enumerate(names[:-1]+['Ocean Beach SF']):
            self.assertEqual(search(rows,q)[0]['station']['id'],str(i+1))
        self.assertEqual(search(rows,'Unknown imaginary beach'),[])
        self.assertEqual(len(search(rows,'Ocean Beach')),2)
    def test_missing_goleta_no_wrong_beach(self):
        self.assertEqual(search([station(make_station(1,'Crown Beach'))],'Goleta Beach'),[])
    def test_city_is_not_beach_match(self):
        rows=[station(make_station(1,'Refugio State Beach','Goleta','Santa Barbara')),station(make_station(2,'Goleta Beach','Goleta','Santa Barbara'))]
        self.assertEqual([r['station']['id'] for r in search(rows,'Goleta Beach')],['2'])
    def test_main_station_shorthand(self):
        rows=[station(make_station(1,"Main","Santa Cruz","Santa Cruz")),station(make_station(2,"All Santa Cruz County Beaches","Santa Cruz","Santa Cruz"))]
        self.assertEqual([r["station"]["id"] for r in search(rows,"Santa Cruz Main Beach")],["1"])
    def test_plural_indicators(self):
        self.assertEqual(indicator('Fecal Coliforms'),'fecal_coliform')
        self.assertEqual(indicator('Total Coliforms'),'total_coliform')
    def test_nearby(self):
        self.assertEqual(len(nearby([station(make_station(1,'Near')),station(make_station(2,'Far',lat=37.7,lon=-122.5))],34.4,-119.8)),1)
    def test_units_qualifiers(self):
        self.assertEqual(parse_sample(raw(u='CFU/mL'),TODAY)[1],'unsupported_unit')
        self.assertEqual(parse_sample(raw(qual='?'),TODAY)[1],'unverified_qualifier')
        self.assertEqual(sample(qual='<')['qualifier'],'<')
        self.assertEqual(sample(u='MPN/100mL')['unit'],'MPN/100 mL')
    def test_csv_date_format(self):
        row=raw(); row["SampleDate"]="12/26/2026 12:30:00 PM"
        self.assertEqual(parse_sample(row,TODAY)[0]["sample_date"],TODAY.isoformat())
    def test_invalid_result_date(self):
        self.assertEqual(parse_sample(raw(value=float('nan')),TODAY)[1],'invalid_result')
        self.assertEqual(parse_sample(raw(day=TODAY+timedelta(days=1)),TODAY)[1],'invalid_identity_or_date')
    def test_independent_geometric_mean(self):
        # [1, 4, 16, 64, 256] product = 16**5; GM=16
        rows=[sample(i=i+1,day=TODAY-timedelta(days=i),value=v) for i,v in enumerate([1,4,16,64,256])]
        self.assertEqual(summarize(rows,TODAY)[0]['geometric_mean'],16)
    def test_sparse_stale_and_censored(self):
        self.assertIsNone(summarize([sample()],TODAY)[0]['geometric_mean'])
        rows=[sample(i=i+1,day=TODAY-timedelta(days=20+i)) for i in range(5)]
        self.assertEqual(summarize(rows,TODAY)[0]['freshness'],'stale')
        self.assertIsNone(summarize(rows,TODAY)[0]['geometric_mean'])
        rows=[sample(i=i+1,day=TODAY-timedelta(days=i),qual='<' if i==0 else '=') for i in range(5)]
        self.assertIsNone(summarize(rows,TODAY)[0]['geometric_mean'])
    def test_distinct_methods_indicators(self):
        rows=[sample(i=1),sample(i=2,u='MPN/100mL'),sample(i=3,parameter='E. coli'),sample(i=4,method='other')]
        self.assertEqual(len(summarize(rows,TODAY)),4)
    def test_date_range(self):
        rows=[sample(i=i+1,day=TODAY-timedelta(days=i)) for i in range(5)]
        self.assertEqual(len(date_range(rows,TODAY-timedelta(days=2),TODAY)),3)
    def test_dedup_and_missing_station(self):
        stations=build_directory([make_station(1,'A'),make_station(2,'B')])
        snap=build_snapshot(stations,[raw(),raw(),raw(i=2,sid=3)],TODAY,'fixture')
        self.assertEqual(snap['sample_count'],1)
        self.assertEqual(snap['rejections'],{'duplicate_result_id':1,'unknown_station':1})
        self.assertEqual(snap['stations']['2']['samples'],[])
        self.assertEqual(snap['stations']['2']['official_advisory']['status'],'not verified')
    def test_conflict_and_failed_refresh(self):
        stations=build_directory([make_station(1,'A')])
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'snapshot.json'; publish({'old':True},p)
            with self.assertRaises(ValueError): build_snapshot(stations,[raw(),raw(value=20)],TODAY,'fixture')
            with self.assertRaises(ValueError): build_snapshot(stations,[],TODAY,'fixture')
            self.assertTrue(json.loads(p.read_text())['old'])
if __name__=='__main__': unittest.main()
