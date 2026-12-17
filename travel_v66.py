"""Public SNCF feeds. Scheduled services only; no commercial inventory."""
import csv, io, zipfile, re
from datetime import datetime, timedelta
from urllib.request import Request,urlopen
from travel_v62 import key,get_json
ROOT='https://ressources.data.sncf.com/api/explore/v2.1/catalog/datasets/'
GTFS='https://eu.ftp.opendatasoft.com/sncf/plandata/Export_OpenData_SNCF_GTFS_NewTripId.zip'
ALERTS='https://proxy.transport.data.gouv.fr/resource/sncf-gtfs-rt-service-alerts'
UPDATES='https://proxy.transport.data.gouv.fr/resource/sncf-gtfs-rt-trip-updates'
def download(url,limit=150_000_000):
    with urlopen(Request(url,headers={'User-Agent':'TravelPlanner/6.6'}),timeout=60) as r:
        data=r.read(limit+1)
    if len(data)>limit: raise ValueError('Flux trop volumineux')
    return data
def catalogue(dataset):
    rows=get_json(ROOT+dataset+'/exports/json')
    if not isinstance(rows,list) or not rows: raise ValueError('Catalogue vide ou invalide')
    return rows
def uic(s):
    s=str(s or '').strip(); return s[-8:] if s.isdigit() and len(s) in (8,10) else s

def seconds(s):
    h,m,s=map(int,s.split(':')); return h*3600+m*60+s
class Feed:
    def __init__(self,data):
        self.data=data
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.stops={r['stop_id']:r for r in self.rows(z,'stops.txt')}
            self.trips={r['trip_id']:r for r in self.rows(z,'trips.txt')}
            self.routes={r['route_id']:r for r in self.rows(z,'routes.txt')}
            self.calendar=list(self.rows(z,'calendar.txt'))
            self.exceptions=list(self.rows(z,'calendar_dates.txt'))
        if not self.stops or not self.trips or not (self.calendar or self.exceptions): raise ValueError('GTFS incomplet')
    @staticmethod
    def rows(z,name):
        if name not in z.namelist(): return
        with z.open(name) as f:
            yield from csv.DictReader(io.TextIOWrapper(f,encoding='utf-8-sig',newline=''))
    def active(self,day):
        d=day.strftime('%Y%m%d'); weekday=day.strftime('%A').lower()
        active={r['service_id'] for r in self.calendar if r['start_date']<=d<=r['end_date'] and r.get(weekday)=='1'}
        for r in self.exceptions:
            if r['date']==d:
                if r['exception_type']=='1': active.add(r['service_id'])
                else: active.discard(r['service_id'])
        return active
    def match(self,q):
        k=key(q); aliases={'bruxelles':['bruxelles','brussels','brussel'],'londres':['londres','london']}; names=aliases.get(k,[k]);
        return {i for i,r in self.stops.items() if k and (any(key(r['stop_name'])==n or key(r['stop_name']).startswith(n+' ') for n in names) or uic(q) in re.findall(r'\d{8}',i))}
    def search(self,origin,dest,day,hour,board=None):
        a=self.match(origin); b=self.match(dest) if dest else set()
        if not a or (dest and not b): raise ValueError('Gare absente du flux GTFS')
        start=datetime.combine(day,hour); end=datetime.combine(day+timedelta(days=1),datetime.min.time()); out=[]
        for service_day in (day-timedelta(days=1),day):
            active=self.active(service_day); base=datetime.combine(service_day,datetime.min.time()); hits={}
            with zipfile.ZipFile(io.BytesIO(self.data)) as z:
                for r in self.rows(z,'stop_times.txt'):
                    tid=r['trip_id']; trip=self.trips.get(tid); sid=r['stop_id']
                    if not trip or trip['service_id'] not in active or sid not in a|b: continue
                    try:
                        dep=base+timedelta(seconds=seconds(r['departure_time'])); arr=base+timedelta(seconds=seconds(r['arrival_time'])); seq=int(r['stop_sequence'])
                    except (ValueError,KeyError): continue
                    hits.setdefault(tid,[]).append((seq,sid,dep,arr,r))
            for tid,stops in hits.items():
                trip=self.trips[tid]; route=self.routes.get(trip['route_id'],{}); label=route.get('route_short_name') or route.get('route_long_name') or 'Train'; head=trip.get('trip_headsign',''); number=trip.get('trip_short_name','')
                for seq,sid,dep,arr,r in sorted(stops):
                    if sid not in a: continue
                    if board:
                        t=arr if board=='Arrivées' else dep
                        if start<=t<end and r.get('drop_off_type' if board=='Arrivées' else 'pickup_type')!='1': out.append(dict(time=t,station=self.stops[sid]['stop_name'],label=label,head=head,number=number))
                        continue
                    if not start<=dep<end or r.get('pickup_type')=='1': continue
                    for seq2,sid2,dep2,arr2,r2 in sorted(stops):
                        if seq2<=seq or sid2 not in b or arr2<dep or r2.get('drop_off_type')=='1': continue
                        out.append(dict(provider='SNCF Open Data · '+label,mode='Train',departure=dep.strftime('%Y%m%dT%H%M%S'),arrival=arr2.strftime('%Y%m%dT%H%M%S'),duration=int((arr2-dep).total_seconds()//60),price=None,availability='Horaire théorique · places non vérifiées',detail=self.stops[sid]['stop_name']+' → '+self.stops[sid2]['stop_name']+' · '+number+' · Direct',url='https://www.sncf-connect.com/')); break
        return sorted(out,key=lambda r:r.get('time') if board else r['departure'])[:80]
