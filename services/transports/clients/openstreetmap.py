from datetime import datetime, timedelta

import requests


BASE_URL = "https://routing.openstreetmap.de"
HEADERS = {"User-Agent": "space-invaders-imt/1.0"}
TIMEOUT = 10

def _point_osrm(p):
    """
    Transforme {"lat": .., "lon": ..} en texte "lon,lat" pour l'URL OSRM.
    """
    lon=p["lon"]
    lat=p["lat"]
    return f"{lon},{lat}"


def _point_graphql(coord):
    """
    Transforme une coordonnée geojson [lon, lat] en {"lat": .., "lon": ..}
    (le format du type Point du schéma).
    """
    return {"lat": coord[1], "lon": coord[0]}


def _route(a, b):
    """
    Appelle OSRM (profil piéton) et renvoie la route brute (routes[0] de la réponse).
    """
    url= f"{BASE_URL}/routed-foot/route/v1/foot/{_point_osrm(a)};{_point_osrm(b)}"
    PARAMS = {"steps": "true", "overview": "full", "geometries": "geojson"}

    r = requests.get(url,headers=HEADERS, params=PARAMS, timeout=TIMEOUT)
    r.raise_for_status()
    data = r.json()

    if data["code"] != "Ok" or data["routes"]==[] :
        raise ValueError("Aucun trajet à pieds")
    else :
        return data["routes"][0]


def _sections(route):
    """
    Transforme les steps OSRM en liste de sections (forme du type GraphQL `Section`).
    """
    sections = []

    for step in route["legs"][0]["steps"]:
        if step["distance"] != 0:
            sections.append({"mode": "WALK",
                     "duree": round(step["duration"]),
                     "distance": step["distance"],
                     "nomRue": step["name"] or None,     
                     "trace": [ _point_graphql(c) for c in step["geometry"]["coordinates"] ],
                     "ligne": None, "arretDepart": None, "arretArrivee": None,})
    return sections


def marche(a, b, heure_depart):
    """
    Trajet à pied de a vers b.
    heure_depart : un objet datetime (PAS une chaîne).
    Renvoie un dict de la forme du type `Trajet`.
    Utilisée aussi par clients/velib.py (A -> station et station -> B).
    """
    route = _route(a, b)

    duree = round(route["duration"])
    heure_arrivee = heure_depart + timedelta(seconds=duree)

    return ({
        "mode": "WALK",
        "heureDepart": heure_depart.isoformat(),
        "heureArrivee": heure_arrivee.isoformat(),
        "duree": duree,
        "sections": _sections(route),
      })




if __name__ == "__main__":

    notre_dame = {"lat": 48.8530, "lon": 2.3499}
    tour_eiffel = {"lat": 48.8584, "lon": 2.2945}
    t = marche(notre_dame, tour_eiffel, datetime.now())
    print(t["duree"] // 60, "min,", len(t["sections"]), "sections"if len(t["sections"])>1 else "section")
    for s in t["sections"]:
        print(f'{str(s["nomRue"]):<35}')

