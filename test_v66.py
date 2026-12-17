import unittest,io,zipfile
from datetime import date,time
from travel_v66 import Feed,uic
class Test(unittest.TestCase):
 def test_feed(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:
   for n,s in {'stops':'stop_id,stop_name\na,Paris Nord\nb,Bruxelles Midi\n','trips':'route_id,service_id,trip_id\nr,s,t\n','routes':'route_id,route_short_name\nr,Test\n','calendar_dates':'service_id,date,exception_type\ns,20261220,1\n','stop_times':'trip_id,stop_id,stop_sequence,arrival_time,departure_time\nt,a,1,25:00:00,25:00:00\nt,b,2,26:00:00,26:00:00\n'}.items(): z.writestr(n+'.txt',s)
  f=Feed(b.getvalue()); rows=f.search('Paris','Bruxelles',date(2026,12,21),time(0)); self.assertEqual(len(rows),1); self.assertEqual(rows[0]['duration'],60); self.assertIsNone(rows[0]['price']); self.assertEqual(len(f.search('Paris','',date(2026,12,21),time(0),'Départs')),1)
 def test_uic(self): self.assertEqual(uic('0087757625'),'87757625')
