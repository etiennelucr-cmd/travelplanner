"""Services V6.2 : liens externes et données touristiques sans tarifs fictifs."""
import json, re, unicodedata
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
from datetime import date

def key(s):
    return ' '.join(re.sub(r'[^a-z0-9]+',' ',''.join(c for c in unicodedata.normalize('NFKD',str(s).lower()) if not unicodedata.combining(c))).split())

GROUPS = [('gand','ghent','gent'),('bruges','brugge'),('ostende','oostende'),('anvers','antwerp','antwerpen'),('malines','mechelen'),('louvain','leuven'),('bruxelles','brussels','brussel'),('lisbonne','lisboa','lisbon'),('seville','sevilla'),('barcelone','barcelona'),('milan','milano'),('florence','firenze'),('rome','roma'),('venise','venezia','venice'),('munich','munchen','muenchen'),('cologne','koln','koeln'),('prague','praha'),('vienne','wien','vienna'),('londres','london'),('copenhague','kobenhavn','copenhagen'),('varsovie','warszawa','warsaw'),('bale','basel'),('francfort','frankfurt'),('aix la chapelle','aachen'),('treves','trier'),('genes','genova','genoa'),('athenes','athens'),('naples','napoli'),('turin','torino'),('liege','luik'),('hambourg','hamburg'),('salzbourg','salzburg')]
ALIASES={key(v):key(g[0]) for g in GROUPS for v in g}
SOURCES={'Globe-Trotting':'https://www.globe-trotting.com/post/ou-et-quand-partir-en-voyage-climat-dans-le-monde','Partir.com':'https://www.partir.com/ou-partir/','QuotaTrip':'https://www.quotatrip.com/inspiration/ou-partir-en-fonction-des-saisons'}
CURATED={'alba iulia':['Citadelle Alba Carolina','Cathédrale Saint-Michel','Cathédrale du Couronnement','Musée national de l’Union','Salle de l’Union','Obélisque de Horea, Cloșca et Crișan'],'konjic':['Vieux pont de Konjic','Bunker de Tito','Musée du patrimoine de Konjic','Lac de Jablanica (alentours)','Lac de Boračko (alentours)'],'soldeu':['Grandvalira','Église Sant Bartomeu','Vallée d’Incles (alentours)','Lac de Juclà (alentours)','Golf de Soldeu'],'gand':['Château des comtes de Flandre','Graslei','Korenlei','Cathédrale Saint-Bavon','Beffroi de Gand','Pont Saint-Michel','Musée des Beaux-Arts','Église Saint-Nicolas']}

def get_json(url,headers=None):
    with urlopen(Request(url,headers={'User-Agent':'TravelPlanner/6.2 personal travel planner',**(headers or {})}),timeout=6) as r: return json.load(r)

def photo(city,country,api_key=''):
    if api_key:
        try:
            data=get_json('https://api.pexels.com/v1/search?'+urlencode({'query':city+' '+country+' city architecture','orientation':'landscape','per_page':5}),{'Authorization':api_key})
            for p in data.get('photos',[]):
                alt=key(p.get('alt',''))
                if key(city) in alt and not re.search(r'flag|coat of arms|logo|collage|map',alt): return p['src']['large'],p['url'],p.get('photographer','Pexels')
        except Exception: pass
    return None

def places(city,country,local):
    k=ALIASES.get(key(city),key(city)); result=list(CURATED.get(k,[])); seen={key(x) for x in result}
    for name,entries in local.items():
        if ALIASES.get(key(name),key(name))!=k: continue
        for e in entries:
            n=e.get('tags',{}).get('name','')
            if n and key(n) not in seen: result.append(n);seen.add(key(n))
    return result[:8]

def transport_links(origin,dest,day,hour,adults):
    # Only documented/general entry pages where prefill cannot be guaranteed.
    return {'SNCF Connect':'https://www.sncf-connect.com/','OUIGO':'https://www.ouigo.com/','Trainline':'https://www.thetrainline.com/fr','FlixBus':'https://global.flixbus.com/','BlaBlaCar':'https://www.blablacar.fr/search?'+urlencode({'fn':origin,'tn':dest,'db':str(day),'seats':adults})}

def booking_link(city,start,end,adults,rooms):
    return 'https://www.booking.com/searchresults.fr.html?'+urlencode({'ss':city,'checkin':str(start),'checkout':str(end),'group_adults':adults,'no_rooms':rooms,'group_children':0})
