"""Device-only JWT verification and minimal read-only energy payload."""
import os
import math
from functools import lru_cache
from urllib.parse import urlsplit
from live_api import snapshot

METRICS = ("solar","home","battery","battery_soc","grid_import","grid_export")

@lru_cache(maxsize=4)
def keys(issuer):
    from jwt import PyJWKClient
    return PyJWKClient(issuer + "/cdn-cgi/access/certs", lifespan=300, timeout=5)

def authorized(token):
    issuer = os.getenv("TV_ACCESS_ISSUER", "").rstrip("/")
    audience = os.getenv("TV_ACCESS_AUDIENCE", "")
    client = os.getenv("TV_ACCESS_CLIENT_ID", "")
    human_audience = os.getenv("CF_ACCESS_AUDIENCE", "")
    if not issuer or not audience or not client or audience == human_audience or not token or len(token)>16384:
        return False
    try:
        parsed = urlsplit(issuer)
        if (parsed.scheme != "https" or not parsed.hostname or
                not parsed.hostname.endswith(".cloudflareaccess.com") or
                parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password):
            return False
        import jwt
        if jwt.get_unverified_header(token).get("alg") != "RS256":
            return False
        key = keys(issuer).get_signing_key_from_jwt(token)
        claims = jwt.decode(token,key.key,algorithms=["RS256"],issuer=issuer,audience=audience,
                            options={"require":["exp","iat","iss","aud","sub"]})
        return (claims.get("common_name") == client and claims.get("sub") == ""
                and not claims.get("email"))
    except Exception:
        return False

def payload():
    data = snapshot()
    result = {}
    for name in METRICS:
        item = data.get("metrics",{}).get(name)
        if isinstance(item,dict):
            value = item.get("value")
            unit = item.get("unit")
            if type(value) in (int,float) and math.isfinite(value) and unit in ("W","kW","MW","%"):
                result[name] = {"value":value,"unit":unit}
    return {"timestamp":data["timestamp"],"metrics":result}
