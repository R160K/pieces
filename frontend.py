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
        return("<html><body><h1>Pieces</h1><form method='POST' action='/login'><input name='handle' placeholder='Enter your handle'><button type='submit'>Login</button></form></body></html>")
    else:
        handle = lookup_handle(did)
        return render_template('index.html', handle=handle, local_lookups=False, did=did)
    #     return (
    #     f"<html><body><h1>Pieces</h1><p>Logged in as {escape(handle)}</p>"
    #     "<form method='POST' action='/post'>"
    #     "<textarea name='text' maxlength='300' required></textarea>"
    #     "<button type='submit'>Post</button></form>"
    #     "<form method='POST' action='/logout'><button type='submit'>Log out</button></form>"
    #     "</body></html>"
    # )

@frontend.get('/local')
def index_local():
    did = session.get('did')
    if not did:
        return("<html><body><h1>Pieces</h1><form method='POST' action='/login'><input name='handle' placeholder='Enter your handle'><button type='submit'>Login</button></form></body></html>")
    else:
        return render_template('index.html', local_lookups=True, did=did)