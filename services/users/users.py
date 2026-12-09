from flask import Flask, request, jsonify, make_response
import json
import os
import time
from flask_jwt_extended import create_access_token, get_jwt, get_jwt_identity, JWTManager, jwt_required, set_access_cookies
from pymongo import MongoClient


app = Flask(__name__)
app.config["JWT_SECRET_KEY"] = "super-secret"
app.config["JWT_TOKEN_LOCATION"] = ["headers", "cookies"]
app.config["JWT_COOKIE_SECURE"] = False
app.config["JWT_COOKIE_CSRF_PROTECT"] = False
jwt = JWTManager(app)

FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:4200")

@app.after_request
def add_auth_cors_headers(response):
    if request.headers.get("Origin") == FRONTEND_ORIGIN:
        response.headers["Access-Control-Allow-Origin"] = FRONTEND_ORIGIN
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type, X-User-Id"
        response.headers["Vary"] = "Origin"
    return response

PORT = 3202
HOST = '0.0.0.0'

client = MongoClient("mongodb://root:example@mongo:27017/?authSource=admin")
db = client["users"]
collection = db["users"]

if collection.count_documents({}) == 0:
   with open('{}/databases/users.json'.format("."), "r") as jsf:
      collection.insert_many(json.load(jsf)["users"])

@app.route("/login", methods=["POST"])
def login():
   requester_id = request.headers.get("X-User-Id")
   user = collection.find_one({"id": requester_id}, {"_id": 0})
   if user:
      #claim admin access if user is admin
      token = create_access_token(identity=str(user['id']), additional_claims={"admin": user["admin"]})
      # token returned both in the body and in a cookie
      resp = make_response(jsonify({"access_token": token}))
      set_access_cookies(resp, token)
      return resp
   else:
      return make_response(jsonify("Wrong username!"), 401)
   
#create user, new users are never admin
@app.route("/signup", methods=['POST'])
def signUp():
   req = request.get_json(silent=True)
   if not req or "id" not in req or "name" not in req:
      return make_response(jsonify({"error":"No Argument Provided"}),500)
   if collection.find_one({"id": str(req["id"])}):
      return make_response(jsonify({"error":"user ID already exists"}),500)
   user = {
      "admin": False,
      "id": req["id"],
      "invaders_found": [],
      "last_active": int(time.time()),
      "name": req["name"]
   }
   collection.insert_one(dict(user))
   return make_response(jsonify(user),200)

@app.route("/", methods=['GET'])
def home():
   return "<h1 style='color:blue'>Welcome to the User service!</h1>"

#get all accounts info
@app.route("/allAccounts", methods=['GET'])
@jwt_required()
def allAccounts():
   if get_jwt().get("admin", False):
      res = make_response(jsonify(list(collection.find({}, {"_id": 0}))),200)
      return res
   return make_response(jsonify({"error":"Action not authorized"}),403)

#get my account info
@app.route("/account/<userid>", methods=['GET'])
@jwt_required()
def get_account(userid):
   current_user = get_jwt_identity()
   if current_user == userid or get_jwt().get("admin", False):
      user = collection.find_one({"id": str(userid)}, {"_id": 0})
      if user:
         return make_response(jsonify(user),200)
      return make_response(jsonify({"error":"User ID not found"}),500)
   return make_response(jsonify({"error":"Action not authorized"}),403)


#update user, only admins can change admin status
@app.route("/account/<userid>", methods=['PUT'])
@jwt_required()
def put_account(userid):
   current_user = get_jwt_identity()
   is_admin = get_jwt().get("admin", False)
   if current_user == userid or is_admin:
      req = request.get_json(silent=True)
      user = collection.find_one({"id": str(userid)}, {"_id": 0})
      if not req:
         return make_response(jsonify({"error":"No Argument Provided"}),500)
      if not user:
         return make_response(jsonify({"error":"user ID not found"}),500)
      newvalues = {"last_active": int(time.time())}
      if "name" in req:
         newvalues["name"] = req["name"]
      if "admin" in req and is_admin:
         newvalues["admin"] = req["admin"]
      update = {"$set": newvalues}
      if "invaders_found" in req:
         #add the new invaders to the existing list, without duplicates
         found = req["invaders_found"]
         if not isinstance(found, list):
            found = [found]
         update["$addToSet"] = {"invaders_found": {"$each": found}}
      if collection.update_one({"id": str(userid)}, update).matched_count == 0:
         return make_response(jsonify({"error":"Update failed!"}),500)
      return make_response(jsonify(collection.find_one({"id": str(userid)}, {"_id": 0})),200)
   return make_response(jsonify({"error":"Action not authorized"}),403)


#delete user
@app.route("/account/<userid>", methods=['DELETE'])
@jwt_required()
def delete_account(userid):
   current_user = get_jwt_identity()
   if current_user == userid or get_jwt().get("admin", False):
      user = collection.find_one({"id": str(userid)}, {"_id": 0})
      if user:
         collection.delete_one({"id": str(userid)})
         return make_response(jsonify(user),200)
      return make_response(jsonify({"error":"user ID not found"}),500)
   else: 
      return make_response(jsonify({"error":"Action not authorized"}),403)
   

if __name__ == "__main__":
   print("Server running on port %s" % (PORT))
   app.run(
      host=HOST,
      port=PORT,
      debug=os.getenv("FLASK_DEBUG", False),
      use_reloader=os.getenv("RELOADER_ENABLED", False),
      reloader_type=os.getenv("RELOADER_TYPE", "stat"),
      reloader_interval=int(os.getenv("RELOADER_INTERVAL", "1"))
   )