import unittest
from unittest.mock import patch
import travel_v610 as v
class Test610(unittest.TestCase):
 def test_alias(self): self.assertEqual(v.canonical('Brussel'),v.canonical('Bruxelles'))
 def test_country(self):
  rows={'results':[dict(id=1,name='Fontvieille',country='France'),dict(id=2,name='Fontvieille',country='Monaco')]}
  with patch.object(v,'get_json',return_value=rows):
   self.assertIsNone(v.geocode('Fontvieille')); self.assertEqual(v.geocode('Fontvieille','Monaco')['id'],2)
 def test_timeline(self): self.assertIn('Arrêts précédents',v.timeline([('A','10:00','10:01'),('B','11:00','11:01')],1))
