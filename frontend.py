from flask import Flask, jsonify, redirect, request, session, Blueprint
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
        # TODO: This (during very early testing) currently uses a web request on the server to an endpoint, that then calls another request.
        # This wastes time and defeats the point of the cache. Reorganise and just have this call the function directly.
        # Function should probably to placed into a separate script, but need to investigate how e.g. the cache will work with WSGI threads/workers.
        # handle_data = requests.get(f'{HOSTNAME}/lookup-handle/{escape(did)}').json()
        handle = lookup_handle(did)
        return (
        f"<html><body><h1>Pieces</h1><p>Logged in as {handle}</p>"
        "<form method='POST' action='/post'>"
        "<textarea name='text' maxlength='300' required></textarea>"
        "<button type='submit'>Post</button></form>"
        "<form method='POST' action='/logout'><button type='submit'>Log out</button></form>"
        "</body></html>"
    )