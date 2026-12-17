"""Enrichissement public, sans clé ni offres commerciales fictives."""
from travel_v62 import key, get_json, photo
from urllib.parse import urlencode
import math, re

def location(city,country):
    data=get_json('https://geocoding-api.open-meteo.com/v1/search?'+urlencode({'name':city,'count':30,'language':'fr','format':'json'}))
    matches=[p for p in data.get('results',[]) if key(p.get('country',''))==key(country) and key(p.get('name',''))==key(city)]
    return matches[0] if matches else None

def enrich(city,country,token=''):
    result={'photo':photo(city,country,token),'places':[]}
    try:
        p=location(city,country)
        if not p: return result
        lat,lon=p['latitude'],p['longitude']
        if not result['photo']:
            data=get_json('https://fr.wikipedia.org/w/api.php?'+urlencode({'action':'query','generator':'geosearch','ggscoord':f'{lat}|{lon}','ggsradius':3000,'ggslimit':25,'prop':'pageimages|coordinates','pithumbsize':900,'format':'json'}))
            for page in data.get('query',{}).get('pages',{}).values():
                name=page.get('pageimage',''); img=page.get('thumbnail',{})
                if key(page.get('title',''))!=key(city) or not img.get('source') or img.get('width',0)<img.get('height',0) or re.search(r'flag|blason|coat.of.arms|logo|collage|map|wappen|\.svg',name,re.I): continue
                result['photo']=(img['source'],'https://commons.wikimedia.org/wiki/File:'+__import__('urllib.parse',fromlist=['quote']).quote(name),'Wikimedia Commons (licence sur la fiche)'); break
        result['places']=nearby(lat,lon)
    except Exception: pass
    return result

def nearby(lat,lon,hotel=False):
    types='hotel|hostel|guest_house|motel|apartment' if hotel else 'attraction|museum|gallery|viewpoint|zoo|aquarium'
    q=f'[out:json][timeout:12];nwr(around:8000,{float(lat)},{float(lon)})["tourism"~"^({types})$"]["name"];out center 100;'
    data=get_json('https://overpass-api.de/api/interpreter?'+urlencode({'data':q}))
    rows=[]; seen=set()
    for e in data.get('elements',[]):
        t=e.get('tags',{}); n=t.get('name:fr',t.get('name','')); c=e.get('center',e)
        if not n or key(n) in seen or 'lat' not in c: continue
        seen.add(key(n)); distance=111*math.hypot(c['lat']-lat,(c['lon']-lon)*math.cos(math.radians(lat)))
        rows.append(dict(name=n,distance=distance,lat=c['lat'],lon=c['lon'],kind=t.get('tourism'),url='https://www.openstreetmap.org/'+e['type']+'/'+str(e['id'])))
    return sorted(rows,key=lambda x:x['distance'])[:(20 if hotel else 8)]
