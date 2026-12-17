import unittest
from urllib.error import HTTPError
from travel_v611 import Weather,fmt
class Tests(unittest.TestCase):
 def test_cache(self):
  calls=[]; t=[0]; w=Weather(lambda u:(calls.append(u) or {'daily':{'time':['2026-12-17']}}),lambda:t[0]); p={'latitude':1,'longitude':2}
  self.assertFalse(w.forecast(p)['_stale']); w.forecast(p); self.assertEqual(len(calls),1)
  t[0]=3601; w.forecast(p); self.assertEqual(len(calls),2)
 def test_429(self):
  t=[0]; calls=[]
  def fetch(u):
   calls.append(u)
   if len(calls)>1:raise HTTPError(u,429,'limit',{'Retry-After':'600'},None)
   return {'daily':{'time':['2026-12-17']}}
  w=Weather(fetch,lambda:t[0]); p={'latitude':1,'longitude':2};w.forecast(p);t[0]=3601
  self.assertTrue(w.forecast(p)['_stale']);self.assertTrue(w.forecast(p)['_stale']);self.assertEqual(len(calls),2)
  with self.assertRaises(RuntimeError):w.forecast({'latitude':3,'longitude':4})
  self.assertEqual(len(calls),2)
 def test_missing(self):self.assertEqual(fmt(None,'°'),'—')
 def test_geo(self):
  calls=[];w=Weather(lambda u:(calls.append(u) or {'results':[{'name':'Paris'}]}));self.assertEqual(w.places('Paris'),w.places(' PARIS '));self.assertEqual(len(calls),1)
if __name__=='__main__':unittest.main()
