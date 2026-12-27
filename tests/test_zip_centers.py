import unittest
from scripts.zip_centers import parse

class ZipCentersTest(unittest.TestCase):
    def test_public_points_only(self):
        data="GEOID|INTPTLAT|INTPTLONG\n90277|33.8|-118.4\n93117|34.4|-119.8\n10001|40.7|-74.0\n99999|33.8|-118.4\n90210|0|0\n"
        self.assertEqual(parse(data),{"90277":[33.8,-118.4],"93117":[34.4,-119.8]})
    def test_tab_delimiter_and_duplicate(self):
        self.assertEqual(parse("GEOID\tINTPTLAT\tINTPTLONG  \n94044\t37.6\t-122.5"),{"94044":[37.6,-122.5]})
        with self.assertRaises(ValueError):
            parse("GEOID|INTPTLAT|INTPTLONG\n90277|33.8|-118.4\n90277|33.8|-118.4")
