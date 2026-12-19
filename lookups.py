# This script will contain methods for server-side lookups (e.g. for handles, usernames, etc.)
# TODO: A decision will have to be made about the balance between server-side lookups and client-side lookups. Resource use and speed of response will have to be weighed against each other.

import stores

from atproto_identity.resolver import IdResolver

from flask import session, current_app

import time
from markupsafe import escape

# --- Handle lookup -----------------------------------------------------------
# A DID is the permanent identifier; the handle is a changeable, human-friendly
# name that the DID document *claims*. To trust it we resolve the claimed handle
# back to a DID (via DNS / HTTPS) and check that it matches (bidirectional check).

# TODO: Work out a sustainable caching strategy for handle lookups. Currently this is just a simple in-memory cache, which will be lost on server restart and doesn't scale across multiple workers. Could use Redis or similar for a more robust solution.

_resolver = IdResolver(timeout=5)  # 10 minutes cache for DNS/HTTPS lookups

HANDLE_TTL = 600  # seconds to keep a verified handle
FAILURE_TTL = 60  # seconds before retrying after a failed lookup

_handle_cache = {}  # did -> (handle or None, expires_at)


def lookup_handle(did):
    """Return the verified handle for a DID, or None if it can't be resolved/verified."""
    cached = _handle_cache.get(did)
    if cached and cached[1] > time.monotonic():
        return cached[0]

    handle = None
    try:
        claimed = _resolver.did.resolve_atproto_data(did).handle
        if claimed and _resolver.handle.resolve(claimed) == did:
            handle = claimed
    except Exception:
        current_app.logger.exception('Handle lookup failed for %s', did)

    ttl = HANDLE_TTL if handle else FAILURE_TTL
    _handle_cache[did] = (handle, time.monotonic() + ttl)
    return handle