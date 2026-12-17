"""Public geographic fallback and compact cards; no commercial prices inferred."""
from travel_v62 import get_json,key,photo
from travel_v610 import canonical,locations
from urllib.parse import urlencode,quote
from html import escape
import math,re

def valid_photo(name,width,height):
    return width>=height>0 and not re.search(r'collage|montage|mosaic|montage|panorama.*collage|flag|blason|coat.of.arms|logo|map|wappen|\.svg',name,re.I)

def nearby(lat,lon,hotel=False):
    from travel_v65 import nearby as primary
    try:
        rows=primary(lat,lon,hotel)
        if rows:return rows
    except Exception:pass
    types='hotel|hostel|guest_house|motel|apartment' if hotel else 'attraction|museum|gallery|viewpoint|zoo|aquarium'
    q=f'[out:json][timeout:10];nwr(around:8000,{float(lat)},{float(lon)})["tourism"~"^({types})$"]["name"];out center 100;'
    data=get_json('https://overpass.kumi.systems/api/interpreter?'+urlencode({'data':q}))
    rows=[];seen=set()
    for e in data.get('elements',[]):
        t=e.get('tags',{});c=e.get('center',e);n=t.get('name:fr',t.get('name',''))
        if not n or key(n) in seen or 'lat' not in c or 'lon' not in c:continue
        seen.add(key(n)); distance=111*math.hypot(c['lat']-lat,(c['lon']-lon)*math.cos(math.radians(lat)))
        rows.append(dict(name=n,distance=distance,lat=c['lat'],lon=c['lon'],kind=t.get('tourism'),url='https://www.openstreetmap.org/'+e['type']+'/'+str(e['id'])))
    return sorted(rows,key=lambda x:x['distance'])[:20 if hotel else 8]

def enrich(city,country,token=''):
    result={'photo':photo(city,country,token),'places':[]}
    try: candidates=locations(city,country)
    except Exception:return result
    if not candidates:return result
    # Do not silently select a homonym when population does not distinguish it.
    candidates.sort(key=lambda p:p.get('population') or 0,reverse=True)
    if len(candidates)>1 and (candidates[0].get('population') or 0)<=2*(candidates[1].get('population') or 0):return result
    p=candidates[0];lat,lon=p['latitude'],p['longitude']
    if not result['photo']:
        for lang in ('fr','en'):
            try:
                data=get_json(f'https://{lang}.wikipedia.org/w/api.php?'+urlencode(dict(action='query',generator='geosearch',ggscoord=f'{lat}|{lon}',ggsradius=5000,ggslimit=50,prop='pageimages|coordinates',pithumbsize=1200,format='json')))
                for page in data.get('query',{}).get('pages',{}).values():
                    img=page.get('thumbnail',{});name=page.get('pageimage','')
                    if canonical(page.get('title',''))==canonical(city) and img.get('source') and valid_photo(name,img.get('width',0),img.get('height',0)):
                        result['photo']=(img['source'],'https://commons.wikimedia.org/wiki/File:'+quote(name),'Wikimedia Commons (licence sur la fiche)');break
            except Exception:pass
            if result['photo']:break
    try:result['places']=nearby(lat,lon)
    except Exception:pass
    return result

def transport_card(x):
    from travel_v612 import transport_card as render
    y=dict(x)
    if str(y.get('provider','')).startswith('SNCF Open Data ·'):y['provider']='SNCF Open Data'
    return render(y)
