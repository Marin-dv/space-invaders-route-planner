"""
Client PRIM / Navitia : trajet en transports en commun (métro, RER, bus, tram)
entre deux points, avec les horaires EN TEMPS RÉEL.

Contrat (utilisé par le resolver) :
    transport(a, b, heure_depart) -> dict de la forme `Trajet`, ou None si aucun trajet
    a, b         : {"lat": .., "lon": ..}
    heure_depart : datetime

Test : depuis services/transports/, lancer  python3 -m clients.prim
       (avec -m, sinon l'import de clients.openstreetmap ne marche pas)
"""
import os
from datetime import datetime, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv

from clients.openstreetmap import _point_graphql   # [lon, lat] -> {"lat", "lon"}

load_dotenv(Path(__file__).parent.parent / ".env")

BASE_URL = "https://prim.iledefrance-mobilites.fr/marketplace/v2/navitia/journeys"
HEADERS = {"apikey": os.environ["api_key"]}
TIMEOUT = 10
FORMAT_HEURE = "%Y%m%dT%H%M%S"   # ex : "20261129T225817"

PAS_DE_TRAJET = {"no_solution", "no_origin", "no_destination",
                 "no_origin_nor_destination", "unknown_object"}


def _point_navitia(p):
    return f"{p['lon']};{p['lat']}"


def _heure_navitia(dt):
    """datetime -> "20261129T225817" """
    return dt.strftime(FORMAT_HEURE)


def _heure_python(s):
    """"20261129T225817" -> datetime"""
    return datetime.strptime(s, FORMAT_HEURE)


def _trace(sec):
    """geojson Navitia -> liste de Point. Les sections sans geojson (waiting) -> []."""
    coords = sec.get("geojson", {}).get("coordinates", [])
    return [_point_graphql(c) for c in coords]


def _longueur(sec):
    """Longueur en mètres, rangée par Navitia dans geojson.properties[0].length."""
    props = sec.get("geojson", {}).get("properties") or [{}]
    return props[0].get("length")


def _section_vide(mode, duree, distance=None, trace=None, nom_rue=None,
                  ligne=None, depart=None, arrivee=None):
    """Construit un dict au format `Section` du schéma (tous les champs présents)."""
    return {
        "mode": mode, "duree": duree, "distance": distance,
        "trace": trace or [], "nomRue": nom_rue,
        "ligne": ligne, "arretDepart": depart, "arretArrivee": arrivee,
    }




def _journeys(a, b, heure_depart):
    """Appelle Navitia. Renvoie la liste des itinéraires, [] s'il n'y a pas de trajet."""
    params = {
        "from": _point_navitia(a),
        "to": _point_navitia(b),
        "datetime": _heure_navitia(heure_depart),
        "datetime_represents": "departure",   # on donne une heure de DÉPART
        "data_freshness": "realtime",         # retards / perturbations en temps réel
        "direct_path": "none",                # pas de trajet 100 % à pied (on a déjà `marche`)
    }
    r = requests.get(BASE_URL, headers=HEADERS, params=params, timeout=TIMEOUT)

    # "Pas de trajet" : Navitia répond souvent 404 + {"error": {"id": "no_solution"}}.
    # Ce n'est pas un bug -> on renvoie [] (transport() renverra None).
    try:
        data = r.json()
    except ValueError:
        data = {}
    erreur = data.get("error", {}).get("id")
    if erreur in PAS_DE_TRAJET:
        return []

    r.raise_for_status()
    return data.get("journeys", [])


def _meilleur(journeys):
    """Garde l'itinéraire qui ARRIVE le plus tôt, parmi ceux qui prennent un transport."""
    avec_tc = [j for j in journeys
               if any(s["type"] == "public_transport" for s in j["sections"])]
    if not avec_tc:
        return None
    return min(avec_tc, key=lambda j: _heure_python(j["arrival_date_time"]))


def _index_plus_proche(coords, point):
    """
    Indice du point de `coords` ([lon, lat]) le plus proche de `point` ({"lat", "lon"}).
    Distance "à plat" en degrés : suffisant pour comparer des points à quelques
    mètres d'écart dans une même rue (pas besoin de Haversine ici).
    """
    lat, lon = float(point["lat"]), float(point["lon"])
    return min(range(len(coords)),
               key=lambda i: (coords[i][0] - lon) ** 2 + (coords[i][1] - lat) ** 2)


def _marche_par_rue(sec):
    """
    Découpe une section de marche en une sous-section par rue, grâce à `path`.
    Chaque étape de `path` donne son point de départ (instruction_start_coordinate) :
    on le retrouve dans le geojson pour savoir où couper le tracé.
    """
    coords = sec.get("geojson", {}).get("coordinates", [])
    etapes = [p for p in sec.get("path", []) if p["length"] > 0]   # retire "Vous êtes arrivé"

    if (not etapes or len(coords) < 2
            or any("instruction_start_coordinate" not in e for e in etapes)):
        # Pas de détail rue par rue (ou incomplet) -> une seule section
        return [_section_vide("WALK", sec["duration"], _longueur(sec), _trace(sec))]

    debuts = [_index_plus_proche(coords, e["instruction_start_coordinate"]) for e in etapes]
    debuts[0] = 0                                      # la 1re rue part du début du tracé

    sections = []
    for i, e in enumerate(etapes):
        debut = debuts[i]
        fin = debuts[i + 1] if i + 1 < len(etapes) else len(coords) - 1
        fin = max(fin, debut)                          # sécurité si deux débuts se croisent
        trace = [_point_graphql(c) for c in coords[debut:fin + 1]]
        sections.append(_section_vide("WALK", e["duration"], e["length"], trace,
                                      nom_rue=e["name"] or None))

    # La somme des durées de `path` diffère de quelques secondes de la durée de la
    # section : on met l'écart sur la dernière rue pour que les totaux restent justes.
    ecart = sec["duration"] - sum(s["duree"] for s in sections)
    sections[-1]["duree"] += ecart
    return sections


def _sections(sec):
    """UNE section Navitia -> LISTE de sections du schéma (vide si à ignorer)."""
    t = sec["type"]

    if sec["duration"] == 0:
        return []                                     

    if t == "public_transport":
        info = sec["display_informations"]
        return [_section_vide(
            mode=info.get("commercial_mode"),          # "Métro", "RER", "Bus", "Tramway"...
            duree=sec["duration"],
            distance=_longueur(sec),
            trace=_trace(sec),
            ligne=info.get("code"),                    # "1", "8", "A", "T3a"...
            depart=sec["from"]["name"],
            arrivee=sec["to"]["name"],
        )]

    if t == "street_network":
        return _marche_par_rue(sec)

    if t in ("transfer", "crow_fly"):
        # Marche dans les couloirs / entre deux arrêts : pas de nom de rue.
        return [_section_vide("WALK", sec["duration"], _longueur(sec), _trace(sec))]

    if t == "waiting":
        return [_section_vide("WAIT", sec["duration"])]

    # Type inconnu (on_demand_transport, etc.) : on garde la durée pour que les totaux restent justes.
    return [_section_vide(t.upper(), sec["duration"], _longueur(sec), _trace(sec))]


# =============================================================================
# FONCTION PUBLIQUE
# =============================================================================

def transport(a, b, heure_depart):
    """Trajet en transports en commun de a vers b, ou None s'il n'y en a pas."""
    journey = _meilleur(_journeys(a, b, heure_depart))
    if journey is None:
        return None

    depart_navitia = _heure_python(journey["departure_date_time"])
    arrivee = _heure_python(journey["arrival_date_time"])

    sections = []
    # Navitia peut te faire partir PLUS TARD que demandé (au lieu d'attendre sur le quai).
    # On garde l'heure demandée comme heureDepart et on compte ce délai comme une attente.
    delai = max(0, round((depart_navitia - heure_depart).total_seconds()))
    if delai > 0:
        sections.append(_section_vide("WAIT", delai))

    for sec in journey["sections"]:
        sections.extend(_sections(sec))

    return {
        "mode": "TRANSPORT",
        "heureDepart": heure_depart.isoformat(),
        "heureArrivee": arrivee.isoformat(),
        "duree": round((arrivee - heure_depart).total_seconds()),
        "attente": sum(s["duree"] for s in sections if s["mode"] == "WAIT"),
        "sections": sections,
    }


if __name__ == "__main__":
    chatelet = {"lat": 48.8584, "lon": 2.347}
    tour_eiffel = {"lat": 48.8584, "lon": 2.2945}

    t = transport(chatelet, tour_eiffel, datetime.now())
    if t is None:
        print("Aucun trajet")
    else:
        print(f'{t["duree"] // 60} min (dont {t["attente"]} s d\'attente), '
              f'{t["heureDepart"]} -> {t["heureArrivee"]}')
        print("somme des sections :", sum(s["duree"] for s in t["sections"]), "s  vs duree :", t["duree"], "s")
        for s in t["sections"]:
            detail = (f'ligne {s["ligne"]} : {s["arretDepart"]} -> {s["arretArrivee"]}'
                      if s["ligne"] else str(s["nomRue"]))
            print(f'  {s["mode"]:<8} {s["duree"]:>5}s  {detail}')

    # Cas limites
    print("\nHors Île-de-France :", transport({"lat": 45.76, "lon": 4.83}, tour_eiffel, datetime.now()))
