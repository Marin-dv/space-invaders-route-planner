"""
Resolvers GraphQL du service transports.

Query :
    trajets(couples: [CoupleInput!]!, depart: String): [Itineraire!]!

Pour chaque couple (a, b), dans l'ordre :
    1. calcule les 3 modes (marche, transport, velib) en partant de `heure`
    2. best = le mode qui arrive le plus tôt
    3. heure = best.heureArrivee  -> c'est l'heure de départ du couple suivant
"""
import traceback
from datetime import datetime

from clients.openstreetmap import marche
from clients.prim import transport
from clients.velib import velib

MODES = {
    "marche": marche,
    "transport": transport,
    "velib": velib,
}


def _calculer(nom, fonction, a, b, heure):
    """
    Appelle un client. S'il plante (API en panne, clé refusée, timeout...),
    on renvoie None pour CE mode : les autres modes continuent de répondre.
    """
    try:
        return fonction(a, b, heure)
    except Exception:
        print(f"[transports] erreur mode {nom} :")
        traceback.print_exc()
        return None


def resolve_trajets(_, info, couples, depart=None):
    if depart:
        heure = datetime.fromisoformat(depart)
    else:
        heure = datetime.now().replace(microsecond=0)

    resultats = []
    for i, couple in enumerate(couples, start=1):
        a, b = couple["a"], couple["b"]

        trajets = {nom: _calculer(nom, f, a, b, heure) for nom, f in MODES.items()}

        possibles = [t for t in trajets.values() if t is not None]
        if not possibles:
            # Sans aucun trajet, on ne connaît pas l'heure d'arrivée en b :
            # impossible de calculer les couples suivants.
            raise Exception(f"Aucun trajet trouvé pour le couple n°{i}")

        best = min(possibles, key=lambda t: datetime.fromisoformat(t["heureArrivee"]))

        resultats.append({"a": a, "b": b, **trajets, "best": best})

        heure = datetime.fromisoformat(best["heureArrivee"])

    return resultats
