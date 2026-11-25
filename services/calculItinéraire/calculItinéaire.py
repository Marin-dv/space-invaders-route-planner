import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  #project root

from utils.utils import dist_point_line, midpoint_gps_coords, distance_m
from .utils.utils import dist_point_line, midpoint_gps_coords, distance_m
from flask import Flask, request, jsonify, make_response
import json
from werkzeug.exceptions import NotFound
from pymongo import MongoClient
from bson.json_util import dumps
import urllib
from flask_jwt_extended import create_access_token, get_jwt, get_jwt_identity, JWTManager, jwt_required, set_access_cookies
from pymongo import MongoClient
from bson.json_util import dumps


app = Flask(__name__)
app.config["JWT_SECRET_KEY"] = "super-secret"
app.config["JWT_TOKEN_LOCATION"] = ["headers", "cookies"]
app.config["JWT_COOKIE_SECURE"] = False
app.config["JWT_COOKIE_CSRF_PROTECT"] = False
jwt = JWTManager(app)

PORT = 3200
HOST = '0.0.0.0'

#find coordinates of the n best spaceInvaders to go through
#finds the coords one by one, looks for the smallest deviation from the previous route 
#and chooses that spaceInvader
#initially: nbInvadersLeftToSelect = nbSpaceInvaders
#allInvaders = Invadersincircle
#routes= [(lat1, long1), (lat2, long2)]
#allInvaders is a list of GPS coordinates
def find_route(allInvaders, route, nbInvadersLeftToSelect):
    if nbInvadersLeftToSelect == 0 or len(allInvaders)==0:
        return route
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
    del(allInvaders[indexInvader])
    return find_route(allInvaders, route, nbInvadersLeftToSelect-1)
    #find the smallest deviation between all i i+1 potential new sections

#set a list of invaders as found
@app.route("/done/<userid>", methods=['POST'])
@jwt_required
def done(userid):
    current_user = get_jwt_identity()
    if current_user == userid or get_jwt().get("admin", False):
        req = request.get_json()
        invaders_found = req["invaders_found"]
        payload= {
            "invaders_found": invaders_found
        }
        response = urllib.request.Request(f"http://127.0.0.1:3202/account/{current_user}", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method='PUT')
        return jsonify(response)
    return jsonify(jsonify({"error":"Action not authorized"}),403)


# root message
@app.route("/travel", methods=['GET'])
def travel():
    req = request.get_json()
    startLat = req["startLat"]
    startLong = req["startLong"]
    endLat = req["endLat"]
    endLong = req["endLong"]
    nbSpaceInvaders = req["nbSpaceInvaders"]
    if not startLat or not startLong or not endLat or not endLong or not nbSpaceInvaders:
        return make_response(jsonify({"error":"Missing params"}),500)
    midPoint = midpoint_gps_coords((startLat, startLong), (endLat, endLong))
    radius = distance_m(midPoint, (startLat, startLong))
    payload = {
            "lat": midPoint[0],
            "lon": midPoint[1],
            "rayon": radius
        }
    spaceInvaders = urllib.request.Request("http://127.0.0.1:3201/inCircle", data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"}, method='GET')
    
    spaceInvadersCoords = [(i["lat"], i["long"]) for i in spaceInvaders["spaceInvaders"]]
    route = find_route(spaceInvadersCoords, [(startLat, startLong), (endLat, endLong)], nbSpaceInvaders)
    return jsonify(route)

if __name__ == "__main__":
    #p = sys.argv[1]
    print("Server running in port %s"%(PORT))
    app.run(host=HOST, port=PORT)