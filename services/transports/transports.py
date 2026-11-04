from ariadne import graphql_sync, make_executable_schema, load_schema_from_path, ObjectType, QueryType, MutationType
from flask import Flask, render_template, request, jsonify, make_response
import json
from werkzeug.exceptions import NotFound
import os

from bson.json_util import dumps

import resolvers as r

with open('{}/data/transports.json'.format("."), "r") as jsf:
   bookings = json.load(jsf)["transports"]


PORT = 3203
HOST = '0.0.0.0'
app = Flask(__name__)



type_defs = load_schema_from_path('transports.graphql')
query = QueryType()
mutation = MutationType()
schema = make_executable_schema(type_defs, query, mutation)

# root message
@app.route("/", methods=['GET'])
def home():
    return make_response("<h1 style='color:blue'>Welcome to the transports service!</h1>",200)

# graphql entry points
@app.route('/graphql', methods=['POST'])
@jwt_required()
def graphql_server():
    data = request.get_json()
    success, result = graphql_sync(
                        schema,
                        data,
                        context_value={"identity": current_user if current_user else None},
                        debug=app.debug
                    )
    status_code = 200 if success else 400
    return jsonify(result), status_code

if __name__ == "__main__":
    print("Server running in port %s"%(PORT))
    app.run(host=HOST, port=PORT)
