// Browser-side counterpart to lookups.py: resolve a DID to its handle, then verify
// the handle points back to the same DID (bidirectional check).
//
//   import { lookupHandle } from '/static/handle-lookup.js';
//   const handle = await lookupHandle('did:plc:...');   // "alice.example.com", or null
//
// Steps:
//   1. DID  -> DID document   (did:plc via plc.directory, did:web via /.well-known/did.json)
//   2. DID document -> claimed handle (first at:// entry in alsoKnownAs)
//   3. claimed handle -> DID  (DNS TXT _atproto.<handle> via DNS-over-HTTPS,
//                              falling back to https://<handle>/.well-known/atproto-did)
//   4. Only trust the handle if step 3 returns exactly the DID we started with.
//
// A browser can't make raw DNS queries, so step 3 uses a DoH resolver. That means the
// DoH provider sees which handles you look up, and you are trusting it for DNS answers.

const TIMEOUT_MS = 5000;
const HANDLE_TTL = 600;  // seconds to keep a verified handle (same as lookups.py)
const FAILURE_TTL = 60;  // seconds before retrying after a failed lookup

const PLC_DIRECTORY = 'https://plc.directory';
const DOH_ENDPOINT = 'https://cloudflare-dns.com/dns-query';

const DID_RE = /^did:(?:plc:[a-z2-7]{24}|web:[a-zA-Z0-9._%-]+)$/;
const HOST_RE = /^[a-z0-9.-]+(?::\d{1,5})?$/i;
const HANDLE_RE = /^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?$/;
const RESERVED_TLDS = new Set(['alt', 'arpa', 'example', 'internal', 'invalid', 'local', 'localhost', 'onion']);

class ConflictError extends Error {}

async function fetchChecked(url, init = {}) {
  const res = await fetch(url, {
    ...init,
    signal: AbortSignal.timeout(TIMEOUT_MS),
    referrerPolicy: 'no-referrer',  // don't tell third-party servers which page is asking
  });
  if (!res.ok) throw new Error(`${url} -> HTTP ${res.status}`);
  return res;
}

// --- Step 1: DID -> DID document ---------------------------------------------

async function resolveDidDoc(did) {
  if (!DID_RE.test(did)) throw new Error('unsupported or malformed DID');

  let url;
  if (did.startsWith('did:plc:')) {
    url = `${PLC_DIRECTORY}/${did}`;
  } else {
    // did:web: host only (atproto doesn't allow path segments); a port is percent-encoded (%3A).
    const host = decodeURIComponent(did.slice('did:web:'.length));
    if (!HOST_RE.test(host)) throw new Error('bad did:web host');  // blocks "%2F" path smuggling
    url = `https://${host}/.well-known/did.json`;
  }

  const doc = await (await fetchChecked(url)).json();
  if (doc?.id !== did) throw new Error('DID document id does not match the requested DID');
  return doc;
}

// --- Step 2: DID document -> claimed handle ----------------------------------

function claimedHandle(doc) {
  const aka = Array.isArray(doc.alsoKnownAs) ? doc.alsoKnownAs : [];
  const entry = aka.find((v) => typeof v === 'string' && v.startsWith('at://'));
  if (!entry) return null;

  const handle = entry.slice('at://'.length).toLowerCase();
  if (handle.length > 253 || !HANDLE_RE.test(handle)) return null;
  if (RESERVED_TLDS.has(handle.slice(handle.lastIndexOf('.') + 1))) return null;
  return handle;
}

// --- Step 3: handle -> DID ---------------------------------------------------

async function resolveViaDns(handle) {
  const name = encodeURIComponent(`_atproto.${handle}`);
  const res = await fetchChecked(`${DOH_ENDPOINT}?name=${name}&type=TXT`, {
    headers: { accept: 'application/dns-json' },
  });
  const body = await res.json();

  const dids = new Set();
  for (const answer of body.Answer ?? []) {
    if (answer.type !== 16) continue;  // TXT only (skips CNAME entries in the chain)
    // TXT data arrives quoted; long records are split into "chunk" "chunk".
    const txt = String(answer.data).replace(/"\s+"/g, '').replace(/^"|"$/g, '').trim();
    if (txt.startsWith('did=')) dids.add(txt.slice('did='.length));
  }
  if (dids.size > 1) throw new ConflictError(`conflicting _atproto TXT records for ${handle}`);
  return dids.size === 1 ? [...dids][0] : null;
}

async function resolveViaHttps(handle) {
  // Note: this can fail in a browser even for a valid handle if the server doesn't send CORS headers.
  const res = await fetchChecked(`https://${handle}/.well-known/atproto-did`, { cache: 'no-store' });
  const text = (await res.text()).trim();
  if (text.length > 2048) throw new Error('well-known response too large');
  return text || null;
}

async function resolveHandle(handle) {
  try {
    const did = await resolveViaDns(handle);
    if (did) return did;
  } catch (err) {
    if (err instanceof ConflictError) throw err;  // ambiguous DNS is a failure, not a reason to fall back
  }
  return resolveViaHttps(handle);
}

// --- Step 4: bidirectional check ---------------------------------------------

async function verifiedHandle(did) {
  const doc = await resolveDidDoc(did);
  const claimed = claimedHandle(doc);
  if (!claimed) return null;
  const resolvedDid = await resolveHandle(claimed);
  return resolvedDid === did ? claimed : null;
}

// --- Public API with cache ---------------------------------------------------

const cache = new Map();     // did -> { handle: string|null, expires: ms (performance.now) }
const inflight = new Map();  // did -> Promise, so concurrent calls share one lookup

/** Return the verified handle for a DID, or null if it can't be resolved/verified. */
export function lookupHandle(did) {
  const hit = cache.get(did);
  if (hit && hit.expires > performance.now()) return Promise.resolve(hit.handle);
  if (inflight.has(did)) return inflight.get(did);

  const promise = (async () => {
    let handle = null;
    try {
      handle = await verifiedHandle(did);
    } catch (err) {
      console.warn(`Handle lookup failed for ${did}:`, err);
    }
    const ttl = handle ? HANDLE_TTL : FAILURE_TTL;
    cache.set(did, { handle, expires: performance.now() + ttl * 1000 });
    return handle;
  })().finally(() => inflight.delete(did));

  inflight.set(did, promise);
  return promise;
}