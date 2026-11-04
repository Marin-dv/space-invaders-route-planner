import os
import json
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent.parent / ".env")

URL = "https://prim.iledefrance-mobilites.fr/marketplace/computedroutes"
HEADERS = {"apikey": os.environ["api_key"], "Content-Type": "application/json"}
PARAMS = {"instructions": "true", "geometry": "true", "elevations": "false", "singleResult": "false"}

#faire que l'utilisateur puisse mettre les waypoints et le type de vélo (electrique ou pas) dans le body

body={}


r = requests.post(URL, headers=HEADERS, params=PARAMS, json=body, timeout=10)
r.raise_for_status()
data = r.json()

# Sauvegarde brute pour inspecter la structure
with open(Path(__file__).parent / "geovelo.json", "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)