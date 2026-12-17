import unittest
from unittest.mock import patch
import travel_v64 as v
from datetime import date,time
class Tests(unittest.TestCase):
 @patch('travel_v64.fetch')
 def test_idfm(self,f):
  f.return_value={'journeys':[{'duration':60}]}; self.assertEqual(v.journeys('IDFM','secret','a','b',date(2026,12,17),time(10)),[{'duration':60}]); self.assertEqual(f.call_args.args[1],{'apikey':'secret'})
 @patch('travel_v64.fetch')
 def test_sncf(self,f):
  f.return_value={'places':[{'id':'a'},{}]}; self.assertEqual(v.places('SNCF','abc','Paris'),[{'id':'a'}]); self.assertTrue(f.call_args.args[1]['Authorization'].startswith('Basic '))
 @patch('travel_v64.fetch')
 def test_poi(self,f):
  f.return_value={'elements':[{'tags':{'name':'Museum'}},{'tags':{'name':'Museum'}}]}; self.assertEqual(v.nearby(48,2),['Museum'])
 def test_stamp(self): self.assertEqual(v.stamp('20261217T100000'),'17/12 10:00')
if __name__=='__main__': unittest.main()
