"""Independent public sources, positive-only disk cache, no invented inventory."""
import json, math, time, hashlib, os, tempfile, re
from pathlib import Path
from urllib.parse import urlencode, quote
from travel_v62 import get_json,key
import travel_v610 as geo
import travel_v613 as old
from concurrent.futures import ThreadPoolExecutor

ALIASES={**geo.ALIASES,'plzen':'pilsen','pilsen':'pilsen','koeln':'cologne'}
def canonical(s): return ALIASES.get(key(s),key(s))
def cached(namespace,args,fetch,ttl=86400):
    root=Path(os.environ.get('TRAVEL_CACHE_DIR',str(Path.home()/'.travelplanner-cache')))
    path=root/(hashlib.sha256(json.dumps([namespace,args],sort_keys=True).encode()).hexdigest()+'.json')
    previous=None
    try:
        previous=json.loads(path.read_text());
        if time.time()-previous['time']<ttl:return previous['data']
    except (OSError,ValueError,KeyError):pass
    try:
        data=fetch()
        if not data:raise ValueError('Aucune donnée positive')
    except Exception:
        if previous:return previous['data']
        raise
    try:
        root.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(mode='w',dir=root,delete=False,encoding='utf8') as f:
            json.dump({'time':time.time(),'data':data},f); tmp=f.name
        os.replace(tmp,path)
    except OSError:pass
    return data

def locations(city,country=''):
    def fetch():
        try:
            rows=geo.locations(city,country)
            if rows:return rows
        except Exception:pass
        for name in dict.fromkeys([city,canonical(city)]):
            data=get_json('https://geocoding-api.open-meteo.com/v1/search?'+urlencode(dict(name=name,count=40,language='en',format='json')))
            rows=[p for p in data.get('results',[]) if canonical(p['name'])==canonical(city) and (not country or key(country) in (key(p.get('country','')),key(p.get('country_code',''))))]
            if rows:return rows
        return []
    try:return cached('geo614',[city,country],fetch)
    except Exception:return []

def wikidata(lat,lon,hotel=False):
    classes=['Q27686','Q3917681','Q246042'] if hotel else ['Q570116','Q33506','Q839954','Q23413','Q16970','Q22698','Q174782','Q811979']
    values=' '.join('wd:'+x for x in classes)
    query=f'''SELECT DISTINCT ?item ?itemLabel ?coord ?distance WHERE {{ SERVICE wikibase:around {{ ?item wdt:P625 ?coord . bd:serviceParam wikibase:center "Point({float(lon)} {float(lat)})"^^geo:wktLiteral ; wikibase:radius "8" ; wikibase:distance ?distance . }} VALUES ?class {{ {values} }} ?item wdt:P31 ?class . SERVICE wikibase:label {{ bd:serviceParam wikibase:language "fr,en". }} }} ORDER BY ?distance LIMIT 40'''
    data=get_json('https://query.wikidata.org/sparql?'+urlencode({'query':query,'format':'json'}))
    rows=[]
    for r in data.get('results',{}).get('bindings',[]):
        m=re.fullmatch(r'Point\(([-.\d]+) ([-.\d]+)\)',r['coord']['value']); name=r['itemLabel']['value']
        if not m or re.fullmatch(r'Q\d+',name):continue
        rows.append(dict(name=name,lat=float(m[2]),lon=float(m[1]),distance=float(r['distance']['value']),kind='Hébergement' if hotel else 'Patrimoine / visite',url=r['item']['value'].replace('http:','https:',1),source='Wikidata'))
    return rows

def nearby(lat,lon,hotel=False):
    def fetch():
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures=[pool.submit(old.nearby,lat,lon,hotel),pool.submit(wikidata,lat,lon,hotel)]
            rows=[];seen=set()
            for f in futures:
                try:
                    for r in f.result():
                        if key(r['name']) in seen:continue
                        seen.add(key(r['name']));rows.append(dict(r,source=r.get('source','OpenStreetMap')))
                except Exception:pass
        return sorted(rows,key=lambda r:r['distance'])[:30 if hotel else 8]
    try:return cached('nearby614',[round(lat,4),round(lon,4),hotel],fetch)
    except Exception:return []

def city_photo(city,lat,lon):
    for lang in ('fr','en'):
        try:
            data=get_json(f'https://{lang}.wikipedia.org/w/api.php?'+urlencode(dict(action='query',generator='geosearch',ggscoord=f'{lat}|{lon}',ggsradius=10000,ggslimit=50,prop='pageimages|coordinates',pithumbsize=1200,format='json')))
            for p in data.get('query',{}).get('pages',{}).values():
                img=p.get('thumbnail',{}); name=p.get('pageimage','')
                if canonical(p.get('title',''))==canonical(city) and img.get('source') and old.valid_photo(name,img.get('width',0),img.get('height',0)):
                    return [img['source'],'https://commons.wikimedia.org/wiki/File:'+quote(name),'Wikimedia Commons (licence sur la fiche)']
        except Exception:pass
    return None

def enrich(city,country,token=''):
    rows=locations(city,country); rows.sort(key=lambda p:p.get('population') or 0,reverse=True)
    if not rows or (len(rows)>1 and (rows[0].get('population') or 0)<=2*(rows[1].get('population') or 0)):return {'photo':None,'places':[]}
    p=rows[0];lat,lon=p['latitude'],p['longitude']
    try: photo=cached('photo614',[city,country],lambda:city_photo(city,lat,lon))
    except Exception:photo=None
    return {'photo':photo,'places':nearby(lat,lon)}

def station_match(feed,q):
    target=canonical(q); names={key(q),target}|{n for n,v in ALIASES.items() if v==target}
    return {i for i,r in feed.stops.items() if any(n and (key(r['stop_name'])==n or key(r['stop_name']).startswith(n+' ')) for n in names)} | feed._original_match(q)

def search(feed,o,d,day,hour):
    if not feed.match(o) or not feed.match(d):raise ValueError('Ville hors couverture du flux SNCF direct')
    return feed.search(o,d,day,hour)
