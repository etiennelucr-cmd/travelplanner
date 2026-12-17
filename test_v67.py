import unittest,io,zipfile
from datetime import date,time
from travel_v66 import Feed
from travel_v67 import board,candidates
class TestBoard(unittest.TestCase):
 def test_board(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,'w') as z:
   for n,s in {'stops':'stop_id,stop_name\na,Grasse\nb,Cannes\nc,Nice\n','trips':'route_id,service_id,trip_id,trip_short_name\nr,s,t,123\n','routes':'route_id,route_short_name,route_long_name\nr,C3,TER\n','calendar_dates':'service_id,date,exception_type\ns,20270102,1\n','stop_times':'trip_id,stop_id,stop_sequence,arrival_time,departure_time\nt,a,1,18:00:00,18:00:00\nt,b,2,19:00:00,19:02:00\nt,b,2,19:00:00,19:02:00\nt,c,3,20:00:00,20:00:00\n'}.items(): z.writestr(n+'.txt',s)
  f=Feed(b.getvalue()); st={'nom':'Cannes'}; d=date(2027,1,2)
  dep=board(f,st,d,time(18),'Départs'); arr=board(f,st,d,time(18),'Arrivées'); self.assertEqual(len(dep),1); self.assertEqual(dep[0]['head'],'Nice'); self.assertEqual(arr[0]['head'],'Grasse'); self.assertEqual(dep[0]['label'],'TER'); self.assertEqual(board(f,{'nom':'Nice'},d,time(18),'Départs'),[])
 def test_candidates(self): self.assertEqual(candidates([{'nom':'Fréjus'}],'frejus')[0]['nom'],'Fréjus')
