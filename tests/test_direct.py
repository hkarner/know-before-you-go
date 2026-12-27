import unittest
from datetime import date
from html import escape
from kbyg.direct import HEAD,read_results,parse,fetch,COUNTIES
from kbyg.ceden import code_index

TODAY=date(2026,12,26)
CUTOFF=date(2026,9,27)
# Independently read from the public BeachWatch Monitoring Data Search on
# 2026-12-26: source-reported representative records (not safety fixtures).
MAVERICKS=['Pillar Point #8','2026-12-21','09:25:00','Enterococcus','=','20','MPN/100ml','Enterolert','San Mateo','local name = Mavericks Parking lot','37.50025','-122.4958231','Pillar Point Harbor']
REDONDO=['DPH 116','2026-12-14','06:35:00','Enterococcus','<','10','MPN/100ml','Enterolert','Los Angeles','Topaz Street','33.83207','-118.39071','Redondo Beach']
STATIONS={'636':{'id':'636','name':'Pillar Point #8','agency_station_code':'Pillar point #8','county':'San Mateo','beach_name':'Pillar Point Harbor','latitude':37.50025,'longitude':-122.4958231},'307':{'id':'307','name':'DPH 116','agency_station_code':'DPH 116','county':'Los Angeles','beach_name':'Redondo Beach','latitude':33.83207,'longitude':-118.39071}}

def html(*rows):
    return '<table><tr><td>Export</td></tr><tr>'+''.join('<th>'+escape(c)+'</th>' for c in HEAD)+'</tr>'+''.join('<tr>'+''.join('<td>'+escape(c)+'</td>' for c in row)+'</tr>' for row in rows)+'</table>'

class Direct(unittest.TestCase):
    def test_source_reference_rows_preserve_actual_dates_and_sign(self):
        rows=read_results(html(MAVERICKS,REDONDO));idx=code_index(STATIONS)
        a,why=parse(rows[0],STATIONS,idx,'San Mateo',TODAY,CUTOFF);self.assertIsNone(why);self.assertEqual((a['station_id'],a['sample_date'],a['value'],a['unit']),('636','2026-12-21',20,'MPN/100 mL'))
        b,why=parse(rows[1],STATIONS,idx,'Los Angeles',TODAY,CUTOFF);self.assertIsNone(why);self.assertEqual((b['station_id'],b['qualifier'],b['value']),('307','<',10))
    def test_header_required_fail_closed(self):
        self.assertRaises(ValueError,read_results,'<html><body>Error</body></html>')
        self.assertEqual(read_results(html()),[])
    def test_identity_conflict_and_qualifier(self):
        row=dict(zip(HEAD,MAVERICKS));idx=code_index(STATIONS)
        for change,why in [({'County':'San Diego'},'county_conflict'),({'Beach Name':'Other beach'},'unmapped_or_ambiguous_station'),({'Latitude':'34'},'coordinate_conflict'),({'Sample Date':'2027-01-01'},'outside_recent_window'),({'Qualifier':'ND'},'unverified_qualifier')]:
            self.assertEqual(parse({**row,**change},STATIONS,idx,'San Mateo',TODAY,CUTOFF)[1],why)
        result,why=parse({**row,'Qualifier':'P'},STATIONS,idx,'San Mateo',TODAY,CUTOFF);self.assertIsNone(why);self.assertIsNone(result['value'])
    def test_county_fetch_deduplicates_and_aborts_on_failed_county(self):
        calls=[]
        def query(county,year):
            calls.append((county,year));return [dict(zip(HEAD,MAVERICKS))]*2 if county=='San Mateo' else []
        g,m=fetch(STATIONS,TODAY,query);self.assertEqual(len(calls),len(COUNTIES));self.assertEqual(m['accepted_rows'],1);self.assertEqual(m['rejections']['duplicate_measurement'],1)
        def failed(county,year):raise OSError('fixture')
        with self.assertRaises(ValueError):fetch(STATIONS,TODAY,failed)
