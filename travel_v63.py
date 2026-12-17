"""Connecteurs autorisés. Aucun résultat de démonstration en production."""
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
import json, base64, math
import travel_v62 as old

def fetch(url, headers=None):
    with urlopen(Request(url,headers={'User-Agent':'TravelPlanner/6.3 personal planner',**(headers or {})}),timeout=12) as r:
        return json.load(r)

def sncf(origin,dest,day,hour,token):
    root='https://api.sncf.com/v1/coverage/sncf/'
    auth={'Authorization':'Basic '+base64.b64encode((token+':').encode()).decode()}
    def station(city):
        data=fetch(root+'places?'+urlencode({'q':city,'type[]':'stop_area','count':10}),auth)
        candidates=[p for p in data.get('places',[]) if p.get('embedded_type')=='stop_area']
        if not candidates: raise ValueError('Gare introuvable')
        return candidates[0]['id']
    a,b=station(origin),station(dest)
    data=fetch(root+'journeys?'+urlencode({'from':a,'to':b,'datetime':day.strftime('%Y%m%d')+'T'+hour.strftime('%H%M%S'),'count':8}),auth)
    out=[]
    for j in data.get('journeys',[]):
        legs=[s for s in j.get('sections',[]) if s.get('type')=='public_transport']
        if not legs: continue
        out.append(dict(provider='SNCF (horaires)',mode='Train',departure=j['departure_date_time'],arrival=j['arrival_date_time'],duration=j['duration']//60,price=None,availability='Non vérifiée',changes=j.get('nb_transfers'),url='https://www.sncf-connect.com/',detail=' → '.join(s.get('display_informations',{}).get('label','Train') for s in legs)))
    return out

def aggregate(jobs):
    rows=[]; status={}
    with ThreadPoolExecutor(max_workers=5) as pool:
        pending={name:pool.submit(fn) for name,fn in jobs.items()}
        for name,f in pending.items():
            try:
                items=f.result(); rows.extend(items); status[name]=f'{len(items)} résultat(s)'
            except Exception as e: status[name]='Source indisponible ('+type(e).__name__+')'
    return rows,status

def partner(endpoint,token,params):
    # Contrat JSON normalisé pour un serveur partenaire contrôlé par l'administrateur.
    if urlsplit(endpoint).scheme!='https': raise ValueError('HTTPS obligatoire')
    data=fetch(endpoint+('&' if '?' in endpoint else '?')+urlencode(params),{'Authorization':'Bearer '+token} if token else {})
    if not isinstance(data.get('offers'),list): raise ValueError('Contrat offers absent')
    return data['offers']

def clean_offers(items,hotel=False):
    out=[]; seen=set()
    for x in items:
        if not isinstance(x,dict): continue
        required=('provider','name','price') if hotel else ('provider','mode','departure','arrival','duration')
        if not all(k in x for k in required): continue
        try:
            y=dict(x); p=y.get('price'); y['price']=None if p is None else float(p)
            if y['price'] is not None and (not math.isfinite(y['price']) or y['price']<0 or y.get('currency')!='EUR'): continue
            if not hotel:
                y['duration']=int(y['duration']);
                if y['duration']<0: continue
            k=tuple(str(y.get(i,'')) for i in required)
            if k in seen: continue
            seen.add(k); out.append(y)
        except (ValueError,TypeError): continue
    return out

MORE=[('bratislava','presbourg'),('ljubljana','laibach'),('zagreb','agram'),('rijeka','fiume'),('dubrovnik','raguse'),('beograd','belgrade'),('skopje','uskub'),('bucarest','bucharest','bucuresti'),('sofia','sofija'),('vilnius','vilna'),('tallinn','reval'),('helsinki','helsingfors'),('turku','abo'),('stockholm','stockholme'),('goteborg','gothenburg'),('oslo','christiania'),('krakow','cracovie','krakow'),('wroclaw','breslau'),('gdansk','dantzig'),('poznan','posen'),('lodz','lodsch'),('brno','brunn'),('plzen','pilsen'),('ceske budejovice','budweis'),('geneve','geneva','genf'),('zurich','zuerich'),('berne','bern'),('lucerne','luzern'),('lausanne','losanna'),('porto','oporto'),('saragosse','zaragoza'),('grenade','granada'),('cordoue','cordoba'),('alicante','alacant'),('gerone','girona','gerona'),('la corogne','a coruna'),('saint sebastien','san sebastian','donostia'),('pampelune','pamplona','iruna'),('perpignan','perpinya'),('nice','nizza'),('marseille','marseilles'),('lyon','lyons'),('strasbourg','strassburg'),('nuremberg','nurnberg','nuernberg'),('dresde','dresden'),('hanovre','hannover','hanover'),('dusseldorf','duesseldorf'),('ratisbonne','regensburg'),('mayence','mainz'),('fribourg en brisgau','freiburg im breisgau'),('la haye','den haag','the hague'),('bois le duc','s hertogenbosch','den bosch'),('maastricht','maestricht'),('la valette','valletta'),('nicosie','nicosia','lefkosia'),('thessalonique','thessaloniki','salonique'),('heraklion','iraklio'),('corfou','corfu','kerkyra'),('istanbul','constantinople'),('izmir','smyrne'),('kiev','kyiv'),('lviv','lvov','lemberg'),('odessa','odesa'),('tbilissi','tbilisi'),('luxembourg','luxemburg','letzebuerg')]
ALIASES={old.key(v):old.key(g[0]) for g in MORE for v in g}
