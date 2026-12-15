import sys

from utils import dist_point_line, midpoint_gps_coords, distance_m
from flask import Flask, request, jsonify, make_response
import json
from werkzeug.exceptions import NotFound
from pymongo import MongoClient
from bson.json_util import dumps
import os
import urllib.request
import urllib.error
from flask_jwt_extended import create_access_token, get_jwt, get_jwt_identity, JWTManager, jwt_required, set_access_cookies, verify_jwt_in_request
from pymongo import MongoClient
from bson.json_util import dumps
from datetime import datetime
from zoneinfo import ZoneInfo

app = Flask(__name__)
app.config["JWT_SECRET_KEY"] = "super-secret"
app.config["JWT_TOKEN_LOCATION"] = ["headers", "cookies"]
app.config["JWT_COOKIE_SECURE"] = False
app.config["JWT_COOKIE_CSRF_PROTECT"] = False
jwt = JWTManager(app)

FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:4200")

@app.after_request
def add_frontend_cors_headers(response):
    if request.headers.get("Origin") == FRONTEND_ORIGIN:
        response.headers["Access-Control-Allow-Origin"] = FRONTEND_ORIGIN
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
        response.headers["Vary"] = "Origin"
    return response

#optional transport modes the client can switch on or off (boolean params of /travel, default true),
#named after the fields of the GraphQL "Itineraire" type.
#Walking ("marche") is always allowed: "transport" only returns journeys using public transport and "velib"
#none when both stations are the same, so a short leg between two invaders must be able to fall back to walking.
#On each leg the allowed mode that arrives the earliest is kept.
OPTIONAL_MODES = ("transport", "velib")

PORT = 3200
INVADERS_URL = os.getenv("INVADERS_URL", "http://127.0.0.1:3201")
USERS_URL = os.getenv("USERS_URL", "http://127.0.0.1:3202")
APITRANSPORT_URL = os.getenv("APITRANSPORT_URL", "http://127.0.0.1:3203")
HOST = '0.0.0.0'

#find coordinates of the n best spaceInvaders to go through
#finds the coords one by one, looks for the smallest deviation from the previous route 
#and chooses that spaceInvader
#initially: nbInvadersLeftToSelect = nbSpaceInvaders
#allInvaders = Invadersincircle
#routes= [(lat1, long1), (lat2, long2)]
#allInvaders is a list of GPS coordinates
def find_route(allInvaders, spaceInvadersIDs, route, nbInvadersLeftToSelect, invaderIDs = None):
    if invaderIDs is None:
        invaderIDs = []
    while nbInvadersLeftToSelect > 0 and len(allInvaders) > 0:
        potentialNewRoutes = []
        for j in range(len(route) - 1):
            allRoutes_i_iplusone = []
            for i in range(len(allInvaders)):
                d = dist_point_line(route[j], route[j+1], allInvaders[i])
                allRoutes_i_iplusone.append((d, i, j))
            minRoute = min(allRoutes_i_iplusone, key=lambda t: t[0])
            #minRoute is the smallest deviation for the section j j+1 of the current route
            #potentialNewRoutes format: [(distance, invaderIndex, segmentIndex)]
            potentialNewRoutes.append(minRoute)
        minRouteTotal = min(potentialNewRoutes, key=lambda t: t[0])
        (_, indexInvader, indexSegment) = minRouteTotal
        #insert chosen invader into the route (in place), then remove it from AllInvaders
        route.insert(indexSegment+1, allInvaders[indexInvader])
        invaderIDs.append(spaceInvadersIDs[indexInvader])
        del(allInvaders[indexInvader])
        del(spaceInvadersIDs[indexInvader])
        nbInvadersLeftToSelect -= 1
    return (route, invaderIDs)

#set a list of invaders as found
@app.route("/done/<userid>", methods=['POST'])
@jwt_required()
def done(userid):
    current_user = get_jwt_identity()
    if current_user == userid or get_jwt().get("admin", False):
        req = request.get_json(silent=True)
        if not req or "invaders_found" not in req:
            return make_response(jsonify({"error":"Missing params"}),400)
        payload = {"invaders_found": req["invaders_found"]}
        put = urllib.request.Request(
            f"{USERS_URL}/account/{userid}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json",
                     #forward the credentials, whether the JWT came in a header or in a cookie
                     "Authorization": request.headers.get("Authorization", ""),
                     "Cookie": request.headers.get("Cookie", "")},
            method='PUT')
        try:
            with urllib.request.urlopen(put) as resp:
                return make_response(jsonify(json.load(resp)), resp.status)
        except urllib.error.HTTPError as e:
            return make_response(e.read(), e.code, {"Content-Type": "application/json"})
    return make_response(jsonify({"error":"Action not authorized"}),403)


# root message
@app.route("/travel", methods=['POST'])
def travel():
    req = request.get_json(silent=True)
    if not req:
        return make_response(jsonify({"error":"Missing params 1"}),400)
    try:
        startLat = req["startLat"]
        startLong = req["startLong"]
        endLat = req["endLat"]
        endLong = req["endLong"]
        nbSpaceInvaders = req["nbSpaceInvaders"]
        #optional modes, switched on unless the client sends false
        allowedModes = ["marche"]
        for mode in OPTIONAL_MODES:
            enabled = req.get(mode, True)
            if not isinstance(enabled, bool):
                return make_response(jsonify({"error":"'%s' must be true or false" % mode}),400)
            if enabled:
                allowedModes.append(mode)
        if None in [startLat, startLong, endLat, endLong, nbSpaceInvaders]:
            return make_response(jsonify({"error":"Missing params 2"}),400)
        #accept numbers or strings, with a dot or a comma as decimal separator
        startLat, startLong, endLat, endLong = (
            float(str(v).replace(",", ".")) for v in (startLat, startLong, endLat, endLong))
        nbSpaceInvaders = int(str(nbSpaceInvaders))
        if nbSpaceInvaders < 0:
            raise ValueError("nbSpaceInvaders must be positive")
        midPoint = midpoint_gps_coords((startLat, startLong), (endLat, endLong))
    except (KeyError, TypeError, ValueError):
        return make_response(jsonify({"error":"Missing or invalid params"}),400)
    radius = distance_m(midPoint, (startLat, startLong))
    payload = {
            "lat": midPoint[0],
            "lon": midPoint[1],
            "rayon": radius
        }
    invadersReq = urllib.request.Request(f"{INVADERS_URL}/invaders/inCircle", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method='POST')
    try:
        with urllib.request.urlopen(invadersReq) as resp:
            spaceInvaders = json.load(resp)
    except urllib.error.URLError as e:
        return make_response(jsonify({"error":"Invaders service unavailable: %s" % e}),502)
    #enleve les spaces invaders deja trouves (lus dans la base users) si l'utilisateur est authentifie
    verify_jwt_in_request(optional=True)
    userid = get_jwt_identity()
    if userid:
        accountReq = urllib.request.Request(
            f"{USERS_URL}/account/{userid}",
            headers={"Authorization": request.headers.get("Authorization", ""),
                     "Cookie": request.headers.get("Cookie", "")},
            method='GET')
        try:
            with urllib.request.urlopen(accountReq) as resp:
                invadersFound = set(json.load(resp).get("invaders_found", []))
        except urllib.error.HTTPError as e:
            return make_response(e.read(), e.code, {"Content-Type": "application/json"})
        except urllib.error.URLError as e:
            return make_response(jsonify({"error":"Users service unavailable: %s" % e}),502)
        spaceInvaders = [i for i in spaceInvaders if i["id"] not in invadersFound]
    spaceInvadersCoords = [(i["lat"], i["lon"]) for i in spaceInvaders]
    spaceInvadersIDs = [i["id"] for i in spaceInvaders]
    (route, routeInvadersIDs) = find_route(spaceInvadersCoords, spaceInvadersIDs, [(startLat, startLong), (endLat, endLong)], nbSpaceInvaders)
    trajetFields = """
                mode
                heureDepart
                heureArrivee
                duree
                attente
                sections {
                    mode
                    duree
                    distance
                    trace { lat lon }
                    nomRue
                    ligne
                    arretDepart
                    arretArrivee
                }
    """
    query = """
    query Trajet($couple: CoupleInput!, $depart: String) {
        trajet(couple: $couple, depart: $depart) {
            %s
        }
    }
    """ % "\n".join("%s { %s }" % (mode, trajetFields) for mode in allowedModes)
    finalRoute = []
    depart = datetime.now(ZoneInfo("Europe/Paris")).replace(tzinfo=None, microsecond=0).isoformat()
    for i in range(len(route) - 1):
        a, b = route[i], route[i+1]
        couple = {"a": {"lat": a[0], "lon": a[1]}, "b": {"lat": b[0], "lon": b[1]}}
        payload = {"query": query, "variables": {"couple": couple, "depart": depart}}
        finalRouteReq = urllib.request.Request(f"{APITRANSPORT_URL}/graphql", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method='POST')
        try:
            with urllib.request.urlopen(finalRouteReq) as resp:
                result = json.load(resp)
        except urllib.error.URLError as e:
            return make_response(jsonify({"error":"API Transports service unavailable: %s" % e}),502)
        if result.get("errors"):
            return make_response(jsonify({"error": result["errors"]}), 502)
        trajet = result["data"]["trajet"]
        candidates = [trajet[mode] for mode in allowedModes if trajet.get(mode)]
        if not candidates:
            return make_response(jsonify({"error": "No route with modes %s for leg %d" % (allowedModes, i + 1)}), 422)
        #the chosen leg is returned under "best", so the shape of the response stays the same for the front
        best = min(candidates, key=lambda t: datetime.fromisoformat(t["heureArrivee"]))
        depart = best["heureArrivee"]
        finalRoute.append({"best": best})
        
    return jsonify({"route": finalRoute, "invaderIDs": routeInvadersIDs})
if __name__ == "__main__":
    #p = sys.argv[1]
    print("Server running in port %s"%(PORT))
    app.run(host=HOST, port=PORT)