"""Booking Demand API 3.3, explicit city ID and authenticated requests."""
import requests

def booking(path, payload, token, affiliate, sandbox=False):
    if not token or not affiliate: raise ValueError('Accès partenaire non configuré')
    host='demandapi-sandbox.booking.com' if sandbox else 'demandapi.booking.com'
    r=requests.post(f'https://{host}/3.3/{path}',json=payload,headers={'Authorization':'Bearer '+str(token),'X-Affiliate-Id':str(affiliate)},timeout=30)
    if not r.ok: raise ValueError(f'Booking.com : HTTP {r.status_code}')
    return r.json()

def criteria(city,start,end,adults,rooms):
    if end<=start or adults<rooms: raise ValueError('Dates ou occupation invalides')
    return dict(city=int(city),booker={'country':'fr','platform':'desktop'},checkin=str(start),checkout=str(end),guests={'number_of_adults':int(adults),'number_of_rooms':int(rooms)},currency='EUR')

def availability_payload(base,ids):
    if not 1<=len(ids)<=50: raise ValueError('1 à 50 établissements requis')
    return {**{k:v for k,v in base.items() if k not in ('city','coordinates')},'accommodations':ids,'extras':['extra_charges']}
