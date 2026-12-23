import os, time, secrets, hashlib, hmac, threading
from collections import defaultdict, deque
import jwt
from fastapi import HTTPException, Request
from .models import DB, User, Session, JWT_KEY


def hash_password(value):
    salt = secrets.token_hex(16)
    digest = hashlib.scrypt(
        value.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1
    ).hex()
    return "$".join(("scrypt", "16384", salt, digest))


def verify_password(value, encoded):
    _, n, salt, digest = encoded.split("$")
    check = hashlib.scrypt(
        value.encode(), salt=bytes.fromhex(salt), n=int(n), r=8, p=1
    ).hex()
    return hmac.compare_digest(check, digest)


DUMMY = hash_password("constant timing comparison dummy")
attempts = defaultdict(deque)
lock = threading.Lock()


def rate_limit(key):
    current = time.monotonic()
    with lock:
        q = attempts[key]
        while q and q[0] < current - 900:
            q.popleft()
        if len(q) >= 10:
            raise HTTPException(
                429, "Too many sign-in attempts. Try again in 15 minutes."
            )
        q.append(current)
        if len(attempts) > 5000:
            for k in list(attempts):
                if not attempts[k] or attempts[k][-1] < current - 900:
                    attempts.pop(k, None)


def current_user(request: Request):
    try:
        token = jwt.decode(
            request.cookies.get("mc_session", ""),
            JWT_KEY,
            algorithms=["HS256"],
            issuer="medicheck",
            audience="portal",
        )
        with DB() as db:
            session = db.get(Session, token["sid"])
            user = db.get(User, token["sub"])
            if (
                not session
                or session.revoked
                or session.expires <= time.time()
                or not user
                or not user.active
                or session.user != user.id
            ):
                raise ValueError()
            if request.method not in ("GET", "HEAD", "OPTIONS"):
                if not hmac.compare_digest(
                    request.headers.get("X-CSRF-Token", ""), session.csrf
                ):
                    raise HTTPException(
                        403, "Request verification failed. Refresh the page."
                    )
                origin = request.headers.get("origin")
                expected = os.getenv("PUBLIC_ORIGIN")
                if origin and expected and origin != expected:
                    raise HTTPException(403, "Origin is not allowed.")
            return {
                "id": user.id,
                "name": user.name,
                "role": user.role,
                "language": user.language,
                "session": session.id,
                "csrf": session.csrf,
            }
    except HTTPException:
        raise
    except (jwt.PyJWTError, ValueError, KeyError):
        raise HTTPException(401, "Please sign in.")


def require(user, *roles):
    if user["role"] not in roles:
        raise HTTPException(403, "This action is unavailable for your role.")


def public_user(u):
    return {
        k: getattr(u, k)
        for k in (
            "id",
            "username",
            "name",
            "email",
            "dob",
            "sex",
            "role",
            "active",
            "language",
        )
    }
