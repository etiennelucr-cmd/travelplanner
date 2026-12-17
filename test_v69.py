import unittest
from travel_v69 import train_number,timeline,street_view,booking_coordinates
from travel_v68 import availability_payload
class Test69(unittest.TestCase):
 def test_number(self):
  self.assertEqual(train_number({'trip_headsign':'881254'}),'881254'); self.assertEqual(train_number({'trip_headsign':'Nice'}),'')
 def test_timeline(self):
  self.assertIn('current',timeline([('<gare>','12:00','12:01')],0)); self.assertNotIn('<gare>',timeline([('<gare>','','')],0))
 def test_coordinates(self):
  b=booking_coordinates({}, {'latitude':50,'longitude':3}); self.assertNotIn('coordinates',availability_payload(b,[1]))
 def test_street(self): self.assertIn('map_action=pano',street_view([52,13]))
