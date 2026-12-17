"""Connecteurs publics V6.4, sans données commerciales simulées."""
from urllib.parse import urlencode, quote
from datetime import datetime
import base64
from travel_v63 import fetch

ROOTS={'SNCF':'https://api.sncf.com/v1/coverage/sncf/','IDFM':'https://prim.iledefrance-mobilites.fr/marketplace/v2/navitia/'}
def request(source,token,path,params):
    auth={'Authorization':'Basic '+base64.b64encode((token+':').encode()).decode()} if source=='SNCF' else {'apikey':token}
    return fetch(ROOTS[source]+path+'?'+urlencode(params,doseq=True),auth)
def places(source,token,q):
    return [p for p in request(source,token,'places',{'q':q,'type[]':['stop_area','administrative_region'],'count':12}).get('places',[]) if p.get('id')]
def journeys(source,token,a,b,day,hour):
    return request(source,token,'journeys',{'from':a,'to':b,'datetime':day.strftime('%Y%m%d')+'T'+hour.strftime('%H%M%S'),'count':8}).get('journeys',[])
def departures(source,token,station):
    return request(source,token,'stop_areas/'+quote(station,safe='')+'/departures',{'count':15}).get('departures',[])
def traffic(token):
    return request('IDFM',token,'line_reports/line_reports',{'count':30}).get('disruptions',[])
def stamp(s):
    try: return datetime.strptime(s,'%Y%m%dT%H%M%S').strftime('%d/%m %H:%M')
    except (ValueError,TypeError): return str(s or 'Non renseigné')
def tourist(city,country):
    # Wikipedia géolocalisée : vérifier la ville et le pays par sélection explicite côté UI.
    root='https://fr.wikipedia.org/w/api.php?'
    data=fetch(root+urlencode({'action':'query','generator':'search','gsrsearch':city+' '+country,'gsrlimit':5,'prop':'coordinates','format':'json'}))
    return [dict(title=p['title'],lat=p['coordinates'][0]['lat'],lon=p['coordinates'][0]['lon']) for p in data.get('query',{}).get('pages',{}).values() if p.get('coordinates')]
def nearby(lat,lon):
    query='[out:json][timeout:15];nwr(around:8000,'+str(float(lat))+','+str(float(lon))+')["tourism"~"^(attraction|museum|gallery|viewpoint|zoo|aquarium)$"]["name"];out center 80;'
    data=fetch('https://overpass-api.de/api/interpreter?'+urlencode({'data':query}))
    result=[]; seen=set()
    for e in data.get('elements',[]):
        tags=e.get('tags',{}); name=tags.get('name:fr',tags.get('name','')); k=name.casefold()
        if name and k not in seen:
            seen.add(k); result.append(name)
    return result[:8]
