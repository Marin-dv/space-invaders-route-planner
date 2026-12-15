"""
Pour chaque couple (a, b), dans l'ordre :
    1. calcule les 3 modes (marche, transport, velib) en partant de `heure`
    2. best = le mode qui arrive le plus tôt
    3. heure = best.heureArrivee  -> c'est l'heure de départ du couple suivant
"""
import traceback
from datetime import datetime
from zoneinfo import ZoneInfo

from clients.openstreetmap import marche
from clients.prim import transport
from clients.velib import velib

MODES = {
    "marche": marche,
    "transport": transport,
    "velib": velib,
}


def _calculer(nom, fonction, a, b, heure):
    try:
        return fonction(a, b, heure)
    except Exception:
        print(f"[transports] erreur mode {nom} :")
        traceback.print_exc()
        return None


def resolve_trajet(_, info, couple, depart=None):
    if depart:
        heure = datetime.fromisoformat(depart)
    else:
        heure = datetime.now(ZoneInfo("Europe/Paris")).replace(tzinfo=None, microsecond=0)

    a, b = couple["a"], couple["b"]
    trajets = {nom: _calculer(nom, f, a, b, heure) for nom, f in MODES.items()}

    possibles = [t for t in trajets.values() if t is not None]
    if not possibles:
        raise Exception("Aucun trajet trouvé pour ce couple")

    best = min(possibles, key=lambda t: datetime.fromisoformat(t["heureArrivee"]))
    return {"a": a, "b": b, **trajets, "best": best}
