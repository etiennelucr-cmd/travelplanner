import math
import urllib.parse
import streamlit as st

st.set_page_config(
    page_title="Travel Planner — Visites",
    page_icon="🏛️",
    layout="wide",
)

CATALOGUE_VISITES = {
    "Allemagne": {
        "Berlin": {
            "gare": {
                "nom": "Berlin Hauptbahnhof",
                "adresse": "Europaplatz 1, 10557 Berlin, Allemagne",
                "coords": (52.5251, 13.3694),
            },
            "lieux": [
                {
                    "nom": "Porte de Brandebourg",
                    "adresse": "Pariser Platz, 10117 Berlin, Allemagne",
                    "coords": (52.5163, 13.3777),
                    "duree_visite_min": 30,
                    "categorie": "Monument",
                },
                {
                    "nom": "Palais du Reichstag",
                    "adresse": "Platz der Republik 1, 11011 Berlin, Allemagne",
                    "coords": (52.5186, 13.3761),
                    "duree_visite_min": 35,
                    "categorie": "Institution",
                },
                {
                    "nom": "Mémorial de l'Holocauste",
                    "adresse": "Cora-Berliner-Straße 1, 10117 Berlin, Allemagne",
                    "coords": (52.5139, 13.3787),
                    "duree_visite_min": 30,
                    "categorie": "Mémorial",
                },
                {
                    "nom": "Checkpoint Charlie",
                    "adresse": "Friedrichstraße 43-45, 10117 Berlin, Allemagne",
                    "coords": (52.5074, 13.3904),
                    "duree_visite_min": 25,
                    "categorie": "Histoire",
                },
                {
                    "nom": "Gendarmenmarkt",
                    "adresse": "Gendarmenmarkt, 10117 Berlin, Allemagne",
                    "coords": (52.5136, 13.3927),
                    "duree_visite_min": 25,
                    "categorie": "Place",
                },
                {
                    "nom": "Île aux Musées",
                    "adresse": "Bodestraße 1-3, 10178 Berlin, Allemagne",
                    "coords": (52.5212, 13.3969),
                    "duree_visite_min": 45,
                    "categorie": "Musée",
                },
                {
                    "nom": "Cathédrale de Berlin (Berliner Dom)",
                    "adresse": "Am Lustgarten, 10178 Berlin, Allemagne",
                    "coords": (52.5190, 13.4011),
                    "duree_visite_min": 30,
                    "categorie": "Patrimoine",
                },
                {
                    "nom": "Alexanderplatz & Tour TV",
                    "adresse": "Panoramastraße 1A, 10178 Berlin, Allemagne",
                    "coords": (52.5208, 13.4094),
                    "duree_visite_min": 30,
                    "categorie": "Panorama",
                },
            ],
        },
        "Munich": {
            "gare": {
                "nom": "München Hauptbahnhof",
                "adresse": "Bayerstraße 10A, 80335 München, Allemagne",
                "coords": (48.1402, 11.5583),
            },
            "lieux": [
                {
                    "nom": "Karlsplatz (Stachus)",
                    "adresse": "Karlsplatz, 80335 München, Allemagne",
                    "coords": (48.1392, 11.5656),
                    "duree_visite_min": 20,
                    "categorie": "Place",
                },
                {
                    "nom": "Frauenkirche",
                    "adresse": "Frauenplatz 12, 80331 München, Allemagne",
                    "coords": (48.1386, 11.5736),
                    "duree_visite_min": 25,
                    "categorie": "Patrimoine",
                },
                {
                    "nom": "Marienplatz & Nouvel Hôtel de Ville",
                    "adresse": "Marienplatz 8, 80331 München, Allemagne",
                    "coords": (48.1374, 11.5755),
                    "duree_visite_min": 30,
                    "categorie": "Monument",
                },
                {
                    "nom": "Viktualienmarkt",
                    "adresse": "Viktualienmarkt 3, 80331 München, Allemagne",
                    "coords": (48.1351, 11.5766),
                    "duree_visite_min": 30,
                    "categorie": "Marché",
                },
                {
                    "nom": "Résidence de Munich",
                    "adresse": "Residenzstraße 1, 80333 München, Allemagne",
                    "coords": (48.1411, 11.5784),
                    "duree_visite_min": 40,
                    "categorie": "Palais",
                },
                {
                    "nom": "Odeonsplatz",
                    "adresse": "Odeonsplatz, 80539 München, Allemagne",
                    "coords": (48.1426, 11.5775),
                    "duree_visite_min": 20,
                    "categorie": "Place",
                },
                {
                    "nom": "Hofgarten",
                    "adresse": "Hofgartenstraße, 80538 München, Allemagne",
                    "coords": (48.1429, 11.5806),
                    "duree_visite_min": 25,
                    "categorie": "Jardin",
                },
                {
                    "nom": "Deutsches Museum",
                    "adresse": "Museumsinsel 1, 80538 München, Allemagne",
                    "coords": (48.1298, 11.5835),
                    "duree_visite_min": 45,
                    "categorie": "Musée",
                },
            ],
        },
    },
    "France": {
        "Paris": {
            "gare": {
                "nom": "Gare de Lyon",
                "adresse": "Place Louis-Armand, 75012 Paris, France",
                "coords": (48.8443, 2.3735),
            },
            "lieux": [
                {
                    "nom": "Jardin du Luxembourg",
                    "adresse": "Rue de Médicis, 75006 Paris, France",
                    "coords": (48.8462, 2.3372),
                    "duree_visite_min": 35,
                    "categorie": "Jardin",
                },
                {
                    "nom": "Panthéon",
                    "adresse": "Place du Panthéon, 75005 Paris, France",
                    "coords": (48.8462, 2.3464),
                    "duree_visite_min": 35,
                    "categorie": "Monument",
                },
                {
                    "nom": "Cathédrale Notre-Dame de Paris",
                    "adresse": "6 Parvis Notre-Dame - Pl. Jean-Paul II, 75004 Paris, France",
                    "coords": (48.8530, 2.3499),
                    "duree_visite_min": 30,
                    "categorie": "Patrimoine",
                },
                {
                    "nom": "Sainte-Chapelle",
                    "adresse": "10 Bd du Palais, 75001 Paris, France",
                    "coords": (48.8554, 2.3450),
                    "duree_visite_min": 35,
                    "categorie": "Patrimoine",
                },
                {
                    "nom": "Musée du Louvre",
                    "adresse": "Rue de Rivoli, 75001 Paris, France",
                    "coords": (48.8606, 2.3376),
                    "duree_visite_min": 50,
                    "categorie": "Musée",
                },
                {
                    "nom": "Jardin des Tuileries",
                    "adresse": "Place de la Concorde, 75001 Paris, France",
                    "coords": (48.8635, 2.3275),
                    "duree_visite_min": 25,
                    "categorie": "Jardin",
                },
                {
                    "nom": "Place de la Concorde",
                    "adresse": "Place de la Concorde, 75008 Paris, France",
                    "coords": (48.8656, 2.3212),
                    "duree_visite_min": 20,
                    "categorie": "Place",
                },
                {
                    "nom": "Tour Eiffel",
                    "adresse": "Av. Gustave Eiffel, 75007 Paris, France",
                    "coords": (48.8584, 2.2945),
                    "duree_visite_min": 40,
                    "categorie": "Monument",
                },
            ],
        },
        "Lyon": {
            "gare": {
                "nom": "Lyon Part-Dieu",
                "adresse": "Place Charles Béraudier, 69003 Lyon, France",
                "coords": (45.7606, 4.8594),
            },
            "lieux": [
                {
                    "nom": "Halles de Lyon Paul Bocuse",
                    "adresse": "102 Cours Lafayette, 69003 Lyon, France",
                    "coords": (45.7634, 4.8529),
                    "duree_visite_min": 30,
                    "categorie": "Gastronomie",
                },
                {
                    "nom": "Place Bellecour",
                    "adresse": "Place Bellecour, 69002 Lyon, France",
                    "coords": (45.7578, 4.8320),
                    "duree_visite_min": 25,
                    "categorie": "Place",
                },
                {
                    "nom": "Vieux Lyon (Cathédrale Saint-Jean)",
                    "adresse": "Place Saint-Jean, 69005 Lyon, France",
                    "coords": (45.7606, 4.8275),
                    "duree_visite_min": 35,
                    "categorie": "Patrimoine",
                },
                {
                    "nom": "Basilique Notre-Dame de Fourvière",
                    "adresse": "8 Place de Fourvière, 69005 Lyon, France",
                    "coords": (45.7623, 4.8226),
                    "duree_visite_min": 35,
                    "categorie": "Panorama",
                },
                {
                    "nom": "Théâtres Romains de Fourvière",
                    "adresse": "6 Rue de l'Antiquaille, 69005 Lyon, France",
                    "coords": (45.7596, 4.8199),
                    "duree_visite_min": 30,
                    "categorie": "Histoire",
                },
                {
                    "nom": "Place des Terreaux & Hôtel de Ville",
                    "adresse": "Place des Terreaux, 69001 Lyon, France",
                    "coords": (45.7675, 4.8336),
                    "duree_visite_min": 25,
                    "categorie": "Monument",
                },
                {
                    "nom": "Musée des Beaux-Arts de Lyon",
                    "adresse": "20 Place des Terreaux, 69001 Lyon, France",
                    "coords": (45.7673, 4.8333),
                    "duree_visite_min": 40,
                    "categorie": "Musée",
                },
                {
                    "nom": "Parc de la Tête d'Or",
                    "adresse": "Place du Général Leclerc, 69006 Lyon, France",
                    "coords": (45.7768, 4.8551),
                    "duree_visite_min": 35,
                    "categorie": "Jardin",
                },
            ],
        },
    },
    "Italie": {
        "Rome": {
            "gare": {
                "nom": "Roma Termini",
                "adresse": "Piazza dei Cinquecento, 00185 Roma RM, Italie",
                "coords": (41.9009, 12.5020),
            },
            "lieux": [
                {
                    "nom": "Basilique Sainte-Marie-Majeure",
                    "adresse": "Piazza di Santa Maria Maggiore, 00185 Roma RM, Italie",
                    "coords": (41.8976, 12.4985),
                    "duree_visite_min": 25,
                    "categorie": "Patrimoine",
                },
                {
                    "nom": "Colisée",
                    "adresse": "Piazza del Colosseo, 1, 00184 Roma RM, Italie",
                    "coords": (41.8902, 12.4922),
                    "duree_visite_min": 45,
                    "categorie": "Monument",
                },
                {
                    "nom": "Forum Romain",
                    "adresse": "Via della Salara Vecchia, 5/6, 00186 Roma RM, Italie",
                    "coords": (41.8925, 12.4853),
                    "duree_visite_min": 40,
                    "categorie": "Histoire",
                },
                {
                    "nom": "Fontaine de Trevi",
                    "adresse": "Piazza di Trevi, 00187 Roma RM, Italie",
                    "coords": (41.9009, 12.4833),
                    "duree_visite_min": 25,
                    "categorie": "Monument",
                },
                {
                    "nom": "Panthéon de Rome",
                    "adresse": "Piazza della Rotonda, 00186 Roma RM, Italie",
                    "coords": (41.8986, 12.4769),
                    "duree_visite_min": 30,
                    "categorie": "Monument",
                },
                {
                    "nom": "Piazza Navona",
                    "adresse": "Piazza Navona, 00186 Roma RM, Italie",
                    "coords": (41.8992, 12.4731),
                    "duree_visite_min": 25,
                    "categorie": "Place",
                },
                {
                    "nom": "Château Saint-Ange",
                    "adresse": "Lungotevere Castello, 50, 00193 Roma RM, Italie",
                    "coords": (41.9031, 12.4663),
                    "duree_visite_min": 35,
                    "categorie": "Monument",
                },
                {
                    "nom": "Place Saint-Pierre",
                    "adresse": "Piazza San Pietro, 00120 Città del Vaticano",
                    "coords": (41.9022, 12.4573),
                    "duree_visite_min": 35,
                    "categorie": "Patrimoine",
                },
            ],
        },
    },
}


def distance_marche_km(coord1, coord2):
    """Calcule une distance à pied estimée en km (facteur urbain 1.3)."""
    rayon_terre_km = 6371.0
    lat1, lon1 = math.radians(coord1[0]), math.radians(coord1[1])
    lat2, lon2 = math.radians(coord2[0]), math.radians(coord2[1])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    a = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return rayon_terre_km * c * 1.3


def estimer_marche_minutes(coord1, coord2, vitesse_kmh=4.5):
    """Estime le temps de marche en minutes entre deux coordonnées GPS."""
    dist_km = distance_marche_km(coord1, coord2)
    minutes = round((dist_km / vitesse_kmh) * 60)
    return max(3, minutes)


def construire_url_google_maps(gare_adresse, etapes):
    """Génère une URL Google Maps en boucle : Gare -> Étapes -> Gare."""
    origin = urllib.parse.quote(gare_adresse)
    destination = origin
    if not etapes:
        return f"https://www.google.com/maps/dir/?api=1&origin={origin}&destination={destination}&travelmode=walking"
    waypoints = "|".join([urllib.parse.quote(lieu["adresse"]) for lieu in etapes])
    return (
        f"https://www.google.com/maps/dir/?api=1"
        f"&origin={origin}&destination={destination}&waypoints={waypoints}&travelmode=walking"
    )


def construire_url_lieu_google_maps(adresse):
    """Génère une URL Google Maps de recherche/itinéraire vers une adresse précise."""
    return f"https://www.google.com/maps/search/?api=1&query={urllib.parse.quote(adresse)}"


def calculer_programme(gare, lieux_bruts, temps_dispo_heures, max_lieux=8):
    """Sélectionne au maximum `max_lieux` lieux tenant dans le temps disponible aller-retour."""
    budget_min = temps_dispo_heures * 60
    lieux_candidats = lieux_bruts[:max_lieux]

    selection = []
    temps_cumule = 0
    point_actuel = gare["coords"]

    for lieu in lieux_candidats:
        marche_etape = estimer_marche_minutes(point_actuel, lieu["coords"])
        visite_min = lieu.get("duree_visite_min", 30)
        retour_gare_si_arret = estimer_marche_minutes(lieu["coords"], gare["coords"])

        cout_total_avec_retour = temps_cumule + marche_etape + visite_min + retour_gare_si_arret
        if cout_total_avec_retour <= budget_min:
            item = dict(lieu)
            item["marche_depuis_prec_min"] = marche_etape
            item["distance_depuis_prec_km"] = round(distance_marche_km(point_actuel, lieu["coords"]), 2)
            item["retour_gare_min"] = retour_gare_si_arret
            item["url_maps"] = construire_url_lieu_google_maps(lieu["adresse"])
            selection.append(item)
            temps_cumule += marche_etape + visite_min
            point_actuel = lieu["coords"]
        else:
            break

    marche_retour_final = estimer_marche_minutes(point_actuel, gare["coords"]) if selection else 0
    distance_retour_final = round(distance_marche_km(point_actuel, gare["coords"]), 2) if selection else 0.0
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
        "url_itineraire_complet": construire_url_google_maps(gare["adresse"], selection),
    }


# --- BARRE LATÉRALE ---
with st.sidebar:
    st.markdown("## ✈️ Travel Planner")
    section = st.radio(
        "Navigation",
        ["🏛️ Visites", "ℹ️ Catalogue & Aide"],
        index=0,
    )
    st.divider()
    st.caption("Calcul basé sur une marche piétonne estimée (~4,5 km/h) aller-retour depuis la gare.")


if section == "ℹ️ Catalogue & Aide":
    st.title("ℹ️ Catalogue & Fonctionnement")
    st.write(
        "Ce correctif ajoute jusqu'à **8 lieux maximum** par ville, l'adresse complète de chaque lieu, "
        "l'estimation des temps de marche **aller-retour depuis la gare**, et un lien direct **Google Maps**."
    )
    st.json(CATALOGUE_VISITES)
else:
    st.title("🏛️ Mon programme de visites")
    st.caption(
        "Prépare une journée culturelle avec au maximum 8 lieux, la durée estimée depuis la gare (aller-retour), "
        "les adresses exactes et un itinéraire Google Maps."
    )

    col_pays, col_ville, col_temps = st.columns([2, 2, 2])
    with col_pays:
        pays = st.selectbox("Pays européen", list(CATALOGUE_VISITES.keys()))
    with col_ville:
        villes = list(CATALOGUE_VISITES[pays].keys())
        ville = st.selectbox("Ville", villes)
    with col_temps:
        temps_dispo = st.slider("Temps disponible (heures)", min_value=1, max_value=10, value=4, step=1)

    donnees_ville = CATALOGUE_VISITES[pays][ville]
    gare = donnees_ville["gare"]
    programme = calculer_programme(gare, donnees_ville["lieux"], temps_dispo, max_lieux=8)

    st.info(
        f"🚉 **Gare de départ & retour :** {gare['nom']} — *{gare['adresse']}*"
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Lieux inclus", f"{len(programme['etapes'])} / 8 max")
    m2.metric(
        "Durée totale A/R",
        f"{programme['duree_totale_min'] // 60}h {programme['duree_totale_min'] % 60:02d}min",
    )
    m3.metric("Marche totale A/R", f"{programme['duree_marche_totale_min']} min")
    m4.metric("Temps de visite", f"{programme['duree_visites_totale_min']} min")

    st.link_button(
        "🗺️ Ouvrir l'itinéraire complet (Gare → Lieux → Gare) sur Google Maps",
        programme["url_itineraire_complet"],
        use_container_width=True,
    )

    st.divider()

    if not programme["etapes"]:
        st.warning(
            "Le temps disponible est trop court pour effectuer l'aller-retour depuis la gare. "
            "Augmentez le curseur **Temps disponible**."
        )
    else:
        for idx, etape in enumerate(programme["etapes"], start=1):
            depart_label = "Gare" if idx == 1 else f"Étape {idx - 1}"
            st.caption(
                f"🚶 {depart_label} → Étape {idx} : environ **{etape['marche_depuis_prec_min']} min** à pied "
                f"({etape['distance_depuis_prec_km']} km) · Retour direct gare : **{etape['retour_gare_min']} min**"
            )

            with st.container(border=True):
                c_info, c_action = st.columns([4, 1.3])
                with c_info:
                    st.markdown(f"### {idx:02d} · {etape['nom']}")
                    st.markdown(f"📍 **Adresse :** {etape['adresse']}")
                    st.caption(
                        f"🏷️ {etape['categorie']} · ⏱️ Visite estimée : {etape['duree_visite_min']} min"
                    )
                with c_action:
                    st.write("")
                    st.link_button("📍 Google Maps", etape["url_maps"], use_container_width=True)

        st.caption(
            f"🚶 Étape {len(programme['etapes'])} → Retour {gare['nom']} : "
            f"environ **{programme['marche_retour_final_min']} min** à pied ({programme['distance_retour_final_km']} km)"
        )
        st.success(f"🏁 Retour prévu à **{gare['nom']}** ({gare['adresse']})")

        export_payload = {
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
