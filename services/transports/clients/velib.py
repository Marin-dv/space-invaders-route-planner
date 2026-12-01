"""
Trajet en Vélib de A à B. Ce fichier n'appelle aucun calculateur d'itinéraire
lui-même : il ASSEMBLE les autres clients.

    A --marche--> station A --(WAIT si 0 vélo)--> vélo --> station B --(WAIT si 0 place)--> marche --> B
      openstreetmap.py                          geovelo.py                                 openstreetmap.py


"""
import math
from datetime import datetime, timedelta

import requests

from clients.openstreetmap import marche
from clients.geovelo import velo

GBFS = "https://velib-metropole-opendata.smovengo.cloud/opendata/Velib_Metropole"
TIMEOUT = 10

ATTENTE_VELIB = 300          # 5 min si la station n'a pas de vélo / pas de place (
DISTANCE_MAX_STATION = 1000  


def _stations():
    """
    Récupère toutes les stations avec leur état actuel.
    station_information : nom, position (ne change presque jamais)
    station_status      : vélos / places disponibles (temps réel)
    Les deux listes sont reliées par station_id.
    """
    infos = requests.get(f"{GBFS}/station_information.json", timeout=TIMEOUT)
    statuts = requests.get(f"{GBFS}/station_status.json", timeout=TIMEOUT)
    infos.raise_for_status()
    statuts.raise_for_status()

    etat = {s["station_id"]: s for s in statuts.json()["data"]["stations"]}

    stations = []
    for s in infos.json()["data"]["stations"]:
        st = etat.get(s["station_id"])
        if st is None or not st["is_installed"]:
            continue                                   # station en travaux / pas encore ouverte
        stations.append({
            "nom": s["name"],
            "point": {"lat": s["lat"], "lon": s["lon"]},
            "velos": st["num_bikes_available"],
            "places": st["num_docks_available"],
            "location": bool(st["is_renting"]),        # peut-on y PRENDRE un vélo ?
            "retour": bool(st["is_returning"]),        # peut-on y RENDRE un vélo ?
        })
    return stations


def _distance_m(p1, p2):
    """Distance à vol d'oiseau en mètres (Haversine) entre deux {"lat", "lon"}."""
    lat1, lon1, lat2, lon2 = map(math.radians, (p1["lat"], p1["lon"], p2["lat"], p2["lon"]))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371000 * math.asin(math.sqrt(h))


def _station_proche(point, stations, critere):
    """
    Station la plus proche de `point` qui accepte l'opération voulue
    (critere = "location" pour prendre un vélo, "retour" pour le rendre).
    On NE filtre PAS sur le nombre de vélos/places : la règle est d'aller à la
    plus proche et d'attendre 5 min si elle est vide/pleine.
    """
    candidates = [s for s in stations if s[critere]]
    if not candidates:
        return None
    return min(candidates, key=lambda s: _distance_m(point, s["point"]))



def _attente(station_nom):
    """Section WAIT de 5 min à une station."""
    return {"mode": "WAIT", "duree": ATTENTE_VELIB, "distance": None, "trace": [],
            "nomRue": None, "ligne": None, "arretDepart": station_nom, "arretArrivee": station_nom}


def velib(a, b, heure_depart):
    """Trajet en Vélib de a vers b, ou None si le Vélib n'a pas de sens ici."""
    stations = _stations()
    s_a = _station_proche(a, stations, "location")
    s_b = _station_proche(b, stations, "retour")

    if s_a is None or s_b is None:
        return None
    if s_a["nom"] == s_b["nom"]:
        return None                                    # même station : la marche suffit
    if (_distance_m(a, s_a["point"]) > DISTANCE_MAX_STATION
            or _distance_m(b, s_b["point"]) > DISTANCE_MAX_STATION):
        return None                                    # pas de station près de A ou de B

    sections = []
    heure = heure_depart

    # 1. Marche A -> station de départ
    m1 = marche(a, s_a["point"], heure)
    sections += m1["sections"]
    heure = datetime.fromisoformat(m1["heureArrivee"])

    # 2. Attente si aucun vélo
    if s_a["velos"] == 0:
        sections.append(_attente(s_a["nom"]))
        heure += timedelta(seconds=ATTENTE_VELIB)

    # 3. Vélo station A -> station B
    v = velo(s_a["point"], s_b["point"], heure)
    for s in v["sections"]:
        s["arretDepart"], s["arretArrivee"] = s_a["nom"], s_b["nom"]
    sections += v["sections"]
    heure = datetime.fromisoformat(v["heureArrivee"])

    # 4. Attente si aucune place pour rendre le vélo
    if s_b["places"] == 0:
        sections.append(_attente(s_b["nom"]))
        heure += timedelta(seconds=ATTENTE_VELIB)

    # 5. Marche station d'arrivée -> B
    m2 = marche(s_b["point"], b, heure)
    sections += m2["sections"]
    heure = datetime.fromisoformat(m2["heureArrivee"])

    return {
        "mode": "VELIB",
        "heureDepart": heure_depart.isoformat(),
        "heureArrivee": heure.isoformat(),
        "duree": round((heure - heure_depart).total_seconds()),
        "attente": sum(s["duree"] for s in sections if s["mode"] == "WAIT"),
        "sections": sections,
    }


if __name__ == "__main__":
    notre_dame = {"lat": 48.8530, "lon": 2.3499}
    tour_eiffel = {"lat": 48.8584, "lon": 2.2945}

    stations = _stations()
    s_a = _station_proche(notre_dame, stations, "location")
    s_b = _station_proche(tour_eiffel, stations, "retour")
    print(f'Station départ  : {s_a["nom"]} ({s_a["velos"]} vélos, à {_distance_m(notre_dame, s_a["point"]):.0f} m)')
    print(f'Station arrivée : {s_b["nom"]} ({s_b["places"]} places, à {_distance_m(tour_eiffel, s_b["point"]):.0f} m)')

    t = velib(notre_dame, tour_eiffel, datetime.now())
    print(f'\n{t["duree"] // 60} min (dont {t["attente"]} s d\'attente), {len(t["sections"])} sections')
    print("modes :", " -> ".join(dict.fromkeys(s["mode"] for s in t["sections"])))

    print("\nHors Paris (Lyon) :", velib({"lat": 45.76, "lon": 4.83}, tour_eiffel, datetime.now()))
