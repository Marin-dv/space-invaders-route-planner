from flask import jsonify, make_response
from pymongo import MongoClient
import os

import requests


def resolve_idfm_transports(, info):
  return 