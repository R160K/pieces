# This script will provide an interface for accessing different types of data storage, whether in memory (cache/redis), a physical database, or perhaps even a client-side store.
# The end goal, once a working option is available, is to store client data on a "private-PDS" service, rather than server-side.
# Session data will probably need to be stored server-side, slightly undermining statelessness (though could explore options to store it locally on the browser, if it can be done securely).
# TODO: (There may be an option in the future to run the client locally or server-side.)
# Caching will also remain server-side.

import json
import redis

from atproto import OAuthSessionData, OAuthStateData

from flask import session

import os

REDIS_HOST = os.getenv('REDIS_HOST', '127.0.0.1')
REDIS_PORT = int(os.getenv('REDIS_PORT', 6379))

class MemoryStore:
    def __init__(self):
        self._data = {}

    def get(self, key):
        return self._data.get(key)

    def set(self, key, value):
        self._data[key] = value


handle_cache = MemoryStore()


# RedisStore class for managing session and state data for atproto in Redis
class RedisStore:
    def __init__(self, r, prefix, data_cls, ttl=None, per_browser=False):
        self._r = r
        self._prefix = prefix
        self._cls = data_cls
        self._ttl = ttl
        self._per_browser = per_browser

    def _make_key(self, key):
        if self._per_browser:
            sid = session.get('sid')
            if sid:
                return f'{self._prefix}:{key}:{sid}'
        return f'{self._prefix}:{key}'

    def get(self, key):
        value = self._r.get(self._make_key(key))
        return self._cls.from_dict(json.loads(value)) if value else None

    def set(self, key, value):
        self._r.set(self._make_key(key), json.dumps(value.to_dict()), ex=self._ttl)

    def delete(self, key):
        self._r.delete(self._make_key(key))

# Connect to Redis server (adjust host and port as needed)
r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, db=0)

# Create RedisStore instances for session and state data
# Enable per_browser=True on session_store
session_store = RedisStore(r, 'oauth-session', OAuthSessionData, per_browser=True)
state_store = RedisStore(r, 'oauth-state', OAuthStateData, ttl=600)