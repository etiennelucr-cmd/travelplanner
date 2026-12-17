"""V6.9 helpers; no database writes."""
from urllib.parse import urlencode
from html import escape
import re
from travel_v62 import key,get_json

def train_number(trip):
    for field in ('trip_short_name','trip_headsign'):
        value=str(trip.get(field) or '').strip()
        if re.fullmatch(r'\d{3,8}',value): return value
    return ''

def timeline(calls,index):
    def row(i,call):
        name,a,d=map(lambda x:escape(str(x)),call)
        return f'<div class="tp69-stop {"current" if i==index else ""}"><span>{a[:5]} / {d[:5]}</span><b>{name}</b></div>'
    return ''.join(row(i,c) for i,c in enumerate(calls))

def street_view(coords):
    return 'https://www.google.com/maps/@?'+urlencode({'api':1,'map_action':'pano','viewpoint':f'{coords[0]},{coords[1]}'})

def geocode(city,country):
    from travel_v65 import location
    try:
        p=location(city,country)
        if p:return p
    except Exception: pass
    rows=get_json('https://nominatim.openstreetmap.org/search?'+urlencode({'city':city,'country':country,'format':'jsonv2','limit':5,'addressdetails':1}))
    for p in rows:
        if key(p.get('address',{}).get('country',''))==key(country):
            return {'latitude':float(p['lat']),'longitude':float(p['lon'])}
    return None

def booking_coordinates(base,geo):
    return {**base,'coordinates':{'latitude':float(geo['latitude']),'longitude':float(geo['longitude']),'radius':5}}
