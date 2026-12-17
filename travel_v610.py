"""V6.10: geographic resolution and offline Trainline response normalization."""
from travel_v62 import key,get_json,ALIASES,photo
from travel_v63 import ALIASES as MORE
from urllib.parse import urlencode,quote
from datetime import datetime
from html import escape
import re,math
ALIASES={**ALIASES,**MORE,'ventimiglia':'vintimille'}
def canonical(s): return ALIASES.get(key(s),key(s))
def locations(city,country=''):
    names=[city]+[n for n,v in ALIASES.items() if v==canonical(city) and n!=key(city)]
    found={}
    for name in names[:4]:
        data=get_json('https://geocoding-api.open-meteo.com/v1/search?'+urlencode(dict(name=name,count=30,language='fr',format='json')))
        for p in data.get('results',[]):
            if canonical(p.get('name',''))==canonical(city) and (not country or key(country) in (key(p.get('country','')),key(p.get('country_code','')))):
                found[p['id']]=p
        if found: break
    return list(found.values())
def geocode(city,country=''):
    rows=locations(city,country)
    return rows[0] if len(rows)==1 else None

def enrich(city,country,token=''):
    from travel_v65 import nearby
    result={'photo':photo(city,country,token),'places':[]}
    try: p=geocode(city,country)
    except Exception: return result
    if not p:return result
    lat,lon=p['latitude'],p['longitude']
    if not result['photo']:
        for lang in ('fr','en'):
            try:
                data=get_json(f'https://{lang}.wikipedia.org/w/api.php?'+urlencode(dict(action='query',generator='geosearch',ggscoord=f'{lat}|{lon}',ggsradius=5000,ggslimit=50,prop='pageimages|coordinates',pithumbsize=1200,format='json')))
                for page in data.get('query',{}).get('pages',{}).values():
                    img=page.get('thumbnail',{}); name=page.get('pageimage','')
                    if canonical(page.get('title',''))!=canonical(city) or not img.get('source') or img.get('width',0)<img.get('height',0) or re.search(r'flag|blason|coat.of.arms|logo|collage|map|wappen|\.svg',name,re.I):continue
                    result['photo']=(img['source'],'https://commons.wikimedia.org/wiki/File:'+quote(name),'Wikimedia Commons (licence sur la fiche)');break
            except Exception: pass
            if result['photo']:break
    try:result['places']=nearby(lat,lon)
    except Exception:pass
    return result

def trainline(payload):
    data=payload['data']; j=data['journeySearch']; out=[]
    for trip in j['journeys'].values():
        legs=[j['legs'][i] for i in trip['legs']]; a,b=legs[0],legs[-1]
        dep=datetime.fromisoformat(trip['departAt']); arr=datetime.fromisoformat(trip['arriveAt'])
        for sid in trip['sections']:
            # Multi-section combinations require a separate pricing algorithm; never display partial prices.
            if len(trip['sections'])!=1:continue
            for aid in j['sections'][sid]['alternatives']:
                alt=j['alternatives'][aid]; p=alt['price']
                if alt.get('isPartial') or p.get('currencyCode')!='EUR':continue
                carrier=' / '.join(dict.fromkeys(data['carriers'][l['carrier']]['name'] for l in legs))
                mode=data['transportModes'][a['transportMode']]['mode']
                out.append(dict(provider=carrier,seller='Trainline',mode={'bus':'Bus','train':'Train'}.get(mode,mode),departure=dep.isoformat(),arrival=arr.isoformat(),duration=int((arr-dep).total_seconds()/60),price=p['amount'],currency='EUR',expires=alt.get('expiresAt',j.get('expiresAt')),origin=data['locations'][a['departureLocation']]['name'],destination=data['locations'][b['arrivalLocation']]['name'],vendor=alt.get('vendorInformation',{}).get('name'),amenities=[e['extraType']['name'] for e in alt.get('selectedExtras',[])],availability='Offre issue de la réponse fournie',detail=' / '.join(data['fareTypes'].get(j['fares'][f].get('fareType'),{}).get('name','') for f in alt['fares']),url='https://www.thetrainline.com/fr'))
    return out

def timeline(calls,index):
    from travel_v69 import timeline as old
    return ('<details><summary>Arrêts précédents</summary>'+old(calls[:index],-1)+'</details>' if index>0 else '')+old(calls[max(0,index):],0 if index>=0 else -1)
