"""Shared, bounded weather cache. No scraping or commercial credentials required."""
import json,time,threading,unicodedata
from collections import OrderedDict
from urllib.request import urlopen
from urllib.parse import urlencode
from urllib.error import HTTPError
from email.utils import parsedate_to_datetime

class Weather:
    def __init__(self, fetch=None, clock=time.time):
        self.fetch=fetch or self._fetch; self.clock=clock; self.cache=OrderedDict(); self.block={}; self.lock=threading.RLock()
    @staticmethod
    def _fetch(url):
        with urlopen(url,timeout=12) as r:return json.load(r)
    def get(self, kind, key, url, ttl, stale, validate):
        with self.lock:
            now=self.clock(); k=(kind,key); old=self.cache.get(k)
            if old and now-old[0]<ttl:return old[1],old[0],False
            try:
                if now<self.block.get(kind,0):raise RuntimeError('Service temporairement limité')
                value=self.fetch(url); validate(value)
                self.cache[k]=(now,value); self.cache.move_to_end(k)
                while len(self.cache)>512:self.cache.popitem(last=False)
                return value,now,False
            except Exception as exc:
                if isinstance(exc,HTTPError) and exc.code==429:
                    retry=exc.headers.get('Retry-After','') if exc.headers else ''
                    try:delay=float(retry)
                    except ValueError:
                        try:delay=parsedate_to_datetime(retry).timestamp()-now
                        except Exception:delay=900
                    self.block[kind]=now+max(60,delay)
                elif now>=self.block.get(kind,0):self.block[kind]=now+60
                if old and now-old[0]<=stale:return old[1],old[0],True
                raise
    def places(self, city):
        key=unicodedata.normalize('NFKC',city).strip().casefold()
        if not key: return []
        url='https://geocoding-api.open-meteo.com/v1/search?'+urlencode(dict(name=city.strip(),count=10,language='fr'))
        def valid(x):
            if not isinstance(x,dict) or x.get('error'):raise ValueError('Géocodage indisponible')
        return self.get('geo',key,url,86400,604800,valid)[0].get('results',[])
    def forecast(self, place):
        lat,lon=round(float(place['latitude']),4),round(float(place['longitude']),4)
        url='https://api.open-meteo.com/v1/forecast?'+urlencode(dict(latitude=lat,longitude=lon,daily='weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset,wind_speed_10m_max',current='temperature_2m,weather_code,apparent_temperature,relative_humidity_2m,wind_speed_10m',timezone='auto',forecast_days=15))
        def valid(x):
            if not x.get('daily',{}).get('time'):raise ValueError('Prévisions absentes')
        data,stamp,stale=self.get('forecast',(lat,lon),url,3600,86400,valid)
        return dict(data,_fetched=stamp,_stale=stale)

def fmt(value,unit=''):
    return '—' if value is None else f'{round(value)}{unit}'
