"""Same-origin cookie authentication for the messaging app tutorial."""

import hashlib
import hmac
import logging
import re
import secrets
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

from aio_pika.exceptions import AMQPException
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, SecretStr, field_validator
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, PyMongoError
from redis.exceptions import RedisError

from backend.config import (
    APP_HEADER_VALUE,
    COOKIE_SECURE,
    MONGO_DB,
    MONGO_URI,
    SESSION_COOKIE_NAME,
    SESSION_LIFETIME_SECONDS,
    SESSION_SECRET,
)
from backend.rabbitmq_client import close_rabbitmq, connect_rabbitmq
from backend.rabbitmq_producer import publish_user_registered
from backend.redis_client import close_redis_connection, redis_client

logger = logging.getLogger(__name__)

# --------------------------------------------------
# 1. DATABASE CONFIGURATION
# --------------------------------------------------

client = MongoClient(
    MONGO_URI,
    serverSelectionTimeoutMS=4000,
    connect=False,
)

db = client[MONGO_DB]

hasher = PasswordHasher()
dummy_hash = hasher.hash(secrets.token_urlsafe(32))

secure = COOKIE_SECURE

lifetime = SESSION_LIFETIME_SECONDS
cookie = SESSION_COOKIE_NAME


# --------------------------------------------------
# 2. COMMON FUNCTIONS
# --------------------------------------------------


def now():
    return datetime.now(UTC)


def digest(token):
    if SESSION_SECRET:
        return hmac.new(
            SESSION_SECRET.encode(), token.encode(), hashlib.sha256
        ).hexdigest()
    return hashlib.sha256(token.encode()).hexdigest()


def revoke(request):
    token = request.cookies.get(cookie)

    if token:
        db.sessions.delete_one({"_id": digest(token)})


# --------------------------------------------------
# 3. APPLICATION LIFECYCLE
# --------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Existing MongoDB indexes
    db.users.create_index("username", unique=True)
    db.sessions.create_index("expires_at", expireAfterSeconds=0)

    # Check Redis connection during startup
    try:
        redis_client.ping()
    except RedisError:
        client.close()
        raise RuntimeError("Redis connection failed")

    # Connect to RabbitMQ on startup (non-fatal if broker is unavailable)
    try:
        await connect_rabbitmq()
    except (AMQPException, OSError, TimeoutError, RuntimeError):
        logger.warning(
            "RabbitMQ unavailable during startup; event publishing will retry on demand."
        )

    yield

    # Close connections during shutdown
    await close_rabbitmq()
    close_redis_connection()
    client.close()


app = FastAPI(title="Message app", lifespan=lifespan)


# --------------------------------------------------
# 4. REQUEST HEADER SECURITY MIDDLEWARE
# --------------------------------------------------


@app.middleware("http")
async def protect(request: Request, call_next):

    # Every POST request must contain the expected X-App header.
    if request.method == "POST" and request.headers.get("X-App") != APP_HEADER_VALUE:
        return JSONResponse({"detail": "Missing X-App header."}, status_code=403)

    response = await call_next(request)

    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"

    return response


# --------------------------------------------------
# 5. EXCEPTION HANDLERS
# --------------------------------------------------


@app.exception_handler(RequestValidationError)
async def invalid(request: Request, error: RequestValidationError):

    # Do not expose raw input because it may contain passwords.
    return JSONResponse(
        {"detail": "Check the required fields and their lengths."}, status_code=422
    )


@app.exception_handler(PyMongoError)
async def unavailable(request: Request, error: PyMongoError):

    return JSONResponse(
        {"detail": "Database unavailable. Please retry."}, status_code=503
    )


@app.exception_handler(RedisError)
async def redis_unavailable(request: Request, error: RedisError):
    return JSONResponse(
        {"detail": "Redis unavailable. Please retry."},
        status_code=503,
    )


# --------------------------------------------------
# 6. PYDANTIC MODELS / REQUEST VALIDATION
# --------------------------------------------------


class Username(BaseModel):
    username: str = Field(pattern=r"^[a-z0-9_]{3,30}$")

    @field_validator("username", mode="before")
    @classmethod
    def normalize(cls, value):

        return value.strip().lower() if isinstance(value, str) else value


class Credentials(Username):
    password: SecretStr = Field(min_length=1, max_length=128)


class Signup(Credentials):
    password: SecretStr = Field(min_length=15, max_length=128)

    name: str = Field(min_length=1, max_length=80)

    city: str = Field(min_length=1, max_length=80)

    country: str = Field(min_length=1, max_length=80)

    @field_validator("name", "city", "country", mode="before")
    @classmethod
    def clean(cls, value):

        return value.strip() if isinstance(value, str) else value


# --------------------------------------------------
# 7. RATE LIMITING
# --------------------------------------------------


def limit(request: Request, action: str, maximum: int):
    """
    Count API requests using Redis.
    Each client IP and action gets a separate counter.
    Counters use a fixed one-minute time window.
    """
    stamp = now()
    minute = int(stamp.timestamp()) // 60
    client_ip = request.client.host if request.client else "unknown"
    key = f"rate:{action}:{client_ip}:{minute}"

    # Execute INCR and EXPIRE together.
    # Redis pipeline transaction prevents another command
    # from being interleaved between these two operations.
    with redis_client.pipeline(transaction=True) as pipe:
        pipe.incr(key)
        pipe.expire(key, 120)
        count, _ = pipe.execute()

    if count > maximum:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Try again in a minute.",
        )


# --------------------------------------------------
# 8. USERNAME AVAILABILITY
# --------------------------------------------------


@app.get("/api/available")
def available(request: Request, username: str):
    # Apply Redis rate limiting.
    limit(request, "check", 90)

    username = username.strip().lower()

    if not re.fullmatch(r"[a-z0-9_]{3,30}", username):
        raise HTTPException(422, "Invalid username.")

    # Create a unique cache key.
    cache_key = f"username:available:{username}"

    # 1. Check Redis first.
    cached_value = redis_client.get(cache_key)
    if cached_value is not None:
        return {
            "available": cached_value == "1",
            "cache": "hit",
        }

    # 2. Cache miss: check MongoDB.
    user = db.users.find_one(
        {"username": username},
        {"_id": 1},
    )
    is_available = user is None

    # 3. Store result in Redis for 30 seconds.
    redis_client.setex(
        cache_key,
        30,
        "1" if is_available else "0",
    )

    return {
        "available": is_available,
        "cache": "miss",
    }


# --------------------------------------------------
# 9. USER SIGNUP
# --------------------------------------------------


@app.post("/api/signup", status_code=201)
async def signup(
    data: Signup, request: Request, x_app: str = Header(..., alias="X-App")
):

    limit(request, "signup", 8)

    user = data.model_dump(exclude={"password"})

    user["password_hash"] = hasher.hash(data.password.get_secret_value())

    user["created_at"] = now()

    try:
        result = db.users.insert_one(user)

    except DuplicateKeyError:
        raise HTTPException(409, "Username taken. Choose another one.")

    # Remove cached username availability after successful signup.
    cache_key = f"username:available:{data.username}"
    try:
        redis_client.delete(cache_key)
    except RedisError:
        logger.exception("Failed to invalidate username availability cache")

    try:
        await publish_user_registered(
            user_id=str(result.inserted_id),
            username=data.username,
        )
    except (AMQPException, OSError, TimeoutError, RuntimeError):
        logger.exception("Failed to publish user registration event")

    return {"username": data.username}


# --------------------------------------------------
# 10. USER LOGIN / SIGNIN
# --------------------------------------------------


@app.post("/api/signin")
def signin(
    data: Credentials,
    request: Request,
    response: Response,
    x_app: str = Header(..., alias="X-App"),
):

    limit(request, "signin", 12)

    user = db.users.find_one({"username": data.username})

    try:
        hasher.verify(
            user["password_hash"] if user else dummy_hash,
            data.password.get_secret_value(),
        )

    except VerifyMismatchError:
        user = None

    if not user:
        raise HTTPException(401, "Invalid username or password.")

    # Revoke an existing session before creating a new one.
    revoke(request)

    token = secrets.token_urlsafe(32)

    db.sessions.insert_one(
        {
            "_id": digest(token),
            "user_id": user["_id"],
            "expires_at": now() + timedelta(seconds=lifetime),
        }
    )

    # Set session token in browser cookie.
    response.set_cookie(
        cookie,
        token,
        max_age=lifetime,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )

    return {"name": user["name"], "username": user["username"]}


# --------------------------------------------------
# 11. RESTORE CURRENT USER SESSION
# --------------------------------------------------


@app.get("/api/me")
def me(request: Request):

    token = request.cookies.get(cookie, "")

    session = db.sessions.find_one({"_id": digest(token), "expires_at": {"$gt": now()}})

    if session:
        user = db.users.find_one(
            {"_id": session["user_id"]}, {"_id": 0, "username": 1, "name": 1}
        )

        if user:
            return user

    raise HTTPException(401, "Please sign in again.")


# --------------------------------------------------
# 12. USER LOGOUT
# --------------------------------------------------


@app.post("/api/logout")
def logout(
    request: Request, response: Response, x_app: str = Header(..., alias="X-App")
):

    revoke(request)

    response.delete_cookie(
        cookie, path="/", secure=secure, httponly=True, samesite="lax"
    )

    return {"signed_out": True}


# --------------------------------------------------
# 13. SERVE REACT FRONTEND
# --------------------------------------------------

dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"

if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="react")
