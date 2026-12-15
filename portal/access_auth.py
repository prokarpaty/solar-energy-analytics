"""Validate a Cloudflare Access human identity for privileged HA portal settings."""
import os
from functools import lru_cache
from urllib.parse import urlsplit

@lru_cache(maxsize=4)
def signing_keys(issuer):
    from jwt import PyJWKClient
    return PyJWKClient(issuer+"/cdn-cgi/access/certs", lifespan=300, timeout=5)

def verify_token(token):
    issuer = os.getenv("CF_ACCESS_ISSUER","").rstrip("/")
    audience = os.getenv("CF_ACCESS_AUDIENCE","")
    if not token or not isinstance(token,str) or len(token)>16384 or not issuer or not audience:
        return None
    try:
        parsed=urlsplit(issuer)
        if (parsed.scheme!="https" or not parsed.hostname or
            not parsed.hostname.endswith(".cloudflareaccess.com") or
            parsed.username or parsed.password or parsed.port or parsed.path or parsed.query or parsed.fragment):
            return None
        import jwt
        if jwt.get_unverified_header(token).get("alg")!="RS256":
            return None
        key=signing_keys(issuer).get_signing_key_from_jwt(token)
        claims=jwt.decode(token,key.key,algorithms=["RS256"],audience=audience,issuer=issuer,
                          options={"require":["exp","iat","iss","aud","sub"]})
        email=claims.get("email")
        if not isinstance(email,str) or not email or len(email)>254 or not claims.get("sub") or claims.get("common_name"):
            return None
        return {"email":email,"expires_at":claims["exp"]}
    except Exception:
        return None

def same_origin(handler):
    origin=os.getenv("PORTAL_PUBLIC_ORIGIN","")
    return (origin.startswith("https://") and handler.headers.get("Origin")==origin
            and handler.headers.get("X-Solar-Admin-Action")=="1"
            and handler.headers.get("Sec-Fetch-Site","same-origin") in ("same-origin","none"))
