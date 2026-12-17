from datetime import datetime
from html import escape
from urllib.parse import urlencode
from travel_v611 import Weather

def time_label(value):
    for fmt in ('%Y%m%dT%H%M%S','%Y-%m-%dT%H:%M:%S'):
        try:return datetime.strptime(value,fmt).strftime('%H:%M')
        except (ValueError,TypeError):pass
    try:return datetime.fromisoformat(value).strftime('%H:%M')
    except (ValueError,TypeError):return '—'

def transport_card(x):
    e=lambda v:escape(str(v or ''))
    minutes=x['duration']; price='Tarif non disponible' if x['price'] is None else f"{x['price']:.2f} €"
    return f'''<div class="tp612-trip"><div class="tp612-brand">{e(x['provider'])} · {e(x['mode'])}</div><div class="tp612-route"><div><strong>{time_label(x['departure'])}</strong><small>{e(x.get('origin'))}</small></div><div class="tp612-track"><small>{minutes//60}h{minutes%60:02d}</small><hr></div><div><strong>{time_label(x['arrival'])}</strong><small>{e(x.get('destination'))}</small></div><div class="tp612-price">{price}</div></div><small>{e(x.get('detail'))} · {e(x.get('availability','Non vérifiée'))}</small></div>'''

class Weather612(Weather):
    def forecast(self,place):
        try:return super().forecast(place)
        except Exception:
            lat,lon=round(float(place['latitude']),4),round(float(place['longitude']),4)
            # Independent public MET Norway forecast, shorter horizon, no invented values.
            url='https://api.met.no/weatherapi/locationforecast/2.0/compact?'+urlencode(dict(lat=lat,lon=lon))
            def valid(x):
                if not x.get('properties',{}).get('timeseries'):raise ValueError('Prévisions absentes')
            raw,stamp,stale=self.get('metno',(lat,lon),url,3600,86400,valid)
            return metno_normalize(raw,stamp,stale)
    @staticmethod
    def _fetch(url):
        from urllib.request import Request,urlopen
        import json
        with urlopen(Request(url,headers={'User-Agent':'TravelPlanner/6.12 (personal travel planner)'}),timeout=12) as r:return json.load(r)

def metno_normalize(raw,stamp,stale):
    rows=raw['properties']['timeseries']; groups={}
    for row in rows:
        d=row['time'][:10]; t=row['data']['instant']['details'].get('air_temperature')
        if t is not None:groups.setdefault(d,[]).append(t)
    current=rows[0]['data']['instant']['details']
    return dict(daily=dict(time=list(groups),temperature_2m_max=[max(v) for v in groups.values()],temperature_2m_min=[min(v) for v in groups.values()]),current=dict(temperature_2m=current.get('air_temperature'),relative_humidity_2m=current.get('relative_humidity'),wind_speed_10m=current.get('wind_speed',0)*3.6 if current.get('wind_speed') is not None else None),_fetched=stamp,_stale=stale,_source='MET Norway · UTC · extrema des points disponibles')
