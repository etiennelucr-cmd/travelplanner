"""Navitia optional production adapter. No sandbox credentials or sample results."""
from datetime import datetime
from urllib.parse import urlencode, quote
from travel_v63 import fetch
import base64,re

def parse_time(s):
    return datetime.strptime(s,'%Y%m%dT%H%M%S')

def normalize_journeys(data, mode='Tous'):
    out=[]
    for j in data.get('journeys',[]):
        sections=j.get('sections',[]); legs=[s for s in sections if s.get('type')=='public_transport']
        if not legs: continue
        kinds=[s.get('display_informations',{}).get('commercial_mode','Transport') for s in legs]
        if mode=='Train' and not all(re.search(r'train|ter|tgv|rail|intercit|eurostar|ouigo',k,re.I) for k in kinds):continue
        if mode=='Bus' and not all(re.search(r'bus|coach|car$',k,re.I) for k in kinds):continue
        if mode=='Covoiturage':continue
        try:
            a,b=parse_time(j['departure_date_time']),parse_time(j['arrival_date_time'])
            if b<a:continue
            out.append(dict(provider='Navitia',mode=' / '.join(dict.fromkeys(kinds)),departure=a.isoformat(),arrival=b.isoformat(),duration=round(j['duration']/60),price=None,availability='Non vérifiée',changes=j.get('nb_transfers'),origin=sections[0].get('from',{}).get('name',''),destination=sections[-1].get('to',{}).get('name',''),detail=' → '.join(s.get('display_informations',{}).get('label') or k for s,k in zip(legs,kinds)),sections=sections,disruptions=data.get('disruptions',[])))
        except (KeyError,ValueError,TypeError):continue
    return out

def normalize_board(data, arrivals=False):
    field='arrival_date_time' if arrivals else 'departure_date_time'; out=[]
    for r in data.get('arrivals' if arrivals else 'departures',[]):
        t=r.get('stop_date_time',{}); info=r.get('display_informations',{})
        try: actual=parse_time(t[field]); base=parse_time(t['base_'+field]) if t.get('base_'+field) else None
        except (ValueError,KeyError,TypeError):continue
        out.append(dict(time=actual,head=info.get('direction') or info.get('headsign') or 'Direction non renseignée',kind=info.get('commercial_mode') or 'Transport',number='',calls=[],current_index=-1,freshness=t.get('data_freshness',''),delay=round((actual-base).total_seconds()/60) if base and t.get('data_freshness')=='realtime' else None,line=info.get('code','')))
    return sorted(out,key=lambda r:r['time'])

class Navitia:
    def __init__(self,token,coverage):
        if not token or not coverage or coverage.lower()=='sandbox':raise ValueError('Accès Navitia de production non configuré')
        self.root='https://api.navitia.io/v1/coverage/'+quote(coverage,safe='')+'/'
        self.auth={'Authorization':'Basic '+base64.b64encode((token+':').encode()).decode()}
    def get(self,path,**params):return fetch(self.root+path+'?'+urlencode(params,doseq=True),self.auth)
    def places(self,q):return self.get('places',q=q,**{'type[]':'stop_area','count':15}).get('places',[])
    def search(self,o,d,day,hour,mode):
        a,b=self.places(o),self.places(d)
        if not a or not b:raise ValueError('Gare introuvable dans la couverture Navitia')
        return normalize_journeys(self.get('journeys',**{'from':a[0]['id'],'to':b[0]['id'],'datetime':day.strftime('%Y%m%d')+'T'+hour.strftime('%H%M%S')}),mode)
    def board(self,station,day,hour,arrivals=False):
        return normalize_board(self.get('stop_areas/'+quote(station,safe='')+('/arrivals' if arrivals else '/departures'),from_datetime=day.strftime('%Y%m%d')+'T'+hour.strftime('%H%M%S')),arrivals)
    def traffic(self):return self.get('traffic_reports')
    def nearby(self,station):return self.get('stop_areas/'+quote(station,safe='')+'/places_nearby')
    def schedules(self,line):return self.get('lines/'+quote(line,safe='')+'/route_schedules')
