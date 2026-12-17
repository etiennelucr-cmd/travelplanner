"""Station boards: GTFS termini, precise station matching, no invented live data."""
import re, io, zipfile
from datetime import datetime,timedelta
from travel_v66 import Feed,seconds,uic
from travel_v62 import key
from travel_v69 import train_number

def candidates(rows,q):
    k=key(q)
    return sorted((r for r in rows if not k or k in key(r.get('nom',''))),key=lambda r:(key(r.get('nom',''))!=k, key(r.get('nom',''))))

def station_ids(feed,station):
    codes={uic(x) for x in re.findall(r'\d{8,10}',str(station.get('codes_uic','')))}
    ids={i for i in feed.stops if codes.intersection(re.findall(r'(?<!\d)\d{8}(?!\d)',i))}
    ids.update(i for i,r in feed.stops.items() if r.get('parent_station') in ids)
    return ids or {i for i,r in feed.stops.items() if key(r['stop_name'])==key(station['nom'])}

def board(feed,station,day,hour,mode):
    ids=station_ids(feed,station)
    if not ids: raise ValueError('Gare absente du flux horaire')
    start=datetime.combine(day,hour); end=datetime.combine(day+timedelta(days=1),datetime.min.time())
    active={d:feed.active(d) for d in (day-timedelta(days=1),day)}
    hits=[]; termini={}; seen=set(); calls={}
    with zipfile.ZipFile(io.BytesIO(feed.data)) as z:
        for r in feed.rows(z,'stop_times.txt'):
            tid=r['trip_id']; trip=feed.trips.get(tid)
            if not trip or not any(trip['service_id'] in a for a in active.values()): continue
            try: seq=int(r['stop_sequence'])
            except (ValueError,KeyError): continue
            sid=r['stop_id']; name=feed.stops.get(sid,{}).get('stop_name','')
            calls.setdefault(tid,{})[seq]=(name,r.get('arrival_time',''),r.get('departure_time',''))
            if tid not in termini: termini[tid]=[(seq,name),(seq,name)]
            else:
                if seq<termini[tid][0][0]: termini[tid][0]=(seq,name)
                if seq>termini[tid][1][0]: termini[tid][1]=(seq,name)
            if sid not in ids or r.get('pickup_type' if mode=='Départs' else 'drop_off_type')=='1': continue
            try: sec=seconds(r['departure_time' if mode=='Départs' else 'arrival_time'])
            except (ValueError,KeyError): continue
            for d,a in active.items():
                if trip['service_id'] not in a: continue
                t=datetime.combine(d,datetime.min.time())+timedelta(seconds=sec)
                if start<=t<end: hits.append((tid,d,seq,t,r))
    out=[]
    for tid,d,seq,t,r in hits:
        first,last=termini[tid]; dep=mode=='Départs'
        if (dep and seq==last[0]) or (not dep and seq==first[0]): continue
        identity=(tid,d,seq,t)
        if identity in seen: continue
        seen.add(identity); trip=feed.trips[tid]; route=feed.routes.get(trip['route_id'],{})
        head=last[1] if dep else first[1]
        label=route.get('route_long_name') or route.get('route_short_name') or 'Train'
        kind=next((x for x in ('OUIGO','TGV INOUI','TGV','INTERCITÉS','TER','EUROSTAR') if x in label.upper()),'Train')
        out.append(dict(time=t,head=('Vintimille' if head.upper()=='VENTIMIGLIA' else head.title() if head.isupper() else head) or 'Non renseigné',number=train_number(trip),current_index=sorted(calls[tid]).index(seq),label=route.get('route_long_name') or route.get('route_short_name') or 'Train',line=route.get('route_short_name',''),kind=kind,calls=[v for _,v in sorted(calls[tid].items())]))
    return sorted(out,key=lambda r:r['time'])[:80]
