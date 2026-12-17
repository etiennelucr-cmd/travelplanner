import json, re, uuid, unicodedata, hmac
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from pathlib import Path
import pandas as pd
import folium
import streamlit.components.v1 as components
from collections import Counter
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import calendar
import html
import math
import urllib.parse
import random
import streamlit as st
import travel_v62 as v62
import travel_v63 as v63
import travel_v64 as v64
import travel_v65 as v65
import travel_v66 as v66
import travel_v67 as v67
import travel_v68 as v68
import travel_v69 as v69
import travel_v610 as v610
import travel_v611 as v611
import travel_v612 as v612
import travel_v613 as v613
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).parent
st.set_page_config(page_title='TravelPlanner — Correctif V6.13', page_icon='🧭', layout='wide')
st.markdown('''<style>
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#102f53,#193e62);color:white}
section[data-testid="stSidebar"] *{color:inherit}
section[data-testid="stSidebar"] div[role="radiogroup"] label{background:#254b6d;border-radius:11px;padding:11px 10px;margin:3px 0;transition:background .15s}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked){background:#087bce!important;color:white!important}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover{background:#35648b}
.tp-idea{border-radius:16px!important;box-shadow:0 3px 12px #0c33520c}
.tp-panel,.tp-kpi{box-shadow:0 4px 16px #0c33520b}
</style>''',unsafe_allow_html=True)


# Protection de l'interface avant tout accès aux données Supabase.
def require_login():
    if 'APP_PASSWORD' not in st.secrets or not str(st.secrets['APP_PASSWORD']).strip():
        st.error('Configurez APP_PASSWORD dans les Secrets Streamlit avant de continuer.')
        st.stop()
    if st.session_state.get('authenticated', False):
        return
    st.title('🔒 Travel Planner — Connexion')
    with st.form('login_form'):
        password = st.text_input('Mot de passe', type='password')
        submit = st.form_submit_button('Se connecter')
    if submit:
        if hmac.compare_digest(password.encode('utf-8'), str(st.secrets['APP_PASSWORD']).encode('utf-8')):
            st.session_state.authenticated = True
            st.rerun()
        else:
            st.error('Mot de passe incorrect.')
    st.stop()

require_login()

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(s).lower()) if not unicodedata.combining(c)).strip()

def read_json(path, default):
    try: return json.loads(path.read_text(encoding='utf-8-sig'))
    except Exception: return default

@st.cache_data
def coords():
    txt=(ROOT/'city-coordinates.js').read_text(encoding='utf-8')
    return json.loads(re.search(r'window\.TP_CITY_COORDS\s*=\s*(\{.*?\})\s*;',txt,re.S).group(1))

def markers(t):
    d=coords(); out=[]
    for x in t:
        name=str(x.get('name') or '')
        if x.get('lat') is not None and x.get('lon') is not None:
            out.append(dict(lat=float(x['lat']),lon=float(x['lon']),destination=name,statut=x.get('kind','')))
            continue
        parts=re.split(r'\s+[-–—]\s*|\s*/\s*|\s*→\s*',name)
        for part in parts:
            key=norm(part)
            if key in d:
                lat,lon=d[key];out.append(dict(lat=lat,lon=lon,destination=name,statut=x.get('kind','')))
    return out

def supabase_request(method, path, payload=None, prefer=None):
    url = st.secrets["SUPABASE_URL"].rstrip("/") + "/rest/v1/" + path
    key = st.secrets["SUPABASE_KEY"]
    headers = {"apikey": key, "Authorization": "Bearer " + key,
               "Content-Type": "application/json"}
    if prefer:
        headers["Prefer"] = prefer
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    try:
        with urlopen(Request(url, data=body, headers=headers, method=method), timeout=25) as response:
            raw = response.read()
            return json.loads(raw) if raw else None
    except HTTPError as e:
        raise RuntimeError(f"Supabase HTTP {e.code}: {e.read().decode('utf-8', errors='replace')[:300]}") from e
    except URLError as e:
        raise RuntimeError(f"Connexion Supabase impossible : {e.reason}") from e

def fetch_trips():
    rows = supabase_request("GET", "travelplanner_trips?select=id,data&order=id&limit=1000")
    return [row["data"] for row in rows if row["id"] != "__tp_records__"]

def upsert_trips(items):
    rows = [{"id": str(item["id"]), "data": item} for item in items]
    for i in range(0, len(rows), 100):
        supabase_request("POST", "travelplanner_trips?on_conflict=id", rows[i:i+100], "resolution=merge-duplicates,return=minimal")

def delete_trip(trip_id):
    from urllib.parse import quote
    supabase_request("DELETE", "travelplanner_trips?id=eq." + quote(str(trip_id), safe=""), prefer="return=minimal")

try:
    if 'SUPABASE_URL' not in st.secrets or 'SUPABASE_KEY' not in st.secrets:
        st.error('Configurez SUPABASE_URL et SUPABASE_KEY dans les Secrets de Streamlit Cloud.')
        st.stop()
    if 'trips' not in st.session_state:
        remote = fetch_trips()
        if not remote:
            initial = read_json(ROOT/'data'/'trips.json', [])
            if initial:
                upsert_trips(initial)
                remote = fetch_trips()
        st.session_state.trips = remote
except Exception as e:
    st.error(f"Erreur Supabase : {e}. Aucune modification n'a été effectuée localement.")
    st.stop()


# Les données originales ont souvent country="" : classification locale, sans modifier Supabase.
COUNTRY_OVERRIDES = {
    'toulon': 'France', 'montpellier': 'France', 'strasbourg': 'France', 'lille': 'France',
    'nantes': 'France', 'bordeaux': 'France', 'rennes': 'France', 'reims': 'France',
    'londres': 'Royaume-Uni', 'dublin': 'Irlande', 'utrecht': 'Pays-Bas', 'rotterdam': 'Pays-Bas',
    'amsterdam': 'Pays-Bas', 'la haye': 'Pays-Bas', 'ghent': 'Belgique', 'gand': 'Belgique',
    'antwerp': 'Belgique', 'anvers': 'Belgique', 'bruges': 'Belgique', 'ostende': 'Belgique',
    'oostende': 'Belgique', 'mechelen': 'Belgique', 'malines': 'Belgique', 'leuven': 'Belgique',
    'louvain': 'Belgique', 'bruxelles': 'Belgique', 'liege': 'Belgique', 'namur': 'Belgique',
    'mons': 'Belgique', 'lausanne': 'Suisse', 'basel': 'Suisse', 'bale': 'Suisse',
    'geneve': 'Suisse', 'zurich': 'Suisse', 'berne': 'Suisse', 'montreux': 'Suisse',
    'francfort': 'Allemagne', 'frankfurt': 'Allemagne', 'cologne': 'Allemagne', 'koln': 'Allemagne',
    'aachen': 'Allemagne', 'aix la chapelle': 'Allemagne', 'treves': 'Allemagne', 'trier': 'Allemagne',
    'dusseldorf': 'Allemagne', 'berlin': 'Allemagne', 'munich': 'Allemagne', 'hambourg': 'Allemagne',
    'hamburg': 'Allemagne', 'stuttgart': 'Allemagne', 'heidelberg': 'Allemagne',
    'turin': 'Italie', 'milan': 'Italie', 'rome': 'Italie', 'venise': 'Italie',
    'florence': 'Italie', 'genes': 'Italie', 'madrid': 'Espagne', 'barcelone': 'Espagne',
    'seville': 'Espagne', 'valence': 'Espagne', 'bilbao': 'Espagne', 'lisbonne': 'Portugal',
    'porto': 'Portugal', 'vienne': 'Autriche', 'salzbourg': 'Autriche', 'luxembourg': 'Luxembourg',
    'prague': 'République tchèque', 'copenhague': 'Danemark', 'varsovie': 'Pologne', 'monaco': 'Monaco',
    'minsk': 'Biélorussie', 'molde': 'Norvège', 'oslo': 'Norvège', 'bergen': 'Norvège', 'tromso': 'Norvège', 'antibes': 'France', 'cannes': 'France'
}
@st.cache_data
def city_country_catalog():
    catalog=read_json(ROOT/'data'/'europe-cities.json',{})
    lookup={}
    for country,names in catalog.items():
        for city in names: lookup.setdefault(norm(city),country)
    lookup.update(COUNTRY_OVERRIDES)
    return lookup

def split_destinations(name):
    # Le libellé d'événement après des guillemets n'est pas une ville.
    cleaned=re.split(r'["“”]',str(name),maxsplit=1)[0].strip()
    return [p.strip(' ,') for p in re.split(r'\s+[-–—]\s*|\s*/\s*|\s*→\s*|\s*,\s*',cleaned) if p.strip(' ,')]

def country_for(name,explicit=''):
    if explicit and str(explicit).strip(): return str(explicit).strip()
    lookup=city_country_catalog()
    for part in split_destinations(name):
        key=norm(part)
        if key in lookup: return lookup[key]
        if key in COUNTRY_OVERRIDES: return COUNTRY_OVERRIDES[key]
    return ''

COUNTRY_CODES = {
    'Albanie': 'al', 'Allemagne': 'de', 'Andorre': 'ad', 'Autriche': 'at', 'Belgique': 'be',
    'Biélorussie': 'by', 'Bosnie-Herzégovine': 'ba', 'Bulgarie': 'bg', 'Chypre': 'cy',
    'Croatie': 'hr', 'Danemark': 'dk', 'Espagne': 'es', 'Estonie': 'ee', 'Finlande': 'fi',
    'France': 'fr', 'Grèce': 'gr', 'Hongrie': 'hu', 'Irlande': 'ie', 'Islande': 'is',
    'Italie': 'it', 'Kosovo': 'xk', 'Lettonie': 'lv', 'Liechtenstein': 'li', 'Lituanie': 'lt',
    'Luxembourg': 'lu', 'Macédoine du Nord': 'mk', 'Malte': 'mt', 'Moldavie': 'md',
    'Monaco': 'mc', 'Monténégro': 'me', 'Norvège': 'no', 'Pays-Bas': 'nl', 'Pologne': 'pl',
    'Portugal': 'pt', 'République tchèque': 'cz', 'Roumanie': 'ro', 'Royaume-Uni': 'gb',
    'Saint-Marin': 'sm', 'Serbie': 'rs', 'Slovaquie': 'sk', 'Slovénie': 'si', 'Suède': 'se',
    'Suisse': 'ch', 'Turquie': 'tr', 'Ukraine': 'ua', 'Vatican': 'va', 'États-Unis': 'us'
}
def flag_html(country):
    code=COUNTRY_CODES.get(country)
    return f'<img src="https://flagcdn.com/w40/{code}.png" alt="{safe(country)}" width="30" height="20" style="object-fit:cover;border-radius:3px;box-shadow:0 1px 4px #0002;vertical-align:middle">' if code else '🌍'
def flag_for(t): return flag_html(country_for(t.get('name',''),t.get('country','')))
@st.cache_data(ttl=86400,show_spinner=False)
def city_photo(city):
    # Wikipedia thumbnail; missing/offline -> elegant text-only card, never a false city photo.
    from urllib.parse import quote
    for lang in ('fr','en'):
        try:
            req=Request(f'https://{lang}.wikipedia.org/api/rest_v1/page/summary/{quote(city.replace(" ","_"))}',headers={'User-Agent':'TravelPlanner/6.3 (personal travel app)'})
            with urlopen(req,timeout=3) as resp: item=json.load(resp)
            thumb=item.get('thumbnail',{}).get('source')
            if thumb and item.get('type')!='disambiguation': return thumb
        except Exception: pass
    return ''


def safe(x): return html.escape(str(x),quote=True)

def local_markers(trips):
    d=coords(); out=[]; missing=[]
    for t in trips:
        name=str(t.get('name') or '')
        if t.get('lat') is not None and t.get('lon') is not None:
            try: out.append(dict(lat=float(t['lat']),lon=float(t['lon']),destination=name,statut=original_status(t)));continue
            except (TypeError,ValueError):pass
        found=0
        for part in split_destinations(name):
            key=norm(part)
            if key in d:
                lat,lon=d[key];out.append(dict(lat=lat,lon=lon,destination=name,statut=original_status(t)));found+=1
        if not found:missing.append(name)
    return out,missing

def weather_symbol(code):
    if code is None:return '—'
    if code==0:return '☀️'
    if code in (1,2,3):return '⛅'
    if code in (45,48):return '🌫️'
    if code in (51,53,55,56,57,61,63,65,66,67,80,81,82):return '🌧️'
    if code in (71,73,75,77,85,86):return '❄️'
    if code in (95,96,99):return '⛈️'
    return '🌤️'

@st.cache_resource(show_spinner=False)
def weather_service():
    return v612.Weather612()

def forecast_city(city):
    places=weather_service().places(city)
    if not places: raise ValueError('Ville introuvable')
    place=places[0]
    return place,weather_service().forecast(place)

def render_calendar(trips,yr,mo):
    today=date.today(); cal=calendar.Calendar(firstweekday=0)
    names=['Lun','Mar','Mer','Jeu','Ven','Sam','Dim']
    cells=''.join(f'<div class="tp-cal-dayname">{d}</div>' for d in names)
    for week in cal.monthdatescalendar(yr,mo):
        for day in week:
            active=[t for t in trips if str(t.get('start',''))[:10]==day.isoformat()]
            cl=' tp-cal-out' if day.month!=mo else ''
            if day==today:cl+=' tp-cal-today'
            if active:cl+=' tp-cal-trip'
            chips=''.join(f'<div class="tp-cal-chip" title="{safe(t.get("name",""))}">{safe(t.get("name",""))[:14]}</div>' for t in active[:2])
            cells+=f'<div class="tp-cal-cell{cl}"><b>{day.day}</b>{chips}</div>'
    return '<div class="tp-calendar">'+cells+'</div>'
st.markdown("""<style>
/* V7.7 : deux composants independants, selectionnes par CSS au niveau Streamlit. */
.st-key-tp_header_mobile {display:none!important}
@media(max-width:700px){
  .st-key-tp_header_desktop {display:none!important}
  .st-key-tp_header_mobile {display:block!important}
  .st-key-tp_header_mobile iframe {height:445px!important;min-height:445px!important;max-height:445px!important}
  .st-key-tp_header_mobile [data-testid="stCustomComponent"] {height:445px!important;min-height:445px!important}
}
</style>""",unsafe_allow_html=True)
st.markdown("""<style>
.stApp {background:#f2f6fd;color:#0b2346}
[data-testid="stSidebar"] {background:#193a5b}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2,
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h3,
[data-testid="stSidebar"] label {color:#fff!important}
[data-testid="stSidebar"] [data-testid="stMetric"] {background:#254b6b!important;border:1px solid #41617f!important}
[data-testid="stSidebar"] [data-testid="stMetric"] * {color:#fff!important}
[data-testid="stSidebar"] button {background:#254b6b!important;color:#fff!important;border:1px solid #476a8b!important}
[data-testid="stSidebar"] button * {color:#fff!important}
[data-testid="stSidebar"] [data-testid="stFileUploader"] {background:#254b6b;border-radius:10px;padding:10px}
h1,h2,h3 {color:#0b2346}
[data-testid="stMetric"] {background:white;border:1px solid #d0e1f7;border-radius:12px;padding:16px}
.stTabs [data-baseweb="tab-list"] {background:#e8f1fa;border-radius:12px;flex-wrap:wrap}
.stTabs [data-baseweb="tab"] {font-weight:650}
.tp-header{background:#173858;color:white;padding:16px 22px;border-radius:13px;margin-bottom:20px;display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap}
.tp-header h1{color:white;font-size:30px;margin:0}.tp-header small{color:#d4e6f9}
.tp-clock{background:#edf5ff;color:#102e50;padding:12px 20px;border-radius:12px;font-weight:700}
.tp-kpi{background:white;border:1px solid #cbdff7;border-radius:13px;padding:18px;min-height:120px;display:flex;gap:15px;align-items:center}
.tp-kpi .tp-icon{font-size:28px;background:#e6f1ff;border-radius:50%;padding:10px}
.tp-kpi strong{font-size:30px;color:#0b2346;display:block;line-height:1.1}.tp-kpi small{color:#496889}
.tp-panel{background:white;border:1px solid #d0e1f7;border-radius:13px;padding:20px;margin-top:12px}
.tp-bars{display:flex;align-items:end;gap:15px;height:205px;border-bottom:1px solid #cbdff7;padding:10px 10px 0}
.tp-bar-wrap{flex:1;display:flex;flex-direction:column;justify-content:end;align-items:center;height:100%;font-size:12px}
.tp-bar{width:68%;max-width:65px;background:linear-gradient(#59adff,#2a83e8);border-radius:5px 5px 0 0}
.tp-depart{padding:10px 0;border-bottom:1px solid #e0e9f5}

.tp-header{background:linear-gradient(110deg,#102d51,#1b4773);box-shadow:0 12px 30px #17385820;border:1px solid #335d83}
.tp-panel,.tp-kpi{box-shadow:0 6px 24px #1436570b;transition:box-shadow .2s ease}
.tp-kpi:hover,.tp-panel:hover{box-shadow:0 9px 30px #14365718}
.tp-kpi .tp-icon{background:#eaf3ff}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#112e50,#193e60)}
[data-testid="stSidebar"] [data-testid="stMetric"]{border-radius:13px}
.stButton>button[kind="primary"]{background:#0877d5;border:0;border-radius:10px}
.stButton>button{border-radius:10px}
[data-testid="stVerticalBlockBorderWrapper"]{border-radius:14px}
.tp-donut{width:230px;height:230px;border-radius:50%;display:grid;place-items:center;flex-shrink:0}
.tp-donut-center{background:white;border-radius:50%;height:135px;width:135px;display:flex;align-items:center;justify-content:center;flex-direction:column;box-shadow:inset 0 0 0 1px #e5ecf8}
.tp-donut-center b{font-size:34px;color:#0e2c51}.tp-donut-center small{color:#526a85}
.tp-legend{display:grid;grid-template-columns:1fr 1fr;gap:10px 22px;align-content:center;flex:1}
.tp-legend-item{font-size:13px;color:#213d5f;white-space:nowrap}.tp-dot{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:8px}
.tp-country-layout{display:flex;align-items:center;justify-content:center;gap:28px;flex-wrap:wrap;min-height:255px}
.tp-depart{display:flex;align-items:center;gap:12px}.tp-depart .tp-flag{font-size:24px}.tp-depart .tp-when{margin-left:auto;background:#fff2df;border-radius:9px;padding:6px 10px;color:#bc6109;font-size:12px;font-weight:700}
.tp-calendar{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:5px}.tp-cal-dayname{background:#e7f0fb;text-align:center;border-radius:7px;padding:9px 2px;font-weight:700;color:#173858}
.tp-cal-cell{min-height:69px;border:1px solid #d9e5f4;background:white;border-radius:9px;padding:6px;font-size:13px}.tp-cal-out{opacity:.32}.tp-cal-today{border:2px solid #0078df;background:#e8f5ff}.tp-cal-trip{background:#fff0f0;border-color:#ffd1d1}.tp-cal-chip{background:#d8edff;border-radius:5px;padding:2px 4px;font-size:11px;margin-top:3px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.tp-weather-grid{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px}.tp-weather-day{background:white;border:1px solid #d9e5f4;border-radius:12px;padding:12px 5px;text-align:center;font-size:12px}.tp-weather-day .tp-wicon{font-size:28px;margin:7px 0}.tp-weather-day b{font-size:14px;color:#12385d}.tp-weather-day small{color:#607b99}
.tp-idea{background:white;border:1px solid #d5e5f8;border-radius:13px;padding:15px;min-height:128px}.tp-idea b{color:#0d3159}.tp-idea p{font-size:13px;color:#59718c}
@media(max-width:700px){
  
  .block-container{padding:0.7rem 0.8rem 2rem!important;max-width:100%!important}
  h1{font-size:1.55rem!important}h2{font-size:1.3rem!important}h3{font-size:1.12rem!important}
  [data-testid="stHorizontalBlock"]{flex-wrap:wrap!important;gap:.65rem!important}
  [data-testid="column"]{min-width:100%!important;flex:1 1 100%!important}
  .tp-panel{padding:12px!important;margin-top:6px!important}
  .tp-bars{height:155px!important;gap:5px!important}
  .tp-bar-wrap{font-size:10px!important}
  .tp-country-layout{gap:12px!important}
  .tp-donut{width:165px!important;height:165px!important}
  .tp-donut-center{width:94px!important;height:94px!important}
  .tp-donut-center b{font-size:25px!important}
  .tp-legend{grid-template-columns:1fr 1fr!important;gap:7px!important}
  .tp-legend-item{font-size:11px!important;white-space:normal!important}
  .tp-weather-grid{grid-template-columns:repeat(2,minmax(0,1fr))!important}
  .tp-calendar{gap:2px!important}
  .tp-cal-cell{min-height:42px!important;padding:3px!important;font-size:10px!important}
  .tp-cal-dayname{font-size:10px!important;padding:5px 0!important}
  .tp-depart{gap:6px!important;flex-wrap:wrap}
  .tp-depart .tp-flag{font-size:20px}
  .tp-depart .tp-when{font-size:10px!important;padding:4px 6px!important}
  [data-testid="stSidebarCollapsedControl"]{display:flex!important}
}
@media(max-width:1000px){.tp-weather-grid{grid-template-columns:repeat(4,1fr)}.tp-legend{grid-template-columns:1fr}.tp-cal-cell{min-height:53px}}
</style>""",unsafe_allow_html=True)

def original_status(t):
    if t.get('kind') == 'past':
        return 'past'
    if t.get('kind') == 'wish':
        return 'wish'
    if t.get('start') and not re.search(r'Projet / souhait',str(t.get('notes') or ''),re.I):
        return 'scheduled'
    return 'wish'

def htmlsafe(value):
    import html
    return html.escape(str(value))

with st.sidebar:
    st.markdown('## ✈️ Travel Planner')
    nav_items=['📊 Tableau de bord','🗺️ Carte & voyages','🏛️ Visites','🌦️ Météo','💡 Idées','🚉 Mobilité & gares','🏨 Hôtels']
    if st.session_state.get('tp_nav_selected') == '🚆 Transports': st.session_state['tp_nav_selected']='🚉 Mobilité & gares'
    if st.session_state.get('tp_nav_selected') not in nav_items:
        st.session_state['tp_nav_selected']=nav_items[0]
    with st.container(key='tp_nav_buttons'):
        for i, nav_name in enumerate(nav_items):
            st.button(nav_name, key=f'tp_nav_btn_{i}', use_container_width=True,
                      type='primary' if st.session_state['tp_nav_selected']==nav_name else 'secondary',
                      on_click=lambda name=nav_name: st.session_state.update(tp_nav_selected=name))
    section=st.session_state['tp_nav_selected']
    st.divider()
    st.caption('OUTILS & SAUVEGARDE')
    st.header('Sauvegarde et restauration')
    st.download_button('⬇️ Télécharger mes voyages (JSON)',json.dumps(st.session_state.trips,ensure_ascii=False,indent=2).encode('utf-8'),'trips-sauvegarde.json','application/json',use_container_width=True)
    up=st.file_uploader('Restaurer un fichier trips.json',type=['json'])
    if up and st.button('Restaurer cette sauvegarde'):
        try:
            data=json.load(up)
            if not isinstance(data,list): raise ValueError('Le JSON doit contenir une liste')
            
            for item in data:
                item['id'] = str(item.get('id') or uuid.uuid4())
            upsert_trips(data)
            st.session_state.trips=fetch_trips();st.success(f'{len(data)} voyages importés dans Supabase (sans supprimer les autres).');st.rerun()
        except Exception as e: st.error(str(e))

    st.divider()
    if st.button('🔒 Se déconnecter',use_container_width=True):
        st.session_state.authenticated=False
        st.rerun()


from datetime import date
from collections import Counter
from urllib.parse import quote

def get_records():
    rows=supabase_request('GET','travelplanner_trips?id=eq.__tp_records__&select=data')
    return rows[0]['data'] if rows else {'budgets':{},'journals':{}}

def save_records(data):
    upsert_trips([{'id':'__tp_records__',**data}])

if 'records' not in st.session_state:
    try: st.session_state.records=get_records()
    except Exception as exc: st.warning('Carnets et budgets non chargés : '+str(exc));st.session_state.records={'budgets':{},'journals':{}}

all_trips=st.session_state.trips
count_past=sum(original_status(t)=='past' for t in all_trips)
count_future=sum(original_status(t)=='scheduled' for t in all_trips)
count_wish=sum(original_status(t)=='wish' for t in all_trips)
# Horloge en direct dans le navigateur : Europe/Paris, avec secondes et heure d'été/hiver.
# La météo de Paris est affichée à côté ; une indisponibilité API ne bloque jamais l'app.
try:
    paris_data=weather_service().forecast({'latitude':48.857,'longitude':2.351})
    paris_weather=paris_data.get('current',{})
    temp=v611.fmt(paris_weather.get('temperature_2m'),'°C')+(' *' if paris_data['_stale'] else '')
    symbol=weather_symbol(paris_weather.get('weather_code'))
except Exception:
    temp='—';symbol='🌤️'
# Fêtes et prénoms traditionnels français. Plusieurs calendriers peuvent différer.
SAINTS_FR = {
  '10-01':'Thérèse de l’Enfant-Jésus','10-02':'Léger','10-03':'Gérard','10-04':'François d’Assise',
  '10-05':'Fleur','10-06':'Bruno','10-07':'Serge','10-08':'Pélagie','10-09':'Denis',
  '10-10':'Ghislain','10-11':'Firmin','10-12':'Wilfried','10-13':'Géraud','10-14':'Juste',
  '10-15':'Thérèse d’Avila','10-16':'Edwige','10-17':'Baudouin','10-18':'Luc',
  '10-19':'René','10-20':'Adeline','10-21':'Céline','10-22':'Élodie','10-23':'Jean de Capistran',
  '10-24':'Florentin','10-25':'Crépin','10-26':'Dimitri','10-27':'Émeline',
  '10-28':'Simon et Jude','10-29':'Narcisse','10-30':'Bienvenue','10-31':'Quentin',
  '11-01':'Toussaint','11-02':'Commémoration des défunts','11-03':'Hubert','11-04':'Charles',
  '11-05':'Sylvie','11-06':'Bertille','11-07':'Carine','11-08':'Geoffroy','11-09':'Théodore',
  '11-10':'Léon','11-11':'Martin','11-12':'Christian','11-13':'Brice','11-14':'Sidoine',
  '11-15':'Albert','11-16':'Marguerite','11-17':'Élisabeth','11-18':'Aude',
  '11-19':'Tanguy','11-20':'Edmond','11-21':'Présent. de Marie','11-22':'Cécile',
  '11-23':'Clément','11-24':'Flora','11-25':'Catherine','11-26':'Delphine',
  '11-27':'Séverin','11-28':'Jacques','11-29':'Saturnin','11-30':'André',
}
saints_json=json.dumps(SAINTS_FR,ensure_ascii=False)
# Calendrier miniature intégré au bandeau : navigation locale sans rechargement Streamlit.
calendar_events = {}
for trip in all_trips:
    start = str(trip.get('start') or '')[:10]
    if re.match(r'^\d{4}-\d{2}-\d{2}$', start):
        calendar_events.setdefault(start, []).append(str(trip.get('name') or 'Voyage'))
# Colorier aussi les journées intermédiaires des séjours datés.
for trip in all_trips:
    start = str(trip.get('start') or '')[:10]
    finish = str(trip.get('end') or '')[:10]
    try:
        d0, d1 = date.fromisoformat(start), date.fromisoformat(finish)
        if d0 <= d1 and (d1-d0).days <= 60:
            for offset in range((d1-d0).days+1):
                key=(d0+timedelta(days=offset)).isoformat()
                calendar_events.setdefault(key, []).append(str(trip.get('name') or 'Voyage'))
    except (ValueError, TypeError):
        pass
calendar_events_json = json.dumps(calendar_events, ensure_ascii=False).replace('<', '\\u003c')
header_html=f"""<!doctype html><html lang='fr'><meta charset='utf-8'><style>
*{{box-sizing:border-box}}body{{margin:0;font-family:Arial,sans-serif;color:white}}
.header{{background:linear-gradient(110deg,#102d51,#1b4773);border-radius:15px;padding:10px 14px;display:grid;grid-template-columns:minmax(185px,1fr) 310px 432px 224px;align-items:center;gap:10px;min-height:128px}}
.brand{{font-size:20px;font-weight:800}}.brand small{{font-size:14px;color:#d5e8ff}}.sub{{font-size:12px;color:#d5e8ff;margin-top:5px}}
.clockweather{{background:#f0f6ff;color:#102d51;padding:7px 10px;border-radius:12px;display:flex;gap:12px;align-items:center}}
.clock{{font-size:24px;font-weight:800;letter-spacing:1px;font-variant-numeric:tabular-nums}}.small{{font-size:12px;color:#526a85}}.weather{{border-left:1px solid #c8d9eb;padding-left:12px;font-size:18px;font-weight:800}}.saint{{font-size:11px;color:#42658b;margin-top:4px;font-weight:600}}
.kpis{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:5px;align-items:center}}.kpi{{display:flex;align-items:center;gap:4px;background:#f4f8ff;color:#102d51;border-radius:10px;padding:9px 5px;min-width:0}}.kpi-icon{{font-size:18px}}.kpi-num{{font-size:20px;font-weight:800;line-height:1}}.kpi-label{{font-size:11px;font-weight:700;margin-top:4px}}.mini-cal{{background:#f4f8ff;color:#15385e;border-radius:12px;padding:8px 10px;width:224px;flex-shrink:0}}.mini-cal-head{{display:flex;justify-content:space-between;align-items:center;font-weight:700;font-size:12px;margin-bottom:5px}}.mini-cal-head button{{border:0;background:#dbeafe;border-radius:6px;cursor:pointer;padding:2px 8px;color:#17416b;font-size:15px}}.mini-cal-grid{{display:grid;grid-template-columns:repeat(7,1fr);gap:2px;text-align:center}}.mini-cal-grid span{{font-size:10px;line-height:20px;min-height:20px;border-radius:5px}}.mini-cal-grid .dow{{color:#6884a4;font-weight:700}}.mini-cal-grid .has-trip{{background:#facc15!important;color:#713f12!important;font-weight:900;box-shadow:inset 0 0 0 1px #eab308}}.mini-cal-grid .past{{background:#fee2e2;color:#b91c1c;font-weight:700}}.mini-cal-grid .has-trip{{background:#facc15!important;color:#713f12!important}}.mini-cal-grid .today{{outline:2px solid #2683e8}}@media(max-width:1320px){{.header{{grid-template-columns:1fr 310px 432px;grid-template-rows:auto auto}}.mini-cal{{grid-column:3;grid-row:2;justify-self:end}}}}@media(max-width:700px){{body{{overflow:visible}}.header{{display:grid;grid-template-columns:1fr 1fr;gap:7px;padding:10px;min-height:0;align-items:stretch}}.header>div:first-child{{grid-column:1/-1}}.brand{{font-size:17px}}.sub{{font-size:10px}}.clockweather{{grid-column:1/-1;justify-content:space-around;padding:7px;gap:8px}}.clock{{font-size:21px}}.weather{{font-size:16px}}.small{{font-size:10px}}.saint{{font-size:10px}}.kpis{{grid-column:1/-1;grid-template-columns:repeat(4,minmax(0,1fr));gap:4px}}.kpi{{display:block;text-align:center;padding:6px 2px}}.kpi-icon{{font-size:15px}}.kpi-num{{font-size:18px}}.kpi-label{{font-size:9px}}.mini-cal{{grid-column:1/-1;grid-row:auto;width:100%;padding:6px 10px;justify-self:stretch}}.mini-cal-grid span{{font-size:10px;line-height:18px;min-height:18px}}}}@media(min-width:701px) and (max-width:900px){{.header{{display:flex;flex-wrap:wrap;align-items:center}}.mini-cal{{margin-left:auto}}}}
</style><div class='header'><div><div class='brand'>Vue d’ensemble de mes voyages</div><div class='sub'>✈️ Travel Planner · Tableau de bord</div></div>
<div class='clockweather'><div><div class='small' id='today'>Heure de France</div><div class='clock' id='clock'>--:--:--</div><div class='small'>🇫🇷 Europe/Paris</div></div><div class='weather'><div class='small'>Paris</div>{symbol} {temp}<div class='small'>Météo actuelle</div><div class='saint' id='saint'>📅 Saint du jour</div></div></div>
<div class='kpis'>
<div class='kpi'><span class='kpi-icon'>🌐</span><div><div class='kpi-num'>{len(all_trips)}</div><div class='kpi-label'>Voyages</div></div></div>
<div class='kpi'><span class='kpi-icon'>📍</span><div><div class='kpi-num'>{len({norm(part) for t in all_trips for part in split_destinations(t.get('name','')) if norm(part) in coords()})}</div><div class='kpi-label'>Villes</div></div></div>
<div class='kpi'><span class='kpi-icon'>📷</span><div><div class='kpi-num'>{count_past}</div><div class='kpi-label'>Visités</div></div></div>
<div class='kpi'><span class='kpi-icon'>🎈</span><div><div class='kpi-num'>{count_future}</div><div class='kpi-label'>À venir</div></div></div>
</div>
<div class='mini-cal'><div class='mini-cal-head'><button onclick='moveMonth(-1)' aria-label='Deux semaines précédentes'>‹</button><span id='cal-month'>Calendrier</span><button onclick='moveMonth(1)' aria-label='Deux semaines suivantes'>›</button></div><div class='mini-cal-grid' id='cal-grid'></div></div>
</div>
<script>
const trips={calendar_events_json};const saints={saints_json};
const nowParis=new Date(new Date().toLocaleString('en-US',{{timeZone:'Europe/Paris'}}));
let weekStart=new Date(nowParis.getFullYear(),nowParis.getMonth(),nowParis.getDate());
weekStart.setDate(weekStart.getDate()-(weekStart.getDay()+6)%7);
function moveMonth(delta){{weekStart.setDate(weekStart.getDate()+delta*14);drawCalendar()}}
function drawCalendar(){{
 let end=new Date(weekStart);end.setDate(end.getDate()+13);
 const format=new Intl.DateTimeFormat('fr-FR',{{day:'numeric',month:'short'}});
 document.getElementById('cal-month').textContent=format.format(weekStart)+' – '+format.format(end);
 let g=document.getElementById('cal-grid');g.innerHTML='';
 for(let n of ['L','M','M','J','V','S','D']){{let e=document.createElement('span');e.className='dow';e.textContent=n;g.appendChild(e)}}
 for(let k=0;k<14;k++){{
  let d=new Date(weekStart);d.setDate(d.getDate()+k);
  let e=document.createElement('span');
  let key=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
  e.textContent=d.getDate();
  if(d.getTime()<new Date(nowParis.getFullYear(),nowParis.getMonth(),nowParis.getDate()).getTime())e.classList.add('past');if(trips[key]){{e.classList.add('has-trip');e.title=trips[key].join(', ')}}
  if(key===nowParis.getFullYear()+'-'+String(nowParis.getMonth()+1).padStart(2,'0')+'-'+String(nowParis.getDate()).padStart(2,'0'))e.classList.add('today');
  g.appendChild(e);
 }}
}}drawCalendar();
function tick(){{let d=new Date();let md=new Intl.DateTimeFormat('fr-FR',{{timeZone:'Europe/Paris',month:'2-digit',day:'2-digit'}}).format(d).split('/');let saint=saints[md[1]+'-'+md[0]];document.getElementById('saint').textContent=saint?'🌼 Saint du jour : '+saint:'🌼 Saint du jour : à consulter';document.getElementById('clock').textContent=new Intl.DateTimeFormat('fr-FR',{{timeZone:'Europe/Paris',hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false}}).format(d);document.getElementById('today').textContent=new Intl.DateTimeFormat('fr-FR',{{timeZone:'Europe/Paris',weekday:'long',day:'numeric',month:'long',year:'numeric'}}).format(d)}}tick();setInterval(tick,1000);</script></html>"""
if section == '📊 Tableau de bord':
    travel_title = 'Le monde vous attend'
    st.markdown('<div class="tp63-banner"><h2>'+travel_title+'</h2><p>Vos souvenirs et vos prochaines aventures</p></div>',unsafe_allow_html=True)
    for col,(label,value) in zip(st.columns(4), [('Voyages',len(all_trips)),('Effectués',count_past),('À venir',count_future),('Envies',count_wish)]):
        col.metric(label,value)
    with st.container(key='tp_header_desktop'):
        components.html(header_html,height=185,scrolling=False)
    with st.container(key='tp_header_mobile'):
        components.html(header_html,height=445,scrolling=False)
    years=Counter(str(t.get('start',''))[:4] for t in all_trips if re.match(r'^\d{4}-',str(t.get('start',''))))
    left,right=st.columns(2)
    with left:
        st.subheader('Voyages par année')
        if years:
            highest=max(years.values())
            bars=''.join(f'<div class="tp-bar-wrap"><b>{years[y]}</b><div class="tp-bar" style="height:{max(3,round(years[y]/highest*155))}px"></div><span>{htmlsafe(y)}</span></div>' for y in sorted(years))
            st.markdown('<div class="tp-panel"><div class="tp-bars">'+bars+'</div></div>',unsafe_allow_html=True)
        st.subheader('Répartition des destinations')
        # Une étape multi-villes compte pour chaque ville ; les inconnues restent hors graphique.
        country_counts=Counter()
        unknown_countries=[]
        for trip in all_trips:
            parts=split_destinations(trip.get('name',''))
            for part in parts:
                country=country_for(part,trip.get('country',''))
                if country:country_counts[country]+=1
                else:unknown_countries.append(part)
        if unknown_countries:
            country_counts['Pays à préciser'] += len(unknown_countries)
        if country_counts:
            colors=['#1976d2','#ff8229','#f2b900','#21ad85','#7157eb','#ff5c7a','#a5b7d0','#5d8ad5','#e8a5b8','#94a3b8']
            identified=[(k,v) for k,v in country_counts.most_common() if k!='Pays à préciser']
            pairs=identified[:7]
            if len(identified)>7:pairs.append(('Autres',sum(v for _,v in identified[7:])))
            if country_counts.get('Pays à préciser'):pairs.append(('Pays à préciser',country_counts['Pays à préciser']))
            total=sum(country_counts.values());cur=0;stops=[];legend=[]
            for i,(country,n) in enumerate(pairs):
                pct=100*n/total
                stops.append(f'{colors[i%len(colors)]} {cur:.3f}% {cur+pct:.3f}%');cur+=pct
                legend.append(f'<div class="tp-legend-item"><span class="tp-dot" style="background:{colors[i%len(colors)]}"></span>{safe(country)} <b>{n}</b> ({pct:.0f}%)</div>')
            donut=f'<div class="tp-donut" style="background:conic-gradient({",".join(stops)})"><div class="tp-donut-center"><b>{total}</b><small>destinations</small></div></div>'
            st.markdown('<div class="tp-panel"><div class="tp-country-layout">'+donut+'<div class="tp-legend">'+''.join(legend)+'</div></div></div>',unsafe_allow_html=True)
        if unknown_countries:
            st.caption(f'{len(unknown_countries)} destination(s) sans pays identifié, affichées dans « Pays à préciser ». Total préservé, aucun pays inventé et aucune donnée Supabase modifiée.')
    with right:
        st.subheader('Prochains départs')
        upcoming=sorted([t for t in all_trips if str(t.get('start',''))>=date.today().isoformat() and original_status(t)=='scheduled'],key=lambda t:t['start'])[:8]
        if not upcoming: st.info('Aucun départ daté à venir.')
        else:
            rows=''
            for t in upcoming:
                dt=date.fromisoformat(t['start'][:10]);days=(dt-date.today()).days
                badge='Aujourd’hui' if days==0 else f'Dans {days} jours'
                weather_note=''
                if 0<=days<=14:
                    try:
                        place,wx=forecast_city(split_destinations(t.get('name',''))[0])
                        daily=wx.get('daily',{}); idx=daily.get('time',[]).index(dt.isoformat())
                        weather_note=f' · {weather_symbol(daily["weather_code"][idx])} {round(daily["temperature_2m_max"][idx])}°C (prévision en cache)' if wx.get('_stale') else f' · {weather_symbol(daily["weather_code"][idx])} {round(daily["temperature_2m_max"][idx])}°C (prévision)'
                    except Exception: weather_note=' · météo indisponible'
                else: weather_note=' · météo à venir (prévisions non disponibles)'
                rows+=f'<div class="tp-depart"><span class="tp-flag">{flag_for(t)}</span><div><b>{safe(t.get("name",""))}</b><br><small>{dt.strftime("%d/%m/%Y")}{safe(weather_note)}</small></div><span class="tp-when">{badge}</span></div>'
            st.markdown('<div class="tp-panel">'+rows+'</div>',unsafe_allow_html=True)

if section == '🗺️ Carte & voyages':
    tab_map,tab_add=st.tabs(['🗺️ Carte','➕ Ajouter / modifier'])
    with tab_map:
        filt=st.selectbox('Afficher',['Tous','Effectués','À venir'])
        subset=[x for x in st.session_state.trips if filt=='Tous' or original_status(x)==('past' if filt=='Effectués' else 'scheduled')]
        pts,missing=local_markers(subset)
        st.write(f'{len(pts)} marqueurs pour {len(subset)} voyages (les étapes multi-villes peuvent produire plusieurs marqueurs).')
        if pts:
            m=folium.Map(location=[47.8,5.4],zoom_start=5,tiles='OpenStreetMap',control_scale=True)
            colors={'past':'blue','scheduled':'orange','wish':'purple'}
            for p in pts:
                match=next((t for t in subset if t.get('name')==p['destination']),{})
                folium.Marker([p['lat'],p['lon']],popup=folium.Popup(htmlsafe(p['destination']),max_width=260),tooltip=p['destination'],icon=folium.Icon(color=colors.get(original_status(match),'blue'),icon='info-sign')).add_to(m)
            components.html(m.get_root().render(),height=560,scrolling=False)
        else: st.info('Aucune coordonnée disponible pour les destinations filtrées.')
        if missing:
            with st.expander(f'{len(missing)} intitulés sans ville reconnue'):
                st.write(', '.join(missing))
                st.caption('Les intitulés d’événements ne sont pas interprétés comme des villes. Tu peux préciser une ville ou des coordonnées dans Ajouter / modifier.')
    with tab_add:
        trips=st.session_state.trips
        options=['➕ Nouveau voyage']+[f"{i+1}. {x.get('name','Sans nom')}" for i,x in enumerate(trips)]
        selected=st.selectbox('Choisir une fiche',range(len(options)),format_func=lambda i:options[i])
        old={} if selected==0 else trips[selected-1]
        with st.form('edit_trip'):
            name=st.text_input('Destination',value=old.get('name',''))
            country=st.text_input('Pays',value=old.get('country',''))
            kind=st.selectbox('Statut',['past','future','wish'],index={'past':0,'scheduled':1,'wish':2}[original_status(old)],format_func=lambda x:{'past':'Effectué','future':'À venir','wish':'Envie'}[x])
            start=st.text_input('Date de début (AAAA-MM-JJ ou texte)',value=old.get('start',''))
            end=st.text_input('Date de fin',value=old.get('end',''))
            notes=st.text_area('Notes',value=old.get('notes',''))
            a,b=st.columns(2)
            lat=a.text_input('Latitude (facultatif)',value='' if old.get('lat') is None else str(old['lat']))
            lon=b.text_input('Longitude (facultatif)',value='' if old.get('lon') is None else str(old['lon']))
            save=st.form_submit_button('💾 Enregistrer')
        if save:
            if not name.strip(): st.error('Indiquez une destination.')
            else:
                try:
                    item=dict(old,id=old.get('id') or str(uuid.uuid4()),name=name.strip(),country=country.strip() or country_for(name),kind=kind,start=start,end=end,notes=notes,lat=float(lat.replace(',','.')) if lat.strip() else None,lon=float(lon.replace(',','.')) if lon.strip() else None)
                    upsert_trips([item])
                    if selected==0: trips.append(item)
                    else: trips[selected-1]=item
                    st.success('Fiche enregistrée dans Supabase.');st.rerun()
                except ValueError: st.error('Latitude ou longitude invalide.')
        if selected and st.button('🗑️ Supprimer cette fiche'):
            delete_trip(trips[selected-1]['id'])
            trips.pop(selected-1);st.rerun()
if section == '🌦️ Météo':
    st.markdown('<div class="tp63-banner"><h2>🌦️ Météo des destinations</h2><p>Préparez votre séjour · 15 jours de prévisions</p></div>',unsafe_allow_html=True)
    with st.form('weather_search611'):
        city=st.text_input('Ville',value='Paris',key='weathercity')
        search=st.form_submit_button('Rechercher / actualiser',type='primary')
    if search or 'weather_query611' not in st.session_state:st.session_state.weather_query611=city
    try:
        options=weather_service().places(st.session_state.weather_query611)
        if not options:raise ValueError('Ville introuvable')
        place=st.selectbox('Destination',options,format_func=lambda p: f"{p['name']} · {p.get('admin1','')} · {p.get('country','')}")
        meteo=weather_service().forecast(place); daily=meteo['daily']; current=meteo.get('current',{})
        st.markdown(f'<div style="background:linear-gradient(120deg,#164b60,#478b9a);color:white;padding:26px;border-radius:20px"><h2>{safe(place["name"])} · {safe(place.get("country",""))}</h2><div style="font-size:48px;font-weight:700">{weather_symbol(current.get("weather_code"))} {v611.fmt(current.get("temperature_2m"),"°C")}</div><p>Ressenti {v611.fmt(current.get("apparent_temperature"),"°C")}</p></div>',unsafe_allow_html=True)
        a,b,c=st.columns(3)
        a.metric('Vent',v611.fmt(current.get('wind_speed_10m'),' km/h')); b.metric('Humidité',v611.fmt(current.get('relative_humidity_2m'),'%')); c.metric('Pluie aujourd’hui',v611.fmt((daily.get('precipitation_probability_max') or [None])[0],'%'))
        stamp=datetime.fromtimestamp(meteo['_fetched'],ZoneInfo('Europe/Paris')).strftime('%d/%m %H:%M')
        st.caption(meteo.get('_source','Open-Meteo')+' · dernière récupération '+stamp+' (heure de Paris) · cache 60 min')
        if meteo['_stale']:st.warning('Fournisseur temporairement indisponible : dernières données conservées, non actualisées.')
        cards=''
        def val(k,i):
            values=daily.get(k,[]);return values[i] if i<len(values) else None
        for i,ds in enumerate(daily['time']):
            d=date.fromisoformat(ds); icon=weather_symbol(val('weather_code',i));hi=v611.fmt(val('temperature_2m_max',i),'°');lo=v611.fmt(val('temperature_2m_min',i),'°');rain=v611.fmt(val('precipitation_probability_max',i),'%')
            cards+=f'<div class="tp-weather-day"><b>{d.strftime("%d/%m")}</b><div class="tp-wicon">{icon}</div><b>{hi} / {lo}</b><br><small>💧 {rain}</small></div>'
        st.markdown('<div class="tp-weather-grid">'+cards+'</div>',unsafe_allow_html=True)
        st.subheader('Tendance des températures')
        st.line_chart(pd.DataFrame({'Date':daily['time'],'Maximum':[val('temperature_2m_max',i) for i in range(len(daily['time']))],'Minimum':[val('temperature_2m_min',i) for i in range(len(daily['time']))]}).set_index('Date'))
        st.caption('Les prévisions à longue échéance sont moins fiables. Au-delà de 15 jours, aucune prévision quotidienne affichée.')
    except Exception:
        st.warning('Prévisions momentanément indisponibles. Le délai de réessai est géré automatiquement ; aucune donnée fictive affichée.')


def destination_key(value):
    """Clé de comparaison tolérante aux accents et ponctuations."""
    value=norm(value)
    value=re.sub(r"[^a-z0-9]+", " ", value)
    return ' '.join(value.split())

# Variantes courantes entre les libellés importés et le catalogue.
DESTINATION_ALIASES={
    'constanta':'constanta', 'constantza':'constanta',
    'dnipro':'dnipro', 'dnepropetrovsk':'dnipro', 'dnipropetrovsk':'dnipro',
    'prague':'praha', 'praha':'praha',
    'vienna':'vienne', 'wien':'vienne', 'vienne':'vienne',
    'brussels':'bruxelles', 'brussel':'bruxelles', 'bruxelles':'bruxelles',
    'london':'londres', 'londres':'londres',
    'florence':'firenze', 'firenze':'firenze',
    'venise':'venezia', 'venezia':'venezia',
    'rome':'roma', 'roma':'roma',
    'munich':'munchen', 'muenchen':'munchen', 'munchen':'munchen',
    'cologne':'koln', 'koeln':'koln', 'koln':'koln',
    'brighton and hove':'brighton',
    'cesky krumlov':'cesky krumlov',
}

DESTINATION_ALIASES.update(v62.ALIASES)
DESTINATION_ALIASES.update(v63.ALIASES)

def destination_alias(value):
    key=destination_key(value)
    return DESTINATION_ALIASES.get(key,key)

def destination_already_saved(city, trips, country=None):
    """Exclut les villes enregistrées, y compris dans les trajets multi-villes."""
    target=destination_alias(city)
    if not target: return False
    for trip in trips:
        name=str(trip.get('name',''))
        if country and trip.get('country') and norm(trip['country']) != norm(country) and len(split_destinations(name)) == 1: continue
        # Le nom complet couvre les voyages libellés « Ville (pays) ».
        candidates=[name,*split_destinations(name)]
        for candidate in candidates:
            key=destination_alias(candidate)
            if key==target: return True
            # Mot ou groupe de mots complet : évite Paris dans Parisot.
            if re.search(r'(?<![a-z0-9])'+re.escape(target)+r'(?![a-z0-9])',key):
                return True
            # Pour les alias, détecter aussi les variantes intégrées dans le titre.
            for variant,canonical in DESTINATION_ALIASES.items():
                if canonical==target and re.search(r'(?<![a-z0-9])'+re.escape(variant)+r'(?![a-z0-9])',key):
                    return True
    return False

SEASON_BY_COUNTRY = {
    'Norvège': ['❄️ Hiver', '☀️ Été'], 'Islande': ['❄️ Hiver', '☀️ Été'],
    'Finlande': ['❄️ Hiver', '☀️ Été'], 'Suède': ['❄️ Hiver', '☀️ Été'],
    'Autriche': ['❄️ Hiver', '🌸 Printemps', '🍂 Automne'], 'Suisse': ['❄️ Hiver', '☀️ Été', '🍂 Automne'],
    'Espagne': ['❄️ Hiver', '🌸 Printemps', '🍂 Automne'], 'Portugal': ['🌸 Printemps', '☀️ Été', '🍂 Automne'],
    'Italie': ['🌸 Printemps', '🍂 Automne'], 'Grèce': ['🌸 Printemps', '☀️ Été', '🍂 Automne'],
    'Croatie': ['🌸 Printemps', '☀️ Été', '🍂 Automne'], 'Malte': ['❄️ Hiver', '🌸 Printemps', '🍂 Automne'],
    'Chypre': ['❄️ Hiver', '🌸 Printemps', '🍂 Automne'], 'Royaume-Uni': ['🌸 Printemps', '☀️ Été'],
    'Irlande': ['🌸 Printemps', '☀️ Été'], 'Pays-Bas': ['🌸 Printemps', '☀️ Été'],
    'Belgique': ['🌸 Printemps', '🍂 Automne'], 'Allemagne': ['🌸 Printemps', '🍂 Automne', '❄️ Hiver'],
    'République tchèque': ['🌸 Printemps', '🍂 Automne', '❄️ Hiver'], 'Pologne': ['🌸 Printemps', '☀️ Été', '🍂 Automne'],
    'Hongrie': ['🌸 Printemps', '🍂 Automne'], 'Danemark': ['🌸 Printemps', '☀️ Été'],
    'Estonie': ['☀️ Été', '❄️ Hiver'], 'Lettonie': ['☀️ Été'], 'Lituanie': ['☀️ Été'],
    'Slovénie': ['🌸 Printemps', '☀️ Été', '🍂 Automne'], 'Monténégro': ['🌸 Printemps', '☀️ Été', '🍂 Automne'],
    'Roumanie': ['🌸 Printemps', '🍂 Automne'], 'Bulgarie': ['🌸 Printemps', '☀️ Été', '🍂 Automne'],
}
@st.cache_data(ttl=86400, show_spinner=False)
def cached_locations610(city,country):
    return v610.locations(city,country)

@st.cache_data(ttl=86400, show_spinner=False)
def cached_idea_photo(city, country):
    return v613.enrich(city, country, str(st.secrets.get('PEXELS_API_KEY','')))

def travel_banner(title, subtitle):
    st.markdown(f'<div class="tp63-banner"><h2>{safe(title)}</h2><p>{safe(subtitle)}</p></div>',unsafe_allow_html=True)

@st.cache_resource(ttl=86400, show_spinner=False)
def public_feed66():
    return v66.Feed(v66.download(v66.GTFS))

@st.cache_data(ttl=86400, show_spinner=False)
def public_catalogue66(name):
    return v66.catalogue(name)

if section == '🚉 Mobilité & gares':
    mobility_view=st.radio('Service',['Comparateur de transports','Départs & arrivées en gare'],horizontal=True,key='mobility_view610')

if section == '🚉 Mobilité & gares' and mobility_view=='Comparateur de transports':
    st.title('Voyager en train, bus ou covoiturage')
    for k,default in [('tp_origin','Paris'),('tp_transport_dest',st.session_state.get('tp_destination',''))]:
        if k not in st.session_state: st.session_state[k]=st.session_state.get('persist_'+k,default)
    with st.form('tp63_transport'):
        a,b,c,d=st.columns([2,2,1.4,1])
        origin=a.text_input('Départ',key='tp_origin')
        dest=b.text_input('Arrivée',key='tp_transport_dest')
        day=c.date_input('Aller',min_value=date.today())
        hour=d.time_input('Heure',value=datetime.strptime('10:00','%H:%M').time())
        a,b,c,d=st.columns([1.5,1,2,1.5])
        retour=a.date_input('Retour facultatif',value=None,min_value=day)
        adults=b.number_input('Voyageurs',1,9,1)
        mode=c.selectbox('Transport',['Tous','Train','Bus','Covoiturage'])
        d.write('')
        submitted=d.form_submit_button('Rechercher',type='primary',use_container_width=True)
    if submitted and origin.strip() and dest.strip():
        st.session_state.update(persist_tp_origin=origin,persist_tp_transport_dest=dest)
        legs=[(origin,dest,day,'Aller')]+([(dest,origin,retour,'Retour')] if retour else [])
        results=[]
        with st.spinner('Interrogation des sources configurées…'):
            for o,d,dt,label in legs:
                jobs={}; token=st.secrets.get('SNCF_API_KEY',''); endpoint=st.secrets.get('TRANSPORT_API_URL','')
                if mode in ('Tous','Train') and not token: jobs['GTFS public (directs)']=lambda: public_feed66().search(o,d,dt,hour)
                if token and mode in ('Tous','Train'): jobs['SNCF horaires']=lambda: v63.sncf(o,d,dt,hour,token)
                if endpoint: jobs['Agrégateur partenaire']=lambda: v63.partner(endpoint,st.secrets.get('TRANSPORT_API_TOKEN',''),dict(origin=o,destination=d,date=str(dt),time=str(hour),adults=adults,mode=mode))
                rows,status=v63.aggregate(jobs)
                results.append((label,v63.clean_offers(rows),status))
        st.session_state.tp63_results=(results,datetime.now().isoformat(timespec='minutes'),origin,dest,str(day),mode)
    if 'tp63_results' in st.session_state:
        results,stamp,o,d,dt,requested_mode=st.session_state.tp63_results
        st.caption(f'Recherche : {o} → {d} · {dt} · {requested_mode} · Actualisation {stamp}')
        sort=st.selectbox('Trier par',['Prix','Durée','Départ'])
        for label,rows,status in results:
            st.subheader(label)
            if not rows: st.info('Aucune offre récupérée. Cela ne signifie pas que les trains ou bus sont complets.')
            for x in sorted(rows,key=lambda x: (x['price'] is None,x['price'] or 0) if sort=='Prix' else x['duration'] if sort=='Durée' else str(x['departure'])):
                with st.container(border=True):
                    st.markdown(v613.transport_card(x),unsafe_allow_html=True)
                    if str(x.get('url','')).startswith('https://'): st.link_button('Réserver / vérifier',x['url'])
            for name,state in status.items(): st.caption(name+' : '+state)
            if not status: st.info('Horaires et offres non accessibles : aucun accès fournisseur actif.')
    with st.expander('Accès de secours aux transporteurs'):
        for name,url in v62.transport_links(origin,dest,day,hour,adults).items(): st.link_button(name,url)

if section == '🚉 Mobilité & gares' and mobility_view=='Départs & arrivées en gare':
    travel_banner('Horaires en gare','Retrouvez les trains au départ ou à l’arrivée de votre gare.')
    try:
        catalogue=public_catalogue66('gares-de-voyageurs')
    except Exception as e:
        catalogue=[]; st.warning('Catalogue des gares momentanément indisponible.')
    q=st.text_input('Rechercher une ville ou une gare',value='Cannes',key='tp67_query')
    choices=v67.candidates(catalogue,q)[:100] if q.strip() else []
    if choices:
        station=st.selectbox('Votre gare',choices,format_func=lambda r:r['nom'],key='tp67_station')
        a,b=st.columns(2)
        day=a.date_input('Date',min_value=date.today(),key='tp67_day')
        hour=b.time_input('À partir de',key='tp67_hour')
        mode=st.radio('Circulations',['Départs','Arrivées'],horizontal=True,key='tp67_mode',label_visibility='collapsed')
        signature=(str(station.get('id',station['nom'])),str(day),str(hour),mode)
        if st.button('Rechercher les trains',type='primary',use_container_width=True):
            try:
                with st.spinner('Recherche des circulations…'):
                    st.session_state.tp67_board=(signature,v67.board(public_feed66(),station,day,hour,mode))
            except Exception as e:
                st.session_state.pop('tp67_board',None); st.warning('Horaires indisponibles : '+str(e))
        st.subheader('Gare de '+station['nom'])
        saved=st.session_state.get('tp67_board')
        if saved and saved[0]==signature:
            st.markdown(f'<div class="tp67-board-title">{safe(mode)} · {day:%d/%m/%Y}</div>',unsafe_allow_html=True)
            for r in saved[1]:
                st.markdown(f'<div class="tp67-train"><div class="tp67-time">{r["time"]:%H:%M}</div><div class="tp67-dest"><strong>{safe(r["head"])}</strong><small>{safe(r.get("kind","Train"))}{(" · n° "+safe(r["number"])) if r["number"] else ""}</small></div></div>',unsafe_allow_html=True)
                with st.expander('Détail du trajet'+(' · '+str(r['number']) if r['number'] else '')):
                    st.caption('Arrivée / Départ · Gare desservie')
                    st.markdown(v610.timeline(r.get('calls',[]),r.get('current_index',-1)),unsafe_allow_html=True)
            if not saved[1]: st.info('Aucune circulation trouvée dans le flux pour cette sélection.')
            st.caption('Horaires théoriques SNCF · Temps réel non raccordé · Voies non renseignées')
        try:
            codes={v66.uic(x) for x in re.findall(r'\d{8,10}',str(station.get('codes_uic','')))}
            rows=[r for r in public_catalogue66('horaires-des-gares1') if v66.uic(r['uic']) in codes]
            with st.expander('Horaires d’ouverture de la gare'):
                if rows:
                    order=['Lundi','Mardi','Mercredi','Jeudi','Vendredi','Samedi','Dimanche']
                    for r in sorted(rows,key=lambda r:order.index(r['jour']) if r['jour'] in order else 7):
                        st.write(f"**{r['jour']}** · {r.get('horaire_normal') or 'Non renseigné'} · Férié : {r.get('horaire_ferie') or 'Non renseigné'}")
                else: st.caption('Horaires non renseignés.')
        except Exception: st.caption('Horaires d’ouverture momentanément indisponibles.')
    elif q.strip(): st.info('Aucune gare correspondante dans le catalogue disponible.')

if section == '🏨 Hôtels':
    st.title('Trouvez votre prochain séjour')
    st.caption('Comparez les hébergements et préparez votre budget')
    h1,h2,h3,h4,h5=st.columns([2.5,1.3,1.3,0.8,0.8])
    city=h1.text_input('Destination',value=st.session_state.get('tp_destination',''),key='tp_hotel_dest')
    hotel_country=""
    if city.strip():
        try:
            options=cached_locations610(city,hotel_country)
            if options:
                selected_geo=st.selectbox('Destination identifiée',options,format_func=lambda p: f"{p['name']} · {p.get('admin1','')} · {p.get('country','')}")
                hotel_country=selected_geo.get('country',hotel_country)
            else: selected_geo=None
        except Exception: selected_geo=None
    else: selected_geo=None
    start=h2.date_input('Arrivée',value=date.today(),min_value=date.today())
    end=h3.date_input('Départ',value=start+timedelta(days=1),min_value=start+timedelta(days=1))
    adults=h4.number_input('Adultes',1,20,1); rooms=h5.number_input('Chambres',1,10,1)
    nights=(end-start).days
    with st.expander('Budget prévisionnel'):
        budget=st.number_input('Budget par chambre et par nuit (€)',0,10000,100)
        transport=st.number_input('Budget transport total (€)',0,100000,0)
        extras=st.number_input('Restauration et activités (€)',0,100000,0)
        st.metric('Budget estimatif du séjour',f'{nights*rooms*budget+transport+extras} €')
    token=st.secrets.get('BOOKING_API_KEY','')
    affiliate=st.secrets.get('BOOKING_AFFILIATE_ID','')
    if token and affiliate:
        booking_city=city.strip()+' / '+hotel_country.strip()
        sandbox=bool(st.secrets.get('BOOKING_SANDBOX',False))
        if sandbox: st.warning('Booking.com : environnement de test, offres non commerciales.')
        sig=(booking_city,str(start),str(end),adults,rooms,sandbox)
        if st.button('Rechercher sur Booking.com',type='primary'):
            st.session_state.pop('booking68',None)
            try:
                geo=selected_geo or v610.geocode(city,hotel_country)
                if not geo: raise ValueError("Destination non identifiée")
                base=v68.criteria(0,start,end,adults,rooms)
                base.pop("city")
                base=v69.booking_coordinates(base,geo)
                result=v68.booking('accommodations/search',base,token,affiliate,sandbox)
                st.session_state.booking68=(sig,base,result.get('data',[]))
            except Exception as e: st.warning(str(e) if isinstance(e,ValueError) else 'Connexion Booking.com indisponible.')
        saved=st.session_state.get('booking68')
        if saved and saved[0]==sig:
            base,results=saved[1:]
            for item in results:
                ident=item.get('id'); price=item.get('price') or {}
                with st.container(border=True):
                    st.write('Hébergement Booking.com · '+str(ident))
                    st.write('Prix total : '+str(price.get('total','Non renseigné'))+' '+str(price.get('currency','')))
                    if st.button('Vérifier les chambres',key='booking68_'+str(ident)):
                        try: st.session_state['booking68_detail_'+str(ident)]=(sig,v68.booking('accommodations/availability',v68.availability_payload(base,[ident]),token,affiliate,sandbox).get('data',[]))
                        except Exception: st.warning('Disponibilité non vérifiée.')
                    detail=st.session_state.get('booking68_detail_'+str(ident))
                    if detail and detail[0]==sig:
                        for entry in detail[1]:
                            for product in entry.get('products',[]):
                                st.write('Chambre : '+str(product.get('room','Non renseignée')))
                                st.write('Prix : '+str(product.get('price',{}).get('total','Non renseigné')))
                    url=item.get('url','')
                    if not sandbox and isinstance(url,str) and url.startswith('https://'): st.link_button('Réserver sur Booking.com',url)
    if st.button('Rechercher les hébergements',type='primary') and city.strip() and nights>0:
        endpoint=st.secrets.get('HOTEL_API_URL',''); jobs={}
        if endpoint: jobs['Partenaire hébergement']=lambda: v63.partner(endpoint,st.secrets.get('HOTEL_API_TOKEN',''),dict(city=city,checkin=str(start),checkout=str(end),adults=adults,rooms=rooms))
        with st.spinner('Recherche…'): rows,status=v63.aggregate(jobs)
        try:
            geo=selected_geo or v610.geocode(city,hotel_country)
            st.session_state.hotel_geo65=v613.nearby(geo['latitude'],geo['longitude'],hotel=True) if geo else []
            st.session_state.hotel_geo_error65='' if geo else 'Ville et pays non identifiés.'
        except Exception:
            st.session_state.hotel_geo65=[]; st.session_state.hotel_geo_error65='Annuaire géographique temporairement indisponible.'
        st.session_state.hotel_search_signature=(adults,rooms,hotel_country)
        st.session_state.tp63_hotels=(v63.clean_offers(rows,True),status,city,str(start),str(end))
    if 'tp63_hotels' in st.session_state and st.session_state.tp63_hotels[2:]==(city,str(start),str(end)) and st.session_state.get('hotel_search_signature')==(adults,rooms,hotel_country):
        rows,status,c,ds,de=st.session_state.tp63_hotels; st.caption(f'{c} · {ds} → {de}')
        if not rows: st.info('Aucun hébergement récupéré ; disponibilité inconnue.')
        max_price=st.number_input('Prix maximum affiché (€ ; 0 = sans limite)',0,100000,0)
        for x in sorted((x for x in rows if not max_price or x['price'] is None or x['price']<=max_price),key=lambda x:(x['price'] is None,x['price'] or 0)):
            with st.container(border=True):
                a,b=st.columns([1,3]);
                if str(x.get('photo','')).startswith('https://'): a.image(x['photo'])
                b.subheader(str(x['name'])); b.caption(str(x['provider']))
                if x.get('rating') is not None: b.write('Note : '+str(x['rating']))
                b.write('Prix inconnu' if x['price'] is None else f"{x['price']:.2f} € · {x.get('price_basis','Base tarifaire non précisée')}")
                b.caption(str(x.get('availability','Non vérifiée')))
                if str(x.get('url','')).startswith('https://'): b.link_button('Réserver / vérifier',x['url'])
        for name,state in status.items(): st.caption(name+' : '+state)
        if not status: st.info('Tarifs et disponibilités non accessibles : accès commercial non configuré.')
        if st.session_state.get('hotel_geo65'):
            st.subheader('Hébergements référencés autour de la ville')
            st.caption('Annuaire OpenStreetMap — aucune disponibilité ni aucun tarif vérifiés.')
            hotels_geo=st.session_state.hotel_geo65
            map_h=folium.Map(location=[sum(h['lat'] for h in hotels_geo)/len(hotels_geo),sum(h['lon'] for h in hotels_geo)/len(hotels_geo)],zoom_start=13)
            for h in hotels_geo:
                folium.Marker([h['lat'],h['lon']],tooltip=html.escape(h['name'])).add_to(map_h)
            left,right=st.columns([3,2])
            with right: components.html(map_h._repr_html_(),height=450)
            for h in hotels_geo:
                with left.container(border=True):
                    st.markdown('**'+h['name']+'**'); st.caption(f"{h['distance']:.1f} km du centre · {h['kind']}")
                    st.caption('Tarif et disponibilité non vérifiés')
                    st.link_button('Localiser',h['url'])
        elif st.session_state.get('hotel_geo_error65'): st.caption(st.session_state.hotel_geo_error65)
    if city.strip() and nights>0:
        with st.expander('Accès de secours'): st.link_button('Booking.com',v62.booking_link(', '.join(filter(None,[city,hotel_country])),start,end,adults,rooms))

if section == '💡 Idées':
    st.title('🌍 Explorer le monde')
    st.caption('Destinations inédites filtrées sans aucun doublon avec tes voyages passés, prévus ou envies, classées par saison idéale.')
    catalog = read_json(ROOT / 'data' / 'europe-cities.json', {})
    st.caption('Saisons indicatives issues du catalogue local, non des prévisions météo.')
    local_ideas = read_json(ROOT/'data'/'places-local.json', {})
    visited_countries = Counter(
        country_for(part, t.get('country', ''))
        for t in all_trips
        for part in split_destinations(t.get('name', ''))
        if original_status(t) == 'past'
    )
    available = [
        (country, city)
        for country, cities in catalog.items()
        for city in cities
        if not destination_already_saved(city, all_trips, country) and country_for(city, country) == country
    ]
    available = list({(country, destination_alias(city)): (country, city) for country, city in available}.values())
    countries_with_trips = {c for c in visited_countries if c}

    col_f1, col_f2 = st.columns(2)
    with col_f1:
        choices = ['🎲 Toutes les destinations inédites', '🌍 Pays déjà visités', '🆕 Nouveaux pays jamais visités'] + sorted(catalog)
        selection = st.selectbox('Pays', choices, key='ideacountry')
    with col_f2:
        season_choices = ['🗓️ Toutes les saisons', '❄️ Hiver', '🌸 Printemps', '☀️ Été', '🍂 Automne']
        selected_season = st.selectbox('Saison recommandée', season_choices, key='ideaseason')

    if selection == choices[1]:
        pool = [(c, city) for c, city in available if c in countries_with_trips]
    elif selection == choices[2]:
        pool = [(c, city) for c, city in available if c not in countries_with_trips]
    elif selection == choices[0]:
        pool = available
    else:
        pool = [(c, city) for c, city in available if c == selection]


    if selected_season != '🗓️ Toutes les saisons':
        pool = [
            (c, city) for c, city in pool
            if selected_season in SEASON_BY_COUNTRY.get(c, ['🌸 Printemps', '☀️ Été', '🍂 Automne'])
        ]

    if 'idea_shuffle_seed' not in st.session_state:
        st.session_state.idea_shuffle_seed = random.randrange(1, 10**9)
    if st.button('🎲 Mélanger les suggestions', key='shuffle_ideas'):
        st.session_state.idea_shuffle_seed = random.randrange(1, 10**9)

    rng = random.Random(st.session_state.idea_shuffle_seed)
    rng.shuffle(pool)
    by_country = {}
    for c, city in pool:
        by_country.setdefault(c, []).append((c, city))
    country_order = list(by_country)
    rng.shuffle(country_order)
    suggestions = []
    limit=st.selectbox('Suggestions par page',[9,18,36],index=0)
    while any(by_country.values()) and len(suggestions) < limit:
        for c in country_order:
            if by_country[c] and len(suggestions) < limit:
                suggestions.append(by_country[c].pop())

    st.write(f'**{len(pool)} destinations inédites possibles** · {len(suggestions)} suggestions affichées')
    for offset in range(0, len(suggestions), 3):
        cols = st.columns(3)
        for col, (country, cityname) in zip(cols, suggestions[offset:offset + 3]):
            with col:
                enriched = cached_idea_photo(cityname, country)
                photo_info = enriched['photo']
                photo = photo_info[0] if photo_info else ''
                picture = (
                    f'<img src="{safe(photo)}" alt="Vue de {safe(cityname)}" class="tp-city-photo">'
                    if photo else '<div class="tp-city-placeholder">Photo indisponible</div>'
                )
                seasons_str = ' · '.join(SEASON_BY_COUNTRY.get(country, ['🌸 Printemps', '☀️ Été']))
                st.markdown(
                    f'<div class="tp-idea tp-idea-photo">{picture}'
                    f'<div class="tp-idea-content"><b>{flag_html(country)} &nbsp; {safe(cityname)}</b>'
                    f'<p>{safe(country)} · <small>{seasons_str}</small></p></div></div>',
                    unsafe_allow_html=True
                )
                if photo_info: st.caption(f'Photo : {photo_info[2]} · [Source et licence]({photo_info[1]})')
                with st.expander('Lieux à visiter'):
                    recommendations = v62.places(cityname, country, local_ideas)
                    for place in recommendations:
                        st.markdown(f'- [{place}](https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(place+" "+cityname+" "+country)})')
                    seen={v62.key(x) for x in recommendations}
                    for place in enriched['places']:
                        if len(seen)>=8: break
                        if v62.key(place['name']) in seen: continue
                        seen.add(v62.key(place['name']))
                        st.markdown(f"- [{place['name']}]({place['url']}) · {place['distance']:.1f} km du centre")
                    if enriched['places']: st.caption('© contributeurs OpenStreetMap · rayon 8 km')
                    if len(seen)<4: st.caption('Données touristiques partielles.')
                if st.button('♡ Ajouter à mes envies', key='idea_' + country + '_' + cityname):
                    item = {
                        'id': str(uuid.uuid4()), 'name': cityname, 'country': country,
                        'kind': 'wish', 'start': '', 'end': '',
                        'notes': f'Idée de destination ({seasons_str})', 'lat': None, 'lon': None
                    }
                    upsert_trips([item])
                    st.session_state.trips.append(item)
                    st.rerun()

CATALOGUE_VISITES_V65 = {
    "Allemagne": {
        "Berlin": {
            "gare": {
                "nom": "Berlin Hauptbahnhof",
                "adresse": "Europaplatz 1, 10557 Berlin, Allemagne",
                "coords": [
                    52.5251,
                    13.3694
                ]
            },
            "lieux": [
                {
                    "nom": "Porte de Brandebourg",
                    "adresse": "Pariser Platz, 10117 Berlin, Allemagne",
                    "coords": [
                        52.5163,
                        13.3777
                    ],
                    "duree_visite_min": 30,
                    "categorie": "Monument"
                },
                {
                    "nom": "Palais du Reichstag",
                    "adresse": "Platz der Republik 1, 11011 Berlin, Allemagne",
                    "coords": [
                        52.5186,
                        13.3761
                    ],
                    "duree_visite_min": 35,
                    "categorie": "Institution"
                },
                {
                    "nom": "Mémorial de l'Holocauste",
                    "adresse": "Cora-Berliner-Straße 1, 10117 Berlin, Allemagne",
                    "coords": [
                        52.5139,
                        13.3787
                    ],
                    "duree_visite_min": 30,
                    "categorie": "Mémorial"
                },
                {
                    "nom": "Checkpoint Charlie",
                    "adresse": "Friedrichstraße 43-45, 10117 Berlin, Allemagne",
                    "coords": [
                        52.5074,
                        13.3904
                    ],
                    "duree_visite_min": 25,
                    "categorie": "Histoire"
                },
                {
                    "nom": "Gendarmenmarkt",
                    "adresse": "Gendarmenmarkt, 10117 Berlin, Allemagne",
                    "coords": [
                        52.5136,
                        13.3927
                    ],
                    "duree_visite_min": 25,
                    "categorie": "Place"
                },
                {
                    "nom": "Île aux Musées",
                    "adresse": "Bodestraße 1-3, 10178 Berlin, Allemagne",
                    "coords": [
                        52.5212,
                        13.3969
                    ],
                    "duree_visite_min": 45,
                    "categorie": "Musée"
                },
                {
                    "nom": "Cathédrale de Berlin (Berliner Dom)",
                    "adresse": "Am Lustgarten, 10178 Berlin, Allemagne",
                    "coords": [
                        52.519,
                        13.4011
                    ],
                    "duree_visite_min": 30,
                    "categorie": "Patrimoine"
                },
                {
                    "nom": "Alexanderplatz & Tour TV",
                    "adresse": "Panoramastraße 1A, 10178 Berlin, Allemagne",
                    "coords": [
                        52.5208,
                        13.4094
                    ],
                    "duree_visite_min": 30,
                    "categorie": "Panorama"
                }
            ]
        },
        "Munich": {
            "gare": {
                "nom": "München Hauptbahnhof",
                "adresse": "Bayerstraße 10A, 80335 München, Allemagne",
                "coords": [
                    48.1402,
                    11.5583
                ]
            },
            "lieux": [
                {
                    "nom": "Karlsplatz (Stachus)",
                    "adresse": "Karlsplatz, 80335 München, Allemagne",
                    "coords": [
                        48.1392,
                        11.5656
                    ],
                    "duree_visite_min": 20,
                    "categorie": "Place"
                },
                {
                    "nom": "Frauenkirche",
                    "adresse": "Frauenplatz 12, 80331 München, Allemagne",
                    "coords": [
                        48.1386,
                        11.5736
                    ],
                    "duree_visite_min": 25,
                    "categorie": "Patrimoine"
                },
                {
                    "nom": "Marienplatz & Nouvel Hôtel de Ville",
                    "adresse": "Marienplatz 8, 80331 München, Allemagne",
                    "coords": [
                        48.1374,
                        11.5755
                    ],
                    "duree_visite_min": 30,
                    "categorie": "Monument"
                },
                {
                    "nom": "Viktualienmarkt",
                    "adresse": "Viktualienmarkt 3, 80331 München, Allemagne",
                    "coords": [
                        48.1351,
                        11.5766
                    ],
                    "duree_visite_min": 30,
                    "categorie": "Marché"
                },
                {
                    "nom": "Résidence de Munich",
                    "adresse": "Residenzstraße 1, 80333 München, Allemagne",
                    "coords": [
                        48.1411,
                        11.5784
                    ],
                    "duree_visite_min": 40,
                    "categorie": "Palais"
                },
                {
                    "nom": "Odeonsplatz",
                    "adresse": "Odeonsplatz, 80539 München, Allemagne",
                    "coords": [
                        48.1426,
                        11.5775
                    ],
                    "duree_visite_min": 20,
                    "categorie": "Place"
                },
                {
                    "nom": "Hofgarten",
                    "adresse": "Hofgartenstraße, 80538 München, Allemagne",
                    "coords": [
                        48.1429,
                        11.5806
                    ],
                    "duree_visite_min": 25,
                    "categorie": "Jardin"
                },
                {
                    "nom": "Deutsches Museum",
                    "adresse": "Museumsinsel 1, 80538 München, Allemagne",
                    "coords": [
                        48.1298,
                        11.5835
                    ],
                    "duree_visite_min": 45,
                    "categorie": "Musée"
                }
            ]
        }
    },
    "France": {
        "Paris": {
            "gare": {
                "nom": "Gare de Lyon",
                "adresse": "Place Louis-Armand, 75012 Paris, France",
                "coords": [
                    48.8443,
                    2.3735
                ]
            },
            "lieux": [
                {
                    "nom": "Jardin du Luxembourg",
                    "adresse": "Rue de Médicis, 75006 Paris, France",
                    "coords": [
                        48.8462,
                        2.3372
                    ],
                    "duree_visite_min": 35,
                    "categorie": "Jardin"
                },
                {
                    "nom": "Panthéon",
                    "adresse": "Place du Panthéon, 75005 Paris, France",
                    "coords": [
                        48.8462,
                        2.3464
                    ],
                    "duree_visite_min": 35,
                    "categorie": "Monument"
                },
                {
                    "nom": "Cathédrale Notre-Dame de Paris",
                    "adresse": "6 Parvis Notre-Dame - Pl. Jean-Paul II, 75004 Paris, France",
                    "coords": [
                        48.853,
                        2.3499
                    ],
                    "duree_visite_min": 30,
                    "categorie": "Patrimoine"
                },
                {
                    "nom": "Sainte-Chapelle",
                    "adresse": "10 Bd du Palais, 75001 Paris, France",
                    "coords": [
                        48.8554,
                        2.345
                    ],
                    "duree_visite_min": 35,
                    "categorie": "Patrimoine"
                },
                {
                    "nom": "Musée du Louvre",
                    "adresse": "Rue de Rivoli, 75001 Paris, France",
                    "coords": [
                        48.8606,
                        2.3376
                    ],
                    "duree_visite_min": 50,
                    "categorie": "Musée"
                },
                {
                    "nom": "Jardin des Tuileries",
                    "adresse": "Place de la Concorde, 75001 Paris, France",
                    "coords": [
                        48.8635,
                        2.3275
                    ],
                    "duree_visite_min": 25,
                    "categorie": "Jardin"
                },
                {
                    "nom": "Place de la Concorde",
                    "adresse": "Place de la Concorde, 75008 Paris, France",
                    "coords": [
                        48.8656,
                        2.3212
                    ],
                    "duree_visite_min": 20,
                    "categorie": "Place"
                },
                {
                    "nom": "Tour Eiffel",
                    "adresse": "Av. Gustave Eiffel, 75007 Paris, France",
                    "coords": [
                        48.8584,
                        2.2945
                    ],
                    "duree_visite_min": 40,
                    "categorie": "Monument"
                }
            ]
        },
        "Lyon": {
            "gare": {
                "nom": "Lyon Part-Dieu",
                "adresse": "Place Charles Béraudier, 69003 Lyon, France",
                "coords": [
                    45.7606,
                    4.8594
                ]
            },
            "lieux": [
                {
                    "nom": "Halles de Lyon Paul Bocuse",
                    "adresse": "102 Cours Lafayette, 69003 Lyon, France",
                    "coords": [
                        45.7634,
                        4.8529
                    ],
                    "duree_visite_min": 30,
                    "categorie": "Gastronomie"
                },
                {
                    "nom": "Place Bellecour",
                    "adresse": "Place Bellecour, 69002 Lyon, France",
                    "coords": [
                        45.7578,
                        4.832
                    ],
                    "duree_visite_min": 25,
                    "categorie": "Place"
                },
                {
                    "nom": "Vieux Lyon (Cathédrale Saint-Jean)",
                    "adresse": "Place Saint-Jean, 69005 Lyon, France",
                    "coords": [
                        45.7606,
                        4.8275
                    ],
                    "duree_visite_min": 35,
                    "categorie": "Patrimoine"
                },
                {
                    "nom": "Basilique Notre-Dame de Fourvière",
                    "adresse": "8 Place de Fourvière, 69005 Lyon, France",
                    "coords": [
                        45.7623,
                        4.8226
                    ],
                    "duree_visite_min": 35,
                    "categorie": "Panorama"
                },
                {
                    "nom": "Théâtres Romains de Fourvière",
                    "adresse": "6 Rue de l'Antiquaille, 69005 Lyon, France",
                    "coords": [
                        45.7596,
                        4.8199
                    ],
                    "duree_visite_min": 30,
                    "categorie": "Histoire"
                },
                {
                    "nom": "Place des Terreaux & Hôtel de Ville",
                    "adresse": "Place des Terreaux, 69001 Lyon, France",
                    "coords": [
                        45.7675,
                        4.8336
                    ],
                    "duree_visite_min": 25,
                    "categorie": "Monument"
                },
                {
                    "nom": "Musée des Beaux-Arts de Lyon",
                    "adresse": "20 Place des Terreaux, 69001 Lyon, France",
                    "coords": [
                        45.7673,
                        4.8333
                    ],
                    "duree_visite_min": 40,
                    "categorie": "Musée"
                },
                {
                    "nom": "Parc de la Tête d'Or",
                    "adresse": "Place du Général Leclerc, 69006 Lyon, France",
                    "coords": [
                        45.7768,
                        4.8551
                    ],
                    "duree_visite_min": 35,
                    "categorie": "Jardin"
                }
            ]
        }
    },
    "Italie": {
        "Rome": {
            "gare": {
                "nom": "Roma Termini",
                "adresse": "Piazza dei Cinquecento, 00185 Roma RM, Italie",
                "coords": [
                    41.9009,
                    12.502
                ]
            },
            "lieux": [
                {
                    "nom": "Basilique Sainte-Marie-Majeure",
                    "adresse": "Piazza di Santa Maria Maggiore, 00185 Roma RM, Italie",
                    "coords": [
                        41.8976,
                        12.4985
                    ],
                    "duree_visite_min": 25,
                    "categorie": "Patrimoine"
                },
                {
                    "nom": "Colisée",
                    "adresse": "Piazza del Colosseo, 1, 00184 Roma RM, Italie",
                    "coords": [
                        41.8902,
                        12.4922
                    ],
                    "duree_visite_min": 45,
                    "categorie": "Monument"
                },
                {
                    "nom": "Forum Romain",
                    "adresse": "Via della Salara Vecchia, 5/6, 00186 Roma RM, Italie",
                    "coords": [
                        41.8925,
                        12.4853
                    ],
                    "duree_visite_min": 40,
                    "categorie": "Histoire"
                },
                {
                    "nom": "Fontaine de Trevi",
                    "adresse": "Piazza di Trevi, 00187 Roma RM, Italie",
                    "coords": [
                        41.9009,
                        12.4833
                    ],
                    "duree_visite_min": 25,
                    "categorie": "Monument"
                },
                {
                    "nom": "Panthéon de Rome",
                    "adresse": "Piazza della Rotonda, 00186 Roma RM, Italie",
                    "coords": [
                        41.8986,
                        12.4769
                    ],
                    "duree_visite_min": 30,
                    "categorie": "Monument"
                },
                {
                    "nom": "Piazza Navona",
                    "adresse": "Piazza Navona, 00186 Roma RM, Italie",
                    "coords": [
                        41.8992,
                        12.4731
                    ],
                    "duree_visite_min": 25,
                    "categorie": "Place"
                },
                {
                    "nom": "Château Saint-Ange",
                    "adresse": "Lungotevere Castello, 50, 00193 Roma RM, Italie",
                    "coords": [
                        41.9031,
                        12.4663
                    ],
                    "duree_visite_min": 35,
                    "categorie": "Monument"
                },
                {
                    "nom": "Place Saint-Pierre",
                    "adresse": "Piazza San Pietro, 00120 Città del Vaticano",
                    "coords": [
                        41.9022,
                        12.4573
                    ],
                    "duree_visite_min": 35,
                    "categorie": "Patrimoine"
                }
            ]
        }
    }
}

def _haversine_km_v65(coord1, coord2):
    lat1, lon1 = map(float, coord1)
    lat2, lon2 = map(float, coord2)
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(dlon / 2) ** 2
    )
    return 6371.0 * 2.0 * math.asin(min(1.0, math.sqrt(a)))

def _marche_minutes_v65(coord1, coord2, vitesse_kmh=4.5, facteur_urbain=1.3):
    dist_km = _haversine_km_v65(coord1, coord2) * facteur_urbain
    return max(3, round((dist_km / vitesse_kmh) * 60))

def construire_url_google_maps_v65(gare_adresse, etapes):
    """Génère une URL Google Maps en boucle : Gare -> Étapes -> Gare."""
    origin = urllib.parse.quote(gare_adresse)
    destination = origin
    if not etapes:
        return (
            "https://www.google.com/maps/dir/?api=1"
            f"&origin={origin}&destination={destination}&travelmode=walking"
        )
    waypoints = "|".join([urllib.parse.quote(lieu["adresse"]) for lieu in etapes])
    return (
        "https://www.google.com/maps/dir/?api=1"
        f"&origin={origin}&destination={destination}&waypoints={waypoints}&travelmode=walking"
    )

def construire_url_lieu_google_maps_v65(adresse):
    """Génère une URL Google Maps de recherche/itinéraire vers une adresse précise."""
    return f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(adresse)}"

def _obtenir_donnees_ville_v65(pays, ville, places_cache):
    pays_map = CATALOGUE_VISITES_V65.get(pays, {})
    if ville in pays_map:
        return pays_map[ville], True
    raw_places = places_cache.get(norm(ville), [])
    lieux_convertis = []
    for item in raw_places[:8]:
        if isinstance(item, dict) and item.get("lat") is not None and item.get("lon") is not None:
            tags = item.get("tags") or {}
            nom = tags.get("name") or item.get("name") or "Lieu à découvrir"
            categorie = (
                tags.get("tourism")
                or tags.get("historic")
                or tags.get("amenity")
                or "Visite"
            ).replace("_", " ").capitalize()
            lat_f, lon_f = float(item["lat"]), float(item["lon"])
            lieux_convertis.append({
                "nom": nom,
                "adresse": f"{nom}, {ville}, {pays}",
                "coords": (lat_f, lon_f),
                "duree_visite_min": 30,
                "categorie": categorie,
            })
    if not lieux_convertis:
        for p in cached_idea_photo(ville,pays)['places']:
            lieux_convertis.append(dict(nom=p['name'],adresse=f"{p['name']}, {ville}, {pays}",coords=(p['lat'],p['lon']),duree_visite_min=30,categorie=p.get('kind') or 'Visite'))
    gare_info = {
        "nom": f"Gare centrale de {ville}",
        "adresse": f"Gare centrale, {ville}, {pays}",
        "coords": None,
    }
    if pays=='France':
        try:
            matches=[r for r in public_catalogue66('gares-de-voyageurs') if v610.canonical(r.get('nom',''))==v610.canonical(ville)]
            if len(matches)==1:
                r=matches[0]; p=r['position_geographique']; gare_info=dict(nom=r['nom'],adresse=f"{r['nom']}, {ville}, {pays}",coords=(float(p['lat']),float(p['lon'])))
        except Exception: pass
    return {"gare": gare_info, "lieux": lieux_convertis}, False

def calculer_programme_v65(gare, lieux_bruts, temps_dispo_heures, max_lieux=8):
    """Sélectionne au maximum `max_lieux` lieux tenant dans le temps disponible aller-retour."""
    budget_min = temps_dispo_heures * 60
    lieux_candidats = lieux_bruts[:max_lieux]
    gare_coords = gare.get("coords")

    if not gare_coords:
        selection = []
        temps_cumule = 0
        for lieu in lieux_candidats:
            visite_min = lieu.get("duree_visite_min", 30)
            if temps_cumule + visite_min <= budget_min:
                item = dict(lieu)
                item["marche_depuis_prec_min"] = None
                item["distance_depuis_prec_km"] = None
                item["retour_gare_min"] = None
                item["url_maps"] = construire_url_lieu_google_maps_v65(lieu["adresse"])
                selection.append(item)
                temps_cumule += visite_min
            else:
                break
        return {
            "etapes": selection,
            "max_lieux": max_lieux,
            "marche_retour_final_min": 0,
            "distance_retour_final_km": 0.0,
            "duree_totale_min": temps_cumule,
            "duree_marche_totale_min": 0,
            "duree_visites_totale_min": sum(x.get("duree_visite_min", 30) for x in selection),
            "url_itineraire_complet": construire_url_google_maps_v65(gare["adresse"], selection),
            "gare_localisee": False,
        }

    selection = []
    temps_cumule = 0
    point_actuel = gare_coords

    for lieu in lieux_candidats:
        marche_etape = _marche_minutes_v65(point_actuel, lieu["coords"])
        visite_min = lieu.get("duree_visite_min", 30)
        retour_gare_si_arret = _marche_minutes_v65(lieu["coords"], gare_coords)

        cout_total_avec_retour = temps_cumule + marche_etape + visite_min + retour_gare_si_arret
        if cout_total_avec_retour <= budget_min:
            item = dict(lieu)
            item["marche_depuis_prec_min"] = marche_etape
            item["distance_depuis_prec_km"] = round(_haversine_km_v65(point_actuel, lieu["coords"]), 2)
            item["retour_gare_min"] = retour_gare_si_arret
            item["url_maps"] = construire_url_lieu_google_maps_v65(lieu["adresse"])
            selection.append(item)
            temps_cumule += marche_etape + visite_min
            point_actuel = lieu["coords"]
        else:
            break

    marche_retour_final = _marche_minutes_v65(point_actuel, gare_coords) if selection else 0
    distance_retour_final = round(_haversine_km_v65(point_actuel, gare_coords), 2) if selection else 0.0
    duree_totale_min = temps_cumule + marche_retour_final
    duree_marche_totale_min = sum(x["marche_depuis_prec_min"] for x in selection) + marche_retour_final
    duree_visites_totale_min = sum(x.get("duree_visite_min", 30) for x in selection)

    return {
        "etapes": selection,
        "max_lieux": max_lieux,
        "marche_retour_final_min": marche_retour_final,
        "distance_retour_final_km": distance_retour_final,
        "duree_totale_min": duree_totale_min,
        "duree_marche_totale_min": duree_marche_totale_min,
        "duree_visites_totale_min": duree_visites_totale_min,
        "url_itineraire_complet": construire_url_google_maps_v65(gare["adresse"], selection),
        "gare_localisee": True,
    }

if section == "🏛️ Visites":
    st.subheader("🏛️ Mon programme de visites")
    st.caption(
        "Prépare une journée culturelle avec au maximum 8 lieux, la durée estimée depuis la gare (aller-retour), "
        "les adresses exactes et un itinéraire Google Maps."
    )

    catalog_eu = read_json(ROOT / "data" / "europe-cities.json", {})
    places_cache = read_json(ROOT / "data" / "places-local.json", {})

    pays_options = list(dict.fromkeys(list(CATALOGUE_VISITES_V65.keys()) + sorted(catalog_eu.keys())))
    col_pays, col_ville, col_temps = st.columns([2, 2, 2])
    with col_pays:
        pays = st.selectbox("Pays / Destination", pays_options, key="visitcountry_v65")
    with col_ville:
        villes_corr = list(CATALOGUE_VISITES_V65.get(pays, {}).keys())
        villes_eu = catalog_eu.get(pays, [])
        villes_options = list(dict.fromkeys(villes_corr + villes_eu))
        ville = st.selectbox("Ville", villes_options, key="visitcity_v65")
    with col_temps:
        temps_dispo = st.slider("Temps disponible (heures)", min_value=1, max_value=10, value=4, step=1, key="visittime_v65")

    donnees_ville, est_catalogue_complet = _obtenir_donnees_ville_v65(pays, ville, places_cache)
    gare = donnees_ville["gare"]
    programme = calculer_programme_v65(gare, donnees_ville["lieux"], temps_dispo, max_lieux=8)

    if est_catalogue_complet:
        st.info(f"🚉 **Gare de départ & retour :** {gare['nom']} — *{gare['adresse']}*")
    elif programme["gare_localisee"]:
        st.info(f"🚉 **Point de départ & retour estimé :** {gare['nom']} (*{gare['adresse']}*)")
    else:
        st.warning(f"🚉 **Gare à confirmer :** {gare['nom']} — coordonnées détaillées non disponibles pour {ville}.")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Lieux inclus", f"{len(programme['etapes'])} / 8 max")
    m2.metric(
        "Durée totale A/R",
        f"{programme['duree_totale_min'] // 60}h {programme['duree_totale_min'] % 60:02d}min" if programme["gare_localisee"] else "Non calculée",
    )
    m3.metric("Marche totale A/R", f"{programme['duree_marche_totale_min']} min" if programme["gare_localisee"] else "Non calculée")
    m4.metric("Temps de visite", f"{programme['duree_visites_totale_min']} min")

    st.link_button(
        "🗺️ Ouvrir l'itinéraire complet (Gare → Lieux → Gare) sur Google Maps",
        programme["url_itineraire_complet"],
        use_container_width=True,
    )

    points=[(gare['nom'],gare.get('coords'))]+[(e['nom'],e.get('coords')) for e in programme['etapes']]
    if all(c and len(c)==2 for _,c in points) and len(points)>1:
        m=folium.Map(location=points[0][1],zoom_start=13,control_scale=True)
        for i,(name,c) in enumerate(points):
            folium.Marker(c,tooltip=html.escape(f'{i} · {name}')).add_to(m)
        line=[c for _,c in points]+[points[0][1]]
        folium.PolyLine(line,color='#246a70',dash_array='6 8').add_to(m)
        m.fit_bounds(line)
        components.html(m.get_root().render(),height=400)
        st.caption('Tracé indicatif à vol d’oiseau, pas un itinéraire piéton calculé.')
    st.divider()

    if not programme["etapes"]:
        st.warning(
            "Aucun lieu ne tient dans le temps disponible (aller-retour depuis la gare inclus) ou aucun lieu n'est répertorié pour cette ville. "
            "Ajustez le curseur **Temps disponible** ou sélectionnez une autre ville."
        )
    else:
        for idx, etape in enumerate(programme["etapes"], start=1):
            depart_label = "Gare" if idx == 1 else f"Étape {idx - 1}"
            if etape["marche_depuis_prec_min"] is not None:
                st.caption(
                    f"🚶 {depart_label} → Étape {idx} : environ **{etape['marche_depuis_prec_min']} min** à pied "
                    f"({etape['distance_depuis_prec_km']} km) · Retour direct gare : **{etape['retour_gare_min']} min**"
                )
            else:
                st.caption(f"🚶 {depart_label} → Étape {idx} : trajet à vérifier sur une carte")

            with st.container(border=True):
                c_info, c_action = st.columns([4, 1.3])
                with c_info:
                    st.markdown(f"### {idx:02d} · {safe(etape['nom'])}")
                    st.markdown(f"📍 **Adresse :** {safe(etape['adresse'])}")
                    st.caption(
                        f"🏷️ {safe(etape['categorie'])} · ⏱️ Visite estimée : {etape['duree_visite_min']} min"
                    )
                with c_action:
                    st.write("")
                    st.link_button("📍 Google Maps", etape["url_maps"], use_container_width=True)
                    if etape.get("coords"): st.link_button("Street View",v69.street_view(etape["coords"]),use_container_width=True)

        if programme["gare_localisee"]:
            st.caption(
                f"🚶 Étape {len(programme['etapes'])} → Retour {gare['nom']} : "
                f"environ **{programme['marche_retour_final_min']} min** à pied ({programme['distance_retour_final_km']} km)"
            )
        st.success(f"🏁 Retour prévu à **{gare['nom']}** ({gare['adresse']})")

        export_payload = {
            "version": "V6.5",
            "pays": pays,
            "ville": ville,
            "temps_disponible_heures": temps_dispo,
            "gare": gare,
            "resume": {
                "nb_lieux": len(programme["etapes"]),
                "max_lieux": 8,
                "duree_totale_min": programme["duree_totale_min"],
                "duree_marche_totale_min": programme["duree_marche_totale_min"],
                "duree_visites_totale_min": programme["duree_visites_totale_min"],
                "url_google_maps": programme["url_itineraire_complet"],
            },
            "etapes": programme["etapes"],
        }
        st.download_button(
            "⬇️ Télécharger le programme (JSON)",
            data=json.dumps(export_payload, ensure_ascii=False, indent=2),
            file_name=f"programme_{ville.lower()}_{temps_dispo}h.json",
            mime="application/json",
        )

st.markdown('''<style>
/* Réduire la barre blanche de Streamlit, sans masquer le bouton d'ouverture du menu. */
header[data-testid="stHeader"]{height:2.5rem;background:#f2f6fd}
.block-container{padding-top:1rem!important}
[data-testid="stSidebar"] .stRadio label{width:100%!important}
[data-testid="stSidebar"] div[role="radiogroup"] label{width:100%!important;display:flex}
.tp-city-photo{display:block;width:100%!important;max-width:none!important;height:150px;object-fit:cover!important;object-position:center;border-radius:14px 14px 0 0}
.tp-city-placeholder{height:150px;display:flex;align-items:center;justify-content:center;background:linear-gradient(135deg,#dbeafe,#a7d7e9);color:#235480;font-weight:700;border-radius:14px 14px 0 0}
.tp-idea-photo{overflow:hidden;padding:0!important}
.tp-idea-content{padding:14px}
.tp-idea-photo .tp-idea-content p{margin-bottom:0}
</style>''',unsafe_allow_html=True)

# Menu latéral uniforme : six boutons de même largeur, hauteur et espacement.
st.markdown('''<style>
section[data-testid="stSidebar"] div[role="radiogroup"]{
 display:flex!important;flex-direction:column!important;gap:8px!important;width:100%!important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label{
 box-sizing:border-box!important;display:flex!important;align-items:center!important;
 width:100%!important;min-width:100%!important;max-width:100%!important;
 min-height:48px!important;height:48px!important;margin:0!important;
 padding:0 14px!important;border-radius:11px!important;
 font-size:14px!important;font-weight:600!important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label > div:first-child{
 display:none!important;
}
section[data-testid="stSidebar"] div[role="radiogroup"] > label p{
 margin:0!important;white-space:nowrap!important;
}
section[data-testid="stSidebar"] div[data-testid="stRadio"]{width:100%!important}
</style>''',unsafe_allow_html=True)

st.markdown("""<style>
/* Navigation : vrais boutons Streamlit, même largeur et sans radio. */
section[data-testid="stSidebar"] .st-key-tp_nav_buttons {width:100%!important}
section[data-testid="stSidebar"] .st-key-tp_nav_buttons [data-testid="stButton"] {width:100%!important}
section[data-testid="stSidebar"] .st-key-tp_nav_buttons [data-testid="stButton"] button {
 width:100%!important;min-height:47px!important;height:47px!important;
 justify-content:flex-start!important;text-align:left!important;
 border:0!important;border-radius:10px!important;padding:0 14px!important;
 font-weight:600!important;font-size:14px!important;
}
section[data-testid="stSidebar"] .st-key-tp_nav_buttons [data-testid="stButton"] button[kind="secondary"] {background:#254b6d!important;color:#fff!important}
section[data-testid="stSidebar"] .st-key-tp_nav_buttons [data-testid="stButton"] button[kind="primary"] {background:#087bce!important;color:#fff!important}
section[data-testid="stSidebar"] .st-key-tp_nav_buttons [data-testid="stButton"] button:hover {filter:brightness(1.14)}
section[data-testid="stSidebar"] .st-key-tp_nav_buttons [data-testid="stVerticalBlock"] {gap:8px!important}
</style>""",unsafe_allow_html=True)

st.markdown("""<style>
.stApp,header[data-testid="stHeader"]{background:#f6f5ef!important;color:#23434a}
section[data-testid="stSidebar"]{background:linear-gradient(165deg,#163e45,#28666a)!important}
section[data-testid="stSidebar"] .st-key-tp_nav_buttons button[kind="secondary"]{background:#28575c!important}
section[data-testid="stSidebar"] .st-key-tp_nav_buttons button[kind="primary"]{background:#418b83!important}
h1,h2,h3{color:#234e53} .tp63-banner{padding:30px 26px;border-radius:20px;background:linear-gradient(115deg,#17565d,#438d88 70%,#d4c29b);color:white;margin-bottom:18px}
.tp63-banner h2,.tp63-banner p{color:white;margin:0}.tp63-banner p{margin-top:8px}
.tp-city-photo,.tp-city-placeholder{height:205px!important}.tp-city-placeholder{background:linear-gradient(120deg,#dcebe5,#e8d8ba)!important;color:#28575c!important}
[data-testid="stMetric"]{border-color:#d6e4dd!important;border-radius:16px!important}.tp-idea{border:1px solid #d6e4dd!important}
</style>""",unsafe_allow_html=True)



st.markdown("""<style>
.tp67-board-title{background:#073c59;color:white;padding:16px 20px;border-radius:12px;font-weight:700;font-size:1.2rem;margin-bottom:12px}
.tp67-train{display:flex;align-items:center;gap:18px;background:#fff;color:#12364d;border:1px solid #dce5eb;border-radius:13px;padding:17px 20px;margin:8px 0;box-shadow:0 3px 12px #12364d0a}
.tp67-time{font-size:1.5rem;font-weight:750;min-width:72px}.tp67-dest{flex:1;min-width:0}.tp67-dest small{display:block;color:#526979;margin-top:5px}.tp67-platform{text-align:center;color:#526979;font-size:.85rem}
@media(max-width:600px){.tp67-train{gap:10px;padding:12px}.tp67-time{font-size:1.2rem;min-width:54px}}
</style>""",unsafe_allow_html=True)

st.markdown("""<style>
.tp69-stop{display:grid;grid-template-columns:110px 1fr;gap:12px;padding:8px 12px;border-left:3px solid #398e98;margin-left:8px;color:#23434a}.tp69-stop.current{background:#d9eeeb;border-radius:6px}.tp69-stop span{font-variant-numeric:tabular-nums;font-size:.85rem}.tp67-train{padding:10px!important;min-height:0!important}.tp-bar{background:linear-gradient(#398e98,#093d50)!important}.tp-panel{border-radius:18px!important}.stApp{background:#f1f4f5!important}
</style>""",unsafe_allow_html=True)

st.markdown("""<style>
.tp612-trip{color:#123c50;padding:8px 12px}.tp612-brand{font-weight:600;font-size:13px;margin-bottom:12px}.tp612-route{display:grid;grid-template-columns:1fr .8fr 1fr 1fr;gap:12px;align-items:center;margin-bottom:12px}.tp612-route strong{font-size:26px;display:block}.tp612-route small{display:block;color:#526b79}.tp612-track{text-align:center}.tp612-track hr{margin:5px 0;border:0;border-top:2px solid #498da5}.tp612-price{text-align:right;font-size:18px;font-weight:700}.tp-city-photo{width:100%!important;height:210px!important;object-fit:cover!important;max-width:100%!important}.stButton button[kind=primary],.stFormSubmitButton button[kind=primary]{background:#087eae!important;border-color:#087eae!important;color:white!important}@media(max-width:600px){.tp612-route{grid-template-columns:1fr .6fr 1fr}.tp612-price{grid-column:1/-1;text-align:left}}
</style>""",unsafe_allow_html=True)
