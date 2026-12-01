"""
Client Geovelo (via PRIM / IDFM) : calcule un trajet À VÉLO entre deux points.
Utilisé par clients/velib.py pour le morceau station A -> station B.

Format des points en entrée : {"lat": 48.85, "lon": 2.34}  (comme PointInput du schéma)
Format renvoyé            : un dict qui a la forme du type GraphQL `Trajet`

"""
import os
from datetime import datetime, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv
import polyline


load_dotenv(Path(__file__).parent.parent / ".env")

URL = "https://prim.iledefrance-mobilites.fr/marketplace/computedroutes"
HEADERS = {"apikey": os.environ["api_key"], "Content-Type": "application/json"}
PARAMS = {"instructions": "true", "geometry": "true",
             "elevations": "false", "singleResult": "true"}
TIMEOUT = 10


def _body(a, b):
    """
    Construit le corps JSON de la requête POST.
    """
    return ({
         "waypoints": [
           {"latitude": a["lat"], "longitude": a["lon"], "title": "depart"},
           {"latitude": b["lat"], "longitude": b["lon"], "title": "arrivee"},
         ],
         "bikeDetails": {"profile": "MEDIAN", "bikeType": "TRADITIONAL", "averageSpeed": 15},
         "transportModes": ["BIKE"],
       })


def _route(a, b):
    """
    Appelle Geovelo et renvoie le premier trajet de la réponse.
    """
    r = requests.post(URL, headers=HEADERS, params=PARAMS, json=_body(a, b), timeout=TIMEOUT)
    r.raise_for_status()
    data = r.json()

    if data==[]:
        raise ValueError("Geovelo : aucun trajet")
    else:
        return data[0]


def _sections(route):
    """
    Transforme UNE route Geovelo en liste de sections (forme du type GraphQL `Section`),
    une section par instruction (= par rue), comme pour OSRM.
    """
    sections = []
    sec = route["sections"][0]
    points = polyline.decode(sec["geometry"], 6)

    lignes = sec["details"]["instructions"]
    entete = lignes[0]                      
    instructions = [dict(zip(entete, l)) for l in lignes[1:]]

    for i, ins in enumerate(instructions):
        debut = ins["geometryIndex"]
        if i + 1 < len(instructions):
            fin = instructions[i + 1]["geometryIndex"]
        else:
            fin = len(points) - 1   
        trace = [{"lat": la, "lon": lo} for (la, lo) in points[debut:fin + 1]]

        sections.append({
            "mode": "BIKE",
            "duree": ins["duration"],
            "distance": ins["roadLength"],
            "nomRue": ins["roadName"] or None,
            "trace": trace,
            "ligne": None, "arretDepart": None, "arretArrivee": None,
        })
    return sections


def velo(a, b, heure_depart):
    """
    Trajet à vélo de a vers b.
    heure_depart : un objet datetime (PAS une chaîne).
    Renvoie un dict de la forme du type `Trajet`.
    """
    
    route = _route(a, b)

    duree = route["duration"]
    heure_arrivee = heure_depart + timedelta(seconds=duree)


    return(
       {
         "mode": "BIKE",
         "heureDepart": heure_depart.isoformat(),
         "heureArrivee": heure_arrivee.isoformat(),
         "duree": duree,
         "attente": 0,
         "sections": _sections(route),
       }
    )
    


if __name__ == "__main__":

    chatelet = {"lat": 48.8584, "lon": 2.347}
    tour_eiffel = {"lat": 48.8584, "lon": 2.2945}
    t = velo(chatelet, tour_eiffel, datetime.now())
    print(t["duree"] // 60, "min,", len(t["sections"]), "sections")
    for s in t["sections"]:
        print(f'{str(s["nomRue"]):<40} {s["duree"]:>5}s {s["distance"]:>6}m')
    print("1er point :", t["sections"][0]["trace"][0])
