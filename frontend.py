from flask import Flask, jsonify, redirect, request, session, Blueprint
from flask import render_template, current_app
from markupsafe import escape
import os

from lookups import lookup_handle

# Create a flask blueprint for the frontend routes
frontend = Blueprint('frontend', __name__)

HOSTNAME = os.environ.get('HOSTNAME', 'http://localhost:5000')

@frontend.get('/')
def index():
    did = session.get('did')
    if not did:
        return render_template('login.html')
    else:
        handle = lookup_handle(did)
        return render_template('index.html', handle=handle, local_lookups=False, did=did)

@frontend.get('/local')
def index_local():
    did = session.get('did')
    if not did:
        return render_template('login.html')
    else:
        return render_template('index.html', local_lookups=True, did=did)