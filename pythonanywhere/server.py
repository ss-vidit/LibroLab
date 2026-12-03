#!/usr/bin/env python3
"""LibroLab's dependency-free local API.

Run this behind HTTPS before exposing it beyond a trusted development network.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import socket
import sqlite3
import sys
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit


ROOT = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("LIBROLAB_DATA_DIR", ROOT / "data")).resolve()
DB_PATH = DATA_DIR / "librolab.sqlite3"
MEDIA_DIR = DATA_DIR / "uploads"
MAX_BODY_BYTES = 8 * 1024 * 1024
MAX_IMAGE_BYTES = 1_500_000
MAX_LISTING_PHOTOS = 3
MAX_LISTINGS_PER_WEEK = 5
MAX_NEW_CHATS_PER_DAY = 5
LISTING_LIFETIME = timedelta(days=30)
SESSION_LIFETIME = timedelta(days=30)
SCRYPT_N = 2 ** 16
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_MAX_MEMORY = 256 * 1024 * 1024
EMAIL_RE = re.compile(r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$")
ID_RE = re.compile(r"^[a-f0-9]{32}$")
MEDIA_RE = re.compile(r"^([a-f0-9]{32})\.(jpg|png|webp)$")
PHOTO_RE = re.compile(r"^data:image/(jpeg|png|webp);base64,([A-Za-z0-9+/=]+)$")
CATEGORIES = {"Academic", "Fiction", "Self-help", "Non-fiction", "Comics", "Children", "Business", "Design", "Other"}
CONDITIONS = {"Like new", "Good", "Fair", "Heavily used", "Worn"}
FULFILLMENTS = {"pickup", "delivery", "both"}
ALLOWED_CITIES = ("Pune", "Mathura", "Ranchi", "Bhubaneswar")
PALETTES = [
    ["#d98fa3", "#a85d77"],
    ["#5b8fd9", "#33569b"],
    ["#e0a458", "#b3702b"],
    ["#6fb59a", "#3d7d66"],
    ["#8d7bd6", "#5b4aa3"],
    ["#d9735b", "#a8452e"],
]
_password_hash_slots = threading.BoundedSemaphore(1)


class ApiError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def fail(status: int, message: str) -> None:
    raise ApiError(status, message)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_time(value: datetime | None = None) -> str:
    return (value or utc_now()).isoformat(timespec="microseconds").replace("+00:00", "Z")


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def clean_text(value: object, label: str, minimum: int, maximum: int) -> str:
    if not isinstance(value, str):
        fail(400, f"{label} is required")
    result = value.strip()
    if not minimum <= len(result) <= maximum:
        fail(400, f"{label} must be between {minimum} and {maximum} characters")
    return result


def allowed_city(value: object) -> str:
    city = clean_text(value, "City", 1, 80)
    for candidate in ALLOWED_CITIES:
        if city.casefold() == candidate.casefold():
            return candidate
    fail(400, f"Choose a city from: {', '.join(ALLOWED_CITIES)}")


def email_value(value: object) -> str:
    result = clean_text(value, "Email", 3, 254).lower()
    if not EMAIL_RE.fullmatch(result):
        fail(400, "Enter a valid email address")
    return result


def password_hash(password: str, salt: bytes | None = None) -> str:
    actual_salt = salt or secrets.token_bytes(16)
    with _password_hash_slots:
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=actual_salt,
            n=SCRYPT_N,
            r=SCRYPT_R,
            p=SCRYPT_P,
            dklen=32,
            maxmem=SCRYPT_MAX_MEMORY,
        )
    return "scrypt${}${}${}${}${}".format(
        SCRYPT_N,
        SCRYPT_R,
        SCRYPT_P,
        base64.urlsafe_b64encode(actual_salt).decode("ascii"),
        base64.urlsafe_b64encode(derived).decode("ascii"),
    )


def password_matches(password: str, encoded: str) -> bool:
    try:
        algorithm, n, r, p, salt, expected = encoded.split("$")
        n_i, r_i, p_i = int(n), int(r), int(p)
        # Existing 2^17 hashes stay valid; new accounts use 2^16 for lower latency.
        if algorithm != "scrypt" or n_i not in (2 ** 16, 2 ** 17) or r_i != 8 or p_i != 1:
            return False
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=base64.urlsafe_b64decode(salt),
            n=n_i, r=r_i, p=p_i, dklen=32, maxmem=SCRYPT_MAX_MEMORY,
        )
        candidate = base64.urlsafe_b64encode(derived).decode("ascii")
        return hmac.compare_digest(candidate, expected)
    except (ValueError, TypeError):
        return False


# Verified for unknown accounts so login timing does not reveal registered emails.
_DUMMY_HASH = password_hash("timing-equalization-placeholder")


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def image_bytes(data_url: object) -> tuple[str, bytes]:
    if not isinstance(data_url, str):
        fail(400, "Each photo must be an image")
    match = PHOTO_RE.fullmatch(data_url)
    if not match:
        fail(400, "Photos must be JPEG, PNG, or WebP images")
    kind, encoded = match.groups()
    try:
        raw = base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        fail(400, "A photo could not be decoded")
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        fail(413, "Each photo must be smaller than 1.5 MB")
    valid = (
        kind == "jpeg" and raw.startswith(b"\xff\xd8\xff")
        or kind == "png" and raw.startswith(b"\x89PNG\r\n\x1a\n")
        or kind == "webp" and len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP"
    )
    if not valid:
        fail(400, "Photo content does not match its image type")
    return ("jpg" if kind == "jpeg" else kind), raw


class RateLimiter:
    def __init__(self, limit: int, window_seconds: int):
        self.limit = limit
        self.window_seconds = window_seconds
        self.events: dict[str, list[float]] = {}
        self.lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self.lock:
            stale_keys = [
                k for k, items in self.events.items()
                if not any(item > cutoff for item in items)
            ]
            for stale_key in stale_keys:
                del self.events[stale_key]
            recent = [item for item in self.events.get(key, []) if item > cutoff]
            if len(recent) >= self.limit:
                self.events[key] = recent
                fail(429, "Too many attempts from this network. Please try again in a few minutes")
            recent.append(now)
            self.events[key] = recent


class LibroLabService:
    def __init__(self, db_path: Path = DB_PATH, media_dir: Path = MEDIA_DIR):
        self.db_path = Path(db_path)
        self.media_dir = Path(media_dir)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.media_dir.mkdir(parents=True, exist_ok=True)
        self.initialize()

    @contextmanager
    def db(self):
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.db() as db:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'user' CHECK(role IN ('user','admin')),
                    name TEXT NOT NULL,
                    city TEXT NOT NULL,
                    phone TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expires_at TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS listings (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    title TEXT NOT NULL,
                    author TEXT NOT NULL,
                    price INTEGER NOT NULL CHECK(price BETWEEN 1 AND 100000),
                    condition TEXT NOT NULL,
                    category TEXT NOT NULL,
                    city TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'available'
                        CHECK(status IN ('available','sold','deleted')),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS listing_photos (
                    listing_id TEXT NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
                    position INTEGER NOT NULL,
                    filename TEXT NOT NULL,
                    PRIMARY KEY(listing_id, position)
                );
                CREATE TABLE IF NOT EXISTS favorites (
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    listing_id TEXT NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(user_id, listing_id)
                );
                CREATE TABLE IF NOT EXISTS cart_items (
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    listing_id TEXT NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(user_id, listing_id)
                );
                CREATE TABLE IF NOT EXISTS blocks (
                    blocker_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    blocked_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    created_at TEXT NOT NULL,
                    CHECK(blocker_id != blocked_id),
                    PRIMARY KEY(blocker_id, blocked_id)
                );
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY,
                    listing_id TEXT NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
                    buyer_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    seller_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    created_at TEXT NOT NULL,
                    UNIQUE(listing_id, buyer_id),
                    CHECK(buyer_id != seller_id)
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                    sender_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    body TEXT NOT NULL DEFAULT '',
                    share_details INTEGER NOT NULL DEFAULT 0,
                    share_name TEXT,
                    share_phone TEXT,
                    share_city TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reports (
                    id TEXT PRIMARY KEY,
                    reporter_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    listing_id TEXT NOT NULL REFERENCES listings(id) ON DELETE CASCADE,
                    reason TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'open'
                        CHECK(status IN ('open','resolved','dismissed')),
                    created_at TEXT NOT NULL,
                    UNIQUE(reporter_id, listing_id)
                );
                CREATE TABLE IF NOT EXISTS ratings (
                    id TEXT PRIMARY KEY,
                    rater_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    rated_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
                    stars INTEGER NOT NULL CHECK(stars BETWEEN 1 AND 5),
                    comment TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    UNIQUE(rater_id, conversation_id)
                );
                CREATE INDEX IF NOT EXISTS listings_city_status_created
                    ON listings(city COLLATE NOCASE, status, created_at);
                CREATE INDEX IF NOT EXISTS listings_user_created
                    ON listings(user_id, created_at);
                CREATE INDEX IF NOT EXISTS sessions_expiry ON sessions(expires_at);
                CREATE INDEX IF NOT EXISTS conversations_buyer_created
                    ON conversations(buyer_id, created_at);
                CREATE INDEX IF NOT EXISTS messages_conversation_id ON messages(conversation_id, id);
                CREATE INDEX IF NOT EXISTS reports_status_created ON reports(status, created_at);
                """
            )
            existing_cols = {
                r["name"] for r in db.execute("PRAGMA table_info(listings)").fetchall()
            }
            for col_name, col_def in (
                ("original_price", "INTEGER"),
                ("edition", "TEXT NOT NULL DEFAULT ''"),
                ("language", "TEXT NOT NULL DEFAULT 'English'"),
                ("book_format", "TEXT NOT NULL DEFAULT 'Paperback'"),
                ("pub_year", "TEXT NOT NULL DEFAULT ''"),
                ("isbn", "TEXT NOT NULL DEFAULT ''"),
                ("notes", "TEXT NOT NULL DEFAULT ''"),
                ("description", "TEXT NOT NULL DEFAULT ''"),
                ("fulfillment", "TEXT NOT NULL DEFAULT 'both'"),
                ("delivery_fee", "INTEGER NOT NULL DEFAULT 0"),
                ("pinned_until", "TEXT"),
            ):
                if col_name not in existing_cols:
                    db.execute(f"ALTER TABLE listings ADD COLUMN {col_name} {col_def}")
            user_cols = {r["name"] for r in db.execute("PRAGMA table_info(users)").fetchall()}
            if "address" not in user_cols:
                db.execute("ALTER TABLE users ADD COLUMN address TEXT NOT NULL DEFAULT ''")
            message_cols = {r["name"] for r in db.execute("PRAGMA table_info(messages)").fetchall()}
            if "share_address" not in message_cols:
                db.execute("ALTER TABLE messages ADD COLUMN share_address TEXT")
            db.execute("DELETE FROM sessions WHERE expires_at <= ?", (iso_time(),))
        # Clean up legacy sold listings whose deal data was not purged earlier.
        with self.db() as db:
            sold_ids = [row["id"] for row in db.execute(
                "SELECT id FROM listings WHERE status='sold'"
            ).fetchall()]
        for listing_id in sold_ids:
            self.purge_listing_media(listing_id)
            with self.db() as db:
                self.purge_listing_relations(db, listing_id)

    def user_wire(self, row: sqlite3.Row) -> dict:
        return {
            "id": row["id"],
            "email": row["email"],
            "name": row["name"],
            "city": row["city"],
            "phone": row["phone"],
            "address": row["address"] if "address" in row.keys() else "",
            "role": row["role"],
        }

    def create_account(self, body: dict, role: str = "user") -> dict:
        name = clean_text(body.get("name"), "Name", 2, 80)
        city = allowed_city(body.get("city")) if role == "user" else clean_text(
            body.get("city"), "City", 1, 80
        )
        email = email_value(body.get("email"))
        _account_limiter.check(f"register:{email}")
        password = body.get("password")
        minimum = 5 if role == "admin" else 12
        if not isinstance(password, str) or not minimum <= len(password) <= 128:
            fail(400, f"Password must be between {minimum} and 128 characters")
        phone_value = body.get("phone", "")
        phone = clean_text(phone_value, "Phone", 0, 30) if phone_value else ""
        user_id = uuid.uuid4().hex
        now = iso_time()
        encoded = password_hash(password)
        try:
            with self.db() as db:
                db.execute(
                    """INSERT INTO users(id,email,password_hash,role,name,city,phone,created_at)
                       VALUES(?,?,?,?,?,?,?,?)""",
                    (user_id, email, encoded, role, name, city, phone, now),
                )
                user = db.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
                if role != "user":
                    return self.user_wire(user)
                response, _ = self.issue_session(db, user)
                return response
        except sqlite3.IntegrityError:
            fail(409, "An account with that email already exists")

    def issue_session(self, db: sqlite3.Connection, user: sqlite3.Row) -> tuple[dict, str]:
        token = secrets.token_urlsafe(32)
        db.execute(
            "INSERT INTO sessions(token_hash,user_id,expires_at,created_at) VALUES(?,?,?,?)",
            (
                token_digest(token),
                user["id"],
                iso_time(utc_now() + SESSION_LIFETIME),
                iso_time(),
            ),
        )
        return {"user": self.user_wire(user), "token": token}, token

    def login(self, body: dict) -> dict:
        email = email_value(body.get("email"))
        _account_limiter.check(f"login:{email}")
        password = body.get("password")
        if not isinstance(password, str) or len(password) > 128:
            fail(401, "Email or password is incorrect")
        with self.db() as db:
            user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            if not user:
                password_matches(password, _DUMMY_HASH)
                fail(401, "Email or password is incorrect")
            if not password_matches(password, user["password_hash"]):
                fail(401, "Email or password is incorrect")
            response, _ = self.issue_session(db, user)
            return response

    def create_admin(self, email: str, name: str, city: str, password: str) -> dict:
        return self.create_account(
            {"email": email, "name": name, "city": city, "password": password}, "admin"
        )

    def authenticate(self, token: str | None) -> sqlite3.Row:
        if not token or len(token) > 200:
            fail(401, "Sign in to continue")
        with self.db() as db:
            row = db.execute(
                """SELECT users.* FROM sessions
                   JOIN users ON users.id=sessions.user_id
                   WHERE sessions.token_hash=? AND sessions.expires_at>?""",
                (token_digest(token), iso_time()),
            ).fetchone()
        if row is None:
            fail(401, "Your session expired. Sign in again")
        return row

    def logout(self, token: str | None) -> None:
        if token:
            with self.db() as db:
                db.execute("DELETE FROM sessions WHERE token_hash=?", (token_digest(token),))

    def update_profile(self, user: sqlite3.Row, body: dict) -> dict:
        allowed = {"name", "city", "phone", "address"}
        if not body or set(body) - allowed:
            fail(400, "Only name, city, phone, and address can be changed")
        values = {
            "name": clean_text(body["name"], "Name", 2, 80) if "name" in body else user["name"],
            "city": user["city"],
            "phone": clean_text(body["phone"], "Phone", 0, 30) if body.get("phone") else "",
            "address": clean_text(body["address"], "Address", 0, 200) if body.get("address") else "",
        }
        if "city" in body:
            values["city"] = (
                allowed_city(body["city"])
                if user["role"] == "user"
                else clean_text(body["city"], "City", 1, 80)
            )
        with self.db() as db:
            db.execute(
                "UPDATE users SET name=?,city=?,phone=?,address=? WHERE id=?",
                (values["name"], values["city"], values["phone"], values["address"], user["id"]),
            )
            row = db.execute("SELECT * FROM users WHERE id=?", (user["id"],)).fetchone()
        return self.user_wire(row)

    def photo_paths(self, db: sqlite3.Connection, listing_id: str) -> list[str]:
        return [
            row["filename"]
            for row in db.execute(
                "SELECT filename FROM listing_photos WHERE listing_id=? ORDER BY position",
                (listing_id,),
            ).fetchall()
        ]

    def book_wire(
        self, db: sqlite3.Connection, row: sqlite3.Row, current_user_id: str | None = None
    ) -> dict:
        photos = self.photo_paths(db, row["id"])
        created = parse_time(row["created_at"])
        days = max(0, int((utc_now() - created).total_seconds() // 86400))
        user = db.execute("SELECT name FROM users WHERE id=?", (row["user_id"],)).fetchone()
        palette = PALETTES[int(row["id"][:2], 16) % len(PALETTES)]
        return {
            "id": row["id"],
            "t": row["title"],
            "a": row["author"],
            "p": row["price"],
            "orig": row["original_price"] if "original_price" in row.keys() else None,
            "c": row["condition"],
            "k": row["category"],
            "city": row["city"],
            "ed": row["edition"] if "edition" in row.keys() else "",
            "lang": row["language"] if "language" in row.keys() else "English",
            "fmt": row["book_format"] if "book_format" in row.keys() else "Paperback",
            "yr": row["pub_year"] if "pub_year" in row.keys() else "",
            "isbn": row["isbn"] if "isbn" in row.keys() else "",
            "notes": row["notes"] if "notes" in row.keys() else "",
            "desc": row["description"] if "description" in row.keys() else "",
            "ful": row["fulfillment"] if "fulfillment" in row.keys() else "both",
            "dfee": row["delivery_fee"] if "delivery_fee" in row.keys() else 0,
            "sel": "You" if row["user_id"] == current_user_id else user["name"],
            "sellerId": row["user_id"],
            "sold": row["status"] != "available",
            "status": row["status"],
            "at": int(created.timestamp() * 1000),
            "ago": days,
            "ph": ["/media/" + name for name in photos],
            "pal": palette,
            "pinned": bool(row["pinned_until"] and parse_time(row["pinned_until"]) > utc_now()) if "pinned_until" in row.keys() else False,
            "pinnedUntil": row["pinned_until"] if "pinned_until" in row.keys() else None,
        }

    def listings(self, user: sqlite3.Row, query: dict[str, list[str]]) -> list[dict]:
        city = clean_text(query.get("city", [user["city"]])[0], "City", 1, 80)
        if city.casefold() != user["city"].casefold():
            fail(403, "Books are filtered to your profile city")
        sql = """SELECT listings.* FROM listings
                 WHERE listings.status='available'
                   AND listings.city=? COLLATE NOCASE
                   AND listings.created_at>=?"""
        params: list[object] = [city, iso_time(utc_now() - LISTING_LIFETIME)]
        sql += """ AND NOT EXISTS (
                    SELECT 1 FROM blocks
                    WHERE (blocks.blocker_id=? AND blocks.blocked_id=listings.user_id)
                       OR (blocks.blocker_id=listings.user_id AND blocks.blocked_id=?)
                  )"""
        params.extend([user["id"], user["id"]])
        search = query.get("q", [""])[0].strip()
        if len(search) > 100:
            fail(400, "Search is limited to 100 characters")
        if search:
            sql += " AND (listings.title LIKE ? COLLATE NOCASE OR listings.author LIKE ? COLLATE NOCASE OR listings.isbn LIKE ? COLLATE NOCASE)"
            params.extend([f"%{search}%", f"%{search}%", f"%{search}%"])
        category = query.get("category", [""])[0]
        if category and category != "All":
            if category == "Under ₹200":
                sql += " AND listings.price < 200"
            elif category in CATEGORIES:
                sql += " AND listings.category=?"
                params.append(category)
            else:
                fail(400, "Unknown book category")
        params.append(iso_time())
        rows = self._fetch_listings(
            sql + " ORDER BY (listings.pinned_until > ?) DESC, listings.created_at DESC LIMIT 100",
            params, user["id"]
        )
        return rows

    def my_listings(self, user: sqlite3.Row) -> list[dict]:
        with self.db() as db:
            rows = db.execute(
                "SELECT * FROM listings WHERE user_id=? AND status!='deleted' ORDER BY created_at DESC",
                (user["id"],),
            ).fetchall()
            return [self.book_wire(db, row, user["id"]) for row in rows]

    def usage_limits(self, user: sqlite3.Row) -> dict:
        week_cutoff = iso_time(utc_now() - timedelta(days=7))
        day_cutoff = iso_time(utc_now() - timedelta(days=1))
        with self.db() as db:
            listings = db.execute(
                "SELECT COUNT(*) AS n FROM listings WHERE user_id=? AND created_at>=?",
                (user["id"], week_cutoff),
            ).fetchone()["n"]
            chats = db.execute(
                """SELECT COUNT(DISTINCT seller_id) AS n FROM conversations
                   WHERE buyer_id=? AND created_at>=?""",
                (user["id"], day_cutoff),
            ).fetchone()["n"]
        return {
            "listingsUsed": listings,
            "listingLimit": MAX_LISTINGS_PER_WEEK,
            "newChatsUsed": chats,
            "newChatLimit": MAX_NEW_CHATS_PER_DAY,
        }

    def _fetch_listings(self, sql: str, params: list[object], user_id: str) -> list[dict]:
        with self.db() as db:
            rows = db.execute(sql, params).fetchall()
            return [self.book_wire(db, row, user_id) for row in rows]

    def get_listing(self, listing_id: str, user: sqlite3.Row | None = None) -> dict:
        with self.db() as db:
            row = db.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone()
            if row is None or row["status"] == "deleted":
                fail(404, "Listing not found")
            if user and row["city"].casefold() != user["city"].casefold():
                fail(404, "Listing not found")
            if user:
                self.ensure_unblocked(db, user["id"], row["user_id"])
            return self.book_wire(db, row, user["id"] if user else None)

    def create_listing(self, user: sqlite3.Row, body: dict) -> dict:
        title = clean_text(body.get("t"), "Title", 1, 120)
        author = clean_text(body.get("a"), "Author", 1, 100)
        raw_price = body.get("p")
        if isinstance(raw_price, bool) or not isinstance(raw_price, (int, str)):
            fail(400, "Price must be a whole number of rupees")
        try:
            price = int(raw_price)
        except (TypeError, ValueError):
            fail(400, "Price must be a whole number of rupees")
        if not 1 <= price <= 100000:
            fail(400, "Price must be between ₹1 and ₹100,000")
        condition = body.get("c")
        category = body.get("k")
        if (
            not isinstance(condition, str)
            or not isinstance(category, str)
            or condition not in CONDITIONS
            or category not in CATEGORIES
        ):
            fail(400, "Choose a valid condition and book type")
        photos = body.get("ph")
        if not isinstance(photos, list) or len(photos) > MAX_LISTING_PHOTOS:
            fail(400, f"Add at most {MAX_LISTING_PHOTOS} photos")
        prepared = [image_bytes(item) for item in photos]
        if sum(len(item[1]) for item in prepared) > 4_000_000:
            fail(413, "The combined photo size must be under 4 MB")

        raw_orig = body.get("orig")
        original_price = None
        if isinstance(raw_orig, bool):
            fail(400, "Original price must be a whole number of rupees")
        if raw_orig not in (None, ""):
            try:
                original_price = int(raw_orig)
            except (TypeError, ValueError):
                fail(400, "Original price must be a whole number of rupees")
            if not 1 <= original_price <= 200000:
                fail(400, "Original price must be between ₹1 and ₹200,000")
        edition = clean_text(body["ed"], "Edition", 0, 60) if body.get("ed") else ""
        language = clean_text(body["lang"], "Language", 1, 40) if body.get("lang") else "English"
        book_format = clean_text(body["fmt"], "Format", 1, 40) if body.get("fmt") else "Paperback"
        pub_year = clean_text(body["yr"], "Publication year", 0, 10) if body.get("yr") else ""
        isbn = clean_text(body["isbn"], "ISBN", 0, 32) if body.get("isbn") else ""
        notes = clean_text(body["notes"], "Condition notes", 0, 300) if body.get("notes") else ""
        description = clean_text(body["desc"], "Description", 0, 1200) if body.get("desc") else ""
        fulfillment = body.get("ful") if body.get("ful") in FULFILLMENTS else "both"
        raw_dfee = body.get("dfee", 0)
        if isinstance(raw_dfee, bool):
            fail(400, "Delivery fee must be a whole number of rupees")
        try:
            delivery_fee = int(raw_dfee or 0)
        except (TypeError, ValueError):
            delivery_fee = 0
        delivery_fee = max(0, min(delivery_fee, 5000))

        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            cutoff = iso_time(utc_now() - timedelta(days=7))
            count = db.execute(
                "SELECT COUNT(*) AS n FROM listings WHERE user_id=? AND created_at>=?",
                (user["id"], cutoff),
            ).fetchone()["n"]
            if count >= MAX_LISTINGS_PER_WEEK:
                fail(429, "You have reached the limit of five listings in seven days")
            listing_id = uuid.uuid4().hex
            now = iso_time()
            filenames = []
            try:
                for extension, raw in prepared:
                    filename = f"{uuid.uuid4().hex}.{extension}"
                    (self.media_dir / filename).write_bytes(raw)
                    filenames.append(filename)
                db.execute(
                    """INSERT INTO listings
                       (id,user_id,title,author,price,condition,category,city,status,created_at,updated_at,
                        original_price,edition,language,book_format,pub_year,isbn,notes,description,fulfillment,delivery_fee)
                       VALUES(?,?,?,?,?,?,?,?,'available',?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        listing_id, user["id"], title, author, price, condition,
                        category, user["city"], now, now,
                        original_price, edition, language, book_format, pub_year,
                        isbn, notes, description, fulfillment, delivery_fee,
                    ),
                )
                db.executemany(
                    "INSERT INTO listing_photos(listing_id,position,filename) VALUES(?,?,?)",
                    [(listing_id, index, filename) for index, filename in enumerate(filenames)],
                )
                row = db.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone()
                return self.book_wire(db, row, user["id"])
            except Exception:
                for filename in filenames:
                    (self.media_dir / filename).unlink(missing_ok=True)
                raise

    def purge_listing_relations(self, db: sqlite3.Connection, listing_id: str) -> None:
        # Keep the listing row as a sales record; remove everything tied to the deal.
        for table in ("listing_photos", "favorites", "cart_items", "conversations", "reports"):
            db.execute(f"DELETE FROM {table} WHERE listing_id=?", (listing_id,))

    def update_listing_status(self, user: sqlite3.Row, listing_id: str, status: str, admin: bool = False) -> dict:
        if status not in {"available", "sold"}:
            fail(400, "Listing status must be available or sold")
        filenames = []
        with self.db() as db:
            row = db.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone()
            if row is None or row["status"] == "deleted":
                fail(404, "Listing not found")
            if row["user_id"] != user["id"] and not admin:
                fail(403, "You can only change your own listings")
            if status == "sold" and row["status"] != "sold":
                filenames = [item["filename"] for item in db.execute(
                    "SELECT filename FROM listing_photos WHERE listing_id=?", (listing_id,)
                ).fetchall()]
            db.execute(
                "UPDATE listings SET status=?,updated_at=? WHERE id=?",
                (status, iso_time(), listing_id),
            )
            if status == "sold":
                self.purge_listing_relations(db, listing_id)
            updated = db.execute("SELECT * FROM listings WHERE id=?", (listing_id,)).fetchone()
            response = self.book_wire(db, updated, user["id"])
        for name in filenames:
            (self.media_dir / name).unlink(missing_ok=True)
        return response

    def purge_listing_media(self, listing_id: str) -> None:
        with self.db() as db:
            names = [row["filename"] for row in db.execute(
                "SELECT filename FROM listing_photos WHERE listing_id=?", (listing_id,)
            ).fetchall()]
        for name in names:
            (self.media_dir / name).unlink(missing_ok=True)

    def delete_listing(self, user: sqlite3.Row, listing_id: str, admin: bool = False) -> None:
        with self.db() as db:
            row = db.execute("SELECT user_id,status FROM listings WHERE id=?", (listing_id,)).fetchone()
            if row is None or row["status"] == "deleted":
                fail(404, "Listing not found")
            if row["user_id"] != user["id"] and not admin:
                fail(403, "You can only delete your own listings")
            db.execute(
                "UPDATE listings SET status='deleted',updated_at=? WHERE id=?",
                (iso_time(), listing_id),
            )
        self.purge_listing_media(listing_id)
        with self.db() as db:
            self.purge_listing_relations(db, listing_id)

    def favorites(self, user: sqlite3.Row) -> list[dict]:
        return self._fetch_listings(
            """SELECT listings.* FROM favorites
               JOIN listings ON listings.id=favorites.listing_id
               WHERE favorites.user_id=? AND listings.status='available'
               ORDER BY favorites.created_at DESC""",
            [user["id"]],
            user["id"],
        )

    def set_favorite(self, user: sqlite3.Row, listing_id: str, saved: bool) -> None:
        with self.db() as db:
            listing = db.execute(
                "SELECT user_id,status,city FROM listings WHERE id=?", (listing_id,)
            ).fetchone()
            if listing is None or listing["status"] == "deleted":
                fail(404, "Listing not found")
            if listing["city"].casefold() != user["city"].casefold():
                fail(404, "Listing not found")
            self.ensure_unblocked(db, user["id"], listing["user_id"])
            if saved:
                db.execute(
                    "INSERT OR IGNORE INTO favorites(user_id,listing_id,created_at) VALUES(?,?,?)",
                    (user["id"], listing_id, iso_time()),
                )
            else:
                db.execute(
                    "DELETE FROM favorites WHERE user_id=? AND listing_id=?",
                    (user["id"], listing_id),
                )

    def cart(self, user: sqlite3.Row) -> list[dict]:
        return self._fetch_listings(
            """SELECT listings.* FROM cart_items
               JOIN listings ON listings.id=cart_items.listing_id
               WHERE cart_items.user_id=? AND listings.status='available'
               ORDER BY cart_items.created_at DESC""",
            [user["id"]],
            user["id"],
        )

    def set_cart_item(self, user: sqlite3.Row, listing_id: str, add: bool) -> None:
        with self.db() as db:
            listing = db.execute(
                "SELECT user_id,status,city FROM listings WHERE id=?", (listing_id,)
            ).fetchone()
            if listing is None or listing["status"] != "available":
                fail(404, "That book is no longer available")
            if listing["city"].casefold() != user["city"].casefold():
                fail(404, "That book is no longer available")
            if listing["user_id"] == user["id"]:
                fail(400, "You cannot add your own listing to the cart")
            self.ensure_unblocked(db, user["id"], listing["user_id"])
            if add:
                db.execute(
                    "INSERT OR IGNORE INTO cart_items(user_id,listing_id,created_at) VALUES(?,?,?)",
                    (user["id"], listing_id, iso_time()),
                )
            else:
                db.execute(
                    "DELETE FROM cart_items WHERE user_id=? AND listing_id=?",
                    (user["id"], listing_id),
                )

    def blocked(self, user: sqlite3.Row) -> list[dict]:
        with self.db() as db:
            rows = db.execute(
                """SELECT users.id,users.name FROM blocks
                   JOIN users ON users.id=blocks.blocked_id
                   WHERE blocks.blocker_id=? ORDER BY users.name COLLATE NOCASE""",
                (user["id"],),
            ).fetchall()
        return [{"id": row["id"], "name": row["name"]} for row in rows]

    def block_user(self, user: sqlite3.Row, target_id: str, block: bool) -> None:
        if target_id == user["id"]:
            fail(400, "You cannot block yourself")
        with self.db() as db:
            target = db.execute("SELECT id FROM users WHERE id=?", (target_id,)).fetchone()
            if target is None:
                fail(404, "User not found")
            if block:
                db.execute(
                    "INSERT OR IGNORE INTO blocks(blocker_id,blocked_id,created_at) VALUES(?,?,?)",
                    (user["id"], target_id, iso_time()),
                )
            else:
                db.execute(
                    "DELETE FROM blocks WHERE blocker_id=? AND blocked_id=?",
                    (user["id"], target_id),
                )

    def ensure_unblocked(self, db: sqlite3.Connection, first: str, second: str) -> None:
        row = db.execute(
            """SELECT 1 FROM blocks WHERE
               (blocker_id=? AND blocked_id=?) OR (blocker_id=? AND blocked_id=?)""",
            (first, second, second, first),
        ).fetchone()
        if row:
            fail(403, "This conversation is unavailable")

    def chat_wire(self, db: sqlite3.Connection, row: sqlite3.Row, user_id: str) -> dict:
        other_id = row["seller_id"] if row["buyer_id"] == user_id else row["buyer_id"]
        other = db.execute("SELECT id,name FROM users WHERE id=?", (other_id,)).fetchone()
        listing = db.execute("SELECT * FROM listings WHERE id=?", (row["listing_id"],)).fetchone()
        book = self.book_wire(db, listing, user_id)
        last = db.execute(
            "SELECT id,body,share_details,created_at FROM messages WHERE conversation_id=? ORDER BY id DESC LIMIT 1",
            (row["id"],),
        ).fetchone()
        return {
            "id": row["id"],
            "listingId": row["listing_id"],
            "otherUser": {"id": other["id"], "name": other["name"]},
            "book": book,
            "lastMessage": (
                {
                    "id": last["id"],
                    "body": "Shared contact details" if last["share_details"] else last["body"],
                    "createdAt": last["created_at"],
                }
                if last else None
            ),
            "createdAt": row["created_at"],
        }

    def list_chats(self, user: sqlite3.Row) -> list[dict]:
        with self.db() as db:
            rows = db.execute(
                """SELECT conversations.* FROM conversations
                   WHERE (buyer_id=? OR seller_id=?)
                   ORDER BY created_at DESC""",
                (user["id"], user["id"]),
            ).fetchall()
            results = []
            for row in rows:
                blocked = db.execute(
                    """SELECT 1 FROM blocks WHERE
                       (blocker_id=? AND blocked_id=?) OR (blocker_id=? AND blocked_id=?)""",
                    (
                        row["buyer_id"], row["seller_id"],
                        row["seller_id"], row["buyer_id"],
                    ),
                ).fetchone()
                if blocked:
                    continue
                results.append(self.chat_wire(db, row, user["id"]))
            return results

    def open_chat(self, user: sqlite3.Row, listing_id: str) -> dict:
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            listing = db.execute(
                "SELECT * FROM listings WHERE id=?", (listing_id,)
            ).fetchone()
            if listing is None or listing["status"] != "available":
                fail(404, "That listing is no longer available")
            if listing["city"].casefold() != user["city"].casefold():
                fail(404, "That listing is no longer available")
            if listing["user_id"] == user["id"]:
                fail(400, "You cannot start a chat about your own listing")
            self.ensure_unblocked(db, user["id"], listing["user_id"])
            row = db.execute(
                "SELECT * FROM conversations WHERE listing_id=? AND buyer_id=?",
                (listing_id, user["id"]),
            ).fetchone()
            if row is None:
                cutoff = iso_time(utc_now() - timedelta(days=1))
                count = db.execute(
                    """SELECT COUNT(DISTINCT seller_id) AS n FROM conversations
                       WHERE buyer_id=? AND created_at>=?""",
                    (user["id"], cutoff),
                ).fetchone()["n"]
                if count >= MAX_NEW_CHATS_PER_DAY:
                    fail(429, "You have reached the limit of five new seller chats in 24 hours")
                row_id = uuid.uuid4().hex
                db.execute(
                    """INSERT INTO conversations(id,listing_id,buyer_id,seller_id,created_at)
                       VALUES(?,?,?,?,?)""",
                    (row_id, listing_id, user["id"], listing["user_id"], iso_time()),
                )
                row = db.execute("SELECT * FROM conversations WHERE id=?", (row_id,)).fetchone()
            return self.chat_wire(db, row, user["id"])

    def messages(self, user: sqlite3.Row, conversation_id: str, after: int = 0) -> list[dict]:
        with self.db() as db:
            conversation = db.execute(
                "SELECT * FROM conversations WHERE id=?", (conversation_id,)
            ).fetchone()
            if conversation is None:
                fail(404, "Conversation not found")
            if user["id"] not in (conversation["buyer_id"], conversation["seller_id"]):
                fail(403, "You cannot access this conversation")
            self.ensure_unblocked(db, conversation["buyer_id"], conversation["seller_id"])
            rows = db.execute(
                """SELECT messages.*,users.name AS sender_name FROM messages
                   JOIN users ON users.id=messages.sender_id
                   WHERE conversation_id=? AND messages.id>?
                   ORDER BY messages.id LIMIT 200""",
                (conversation_id, after),
            ).fetchall()
        result = []
        for row in rows:
            message = {
                "id": row["id"],
                "senderId": row["sender_id"],
                "senderName": row["sender_name"],
                "body": row["body"],
                "shareDetails": bool(row["share_details"]),
                "createdAt": row["created_at"],
            }
            if row["share_details"] and row["sender_id"] != user["id"]:
                message["contact"] = {
                    "name": row["share_name"] or "",
                    "phone": row["share_phone"] or "",
                    "city": row["share_city"] or "",
                    "address": row["share_address"] or "" if "share_address" in row.keys() else "",
                }
            result.append(message)
        return result

    def send_message(self, user: sqlite3.Row, conversation_id: str, body: dict) -> dict:
        text = body.get("body", "")
        share = body.get("shareDetails", False)
        if not isinstance(share, bool) or not isinstance(text, str):
            fail(400, "Invalid message")
        text = text.strip()
        if len(text) > 2000:
            fail(400, "Messages are limited to 2,000 characters")
        if not text and not share:
            fail(400, "Write a message before sending")
        with self.db() as db:
            conversation = db.execute(
                "SELECT * FROM conversations WHERE id=?", (conversation_id,)
            ).fetchone()
            if conversation is None:
                fail(404, "Conversation not found")
            if user["id"] not in (conversation["buyer_id"], conversation["seller_id"]):
                fail(403, "You cannot access this conversation")
            self.ensure_unblocked(db, conversation["buyer_id"], conversation["seller_id"])
            cutoff = iso_time(utc_now() - timedelta(minutes=5))
            recent = db.execute(
                "SELECT COUNT(*) AS n FROM messages WHERE sender_id=? AND created_at>=?",
                (user["id"], cutoff),
            ).fetchone()["n"]
            if recent >= 40:
                fail(429, "You are sending messages too quickly")
            cursor = db.execute(
                """INSERT INTO messages
                   (conversation_id,sender_id,body,share_details,share_name,share_phone,share_city,share_address,created_at)
                   VALUES(?,?,?,?,?,?,?,?,?)""",
                (
                    conversation_id,
                    user["id"],
                    text,
                    int(share),
                    user["name"] if share else None,
                    user["phone"] if share else None,
                    user["city"] if share else None,
                    user["address"] if "address" in user.keys() and share else None,
                    iso_time(),
                ),
            )
            return {"id": cursor.lastrowid, "createdAt": iso_time()}

    def create_report(self, user: sqlite3.Row, listing_id: str, body: dict) -> dict:
        reason = clean_text(body.get("reason"), "Reason", 5, 500)
        report_id = uuid.uuid4().hex
        with self.db() as db:
            listing = db.execute(
                "SELECT user_id,status,city FROM listings WHERE id=?", (listing_id,)
            ).fetchone()
            if listing is None or listing["status"] == "deleted":
                fail(404, "Listing not found")
            if listing["city"].casefold() != user["city"].casefold():
                fail(404, "Listing not found")
            if listing["user_id"] == user["id"]:
                fail(400, "You cannot report your own listing")
            try:
                db.execute(
                    """INSERT INTO reports(id,reporter_id,listing_id,reason,status,created_at)
                       VALUES(?,?,?,?,'open',?)""",
                    (report_id, user["id"], listing_id, reason, iso_time()),
                )
            except sqlite3.IntegrityError:
                fail(409, "You have already reported this listing")
        return {"id": report_id, "status": "open"}

    def admin_reports(self, status: str) -> list[dict]:
        if status not in {"open", "resolved", "dismissed", "all"}:
            fail(400, "Unknown report status")
        with self.db() as db:
            sql = """SELECT reports.*,users.name AS reporter_name,
                            listings.title AS listing_title,listings.status AS listing_status
                     FROM reports
                     JOIN users ON users.id=reports.reporter_id
                     JOIN listings ON listings.id=reports.listing_id"""
            params: tuple[object, ...] = ()
            if status != "all":
                sql += " WHERE reports.status=?"
                params = (status,)
            rows = db.execute(sql + " ORDER BY reports.created_at DESC LIMIT 200", params).fetchall()
        return [
            {
                "id": row["id"],
                "listingId": row["listing_id"],
                "listingTitle": row["listing_title"],
                "listingStatus": row["listing_status"],
                "reporterName": row["reporter_name"],
                "reason": row["reason"],
                "status": row["status"],
                "createdAt": row["created_at"],
            }
            for row in rows
        ]

    def admin_users(self) -> list[dict]:
        with self.db() as db:
            rows = db.execute(
                """SELECT id,name,email,city,role,created_at FROM users
                   ORDER BY city COLLATE NOCASE,name COLLATE NOCASE,email COLLATE NOCASE"""
            ).fetchall()
        return [
            {
                "id": row["id"],
                "name": row["name"],
                "email": row["email"],
                "city": row["city"],
                "role": row["role"],
                "createdAt": row["created_at"],
            }
            for row in rows
        ]

    def admin_stats(self) -> dict:
        users = {city: 0 for city in ALLOWED_CITIES}
        listings = {city: 0 for city in ALLOWED_CITIES}
        sold = {city: 0 for city in ALLOWED_CITIES}
        revenue = {city: 0 for city in ALLOWED_CITIES}
        with self.db() as db:
            for row in db.execute("SELECT city, COUNT(*) AS n FROM users GROUP BY city").fetchall():
                users[row["city"]] = row["n"]
            for row in db.execute(
                "SELECT city, status, COUNT(*) AS n, COALESCE(SUM(price),0) AS total "
                "FROM listings GROUP BY city, status"
            ).fetchall():
                if row["city"] not in users:
                    users[row["city"]] = 0
                    listings[row["city"]] = 0
                    sold[row["city"]] = 0
                    revenue[row["city"]] = 0
                if row["status"] == "available":
                    listings[row["city"]] = row["n"]
                elif row["status"] == "sold":
                    sold[row["city"]] = row["n"]
                    revenue[row["city"]] = row["total"]
        return {
            "usersByCity": [{"city": city, "count": users[city]} for city in sorted(users)],
            "listingsByCity": [{"city": city, "count": listings.get(city, 0)} for city in sorted(users)],
            "soldByCity": [{"city": city, "count": sold.get(city, 0)} for city in sorted(users)],
            "revenueByCity": [{"city": city, "total": revenue.get(city, 0)} for city in sorted(users)],
            "totalUsers": sum(users.values()),
            "totalRevenue": sum(revenue.values()),
            "totalSold": sum(sold.values()),
        }

    def admin_listings(self) -> list[dict]:
        with self.db() as db:
            rows = db.execute(
                """SELECT listings.id, listings.title, listings.city, listings.status,
                          listings.pinned_until, users.name AS seller_name
                   FROM listings JOIN users ON users.id=listings.user_id
                   WHERE listings.status='available'
                   ORDER BY listings.city COLLATE NOCASE, listings.created_at DESC LIMIT 200"""
            ).fetchall()
        now = utc_now()
        return [
            {
                "id": row["id"],
                "title": row["title"],
                "city": row["city"],
                "sellerName": row["seller_name"],
                "pinned": bool(row["pinned_until"] and parse_time(row["pinned_until"]) > now),
            }
            for row in rows
        ]

    def pin_listing(self, listing_id: str, hours: int = 1) -> dict:
        with self.db() as db:
            row = db.execute(
                "SELECT id,status FROM listings WHERE id=?", (listing_id,)
            ).fetchone()
            if row is None or row["status"] != "available":
                fail(404, "Listing not found")
            until = iso_time(utc_now() + timedelta(hours=hours))
            db.execute(
                "UPDATE listings SET pinned_until=?, updated_at=? WHERE id=?",
                (until, iso_time(), listing_id),
            )
        return {"id": listing_id, "pinnedUntil": until}

    def delete_user(self, admin: sqlite3.Row, target_id: str) -> None:
        if target_id == admin["id"]:
            fail(400, "You cannot delete your own account")
        with self.db() as db:
            target = db.execute("SELECT id FROM users WHERE id=?", (target_id,)).fetchone()
            if target is None:
                fail(404, "User not found")
            listing_ids = [row["id"] for row in db.execute(
                "SELECT id FROM listings WHERE user_id=?", (target_id,)
            ).fetchall()]
        for listing_id in listing_ids:
            self.purge_listing_media(listing_id)
        with self.db() as db:
            db.execute("DELETE FROM users WHERE id=?", (target_id,))

    def create_rating(self, user: sqlite3.Row, body: dict) -> dict:
        conversation_id = body.get("conversationId", "")
        conversation_id = require_id(conversation_id) if isinstance(conversation_id, str) else ""
        stars = body.get("stars")
        if isinstance(stars, bool) or not isinstance(stars, int) or not 1 <= stars <= 5:
            fail(400, "Rating must be between 1 and 5 stars")
        comment = clean_text(body.get("comment", ""), "Comment", 0, 300) if body.get("comment") else ""
        with self.db() as db:
            conversation = db.execute(
                "SELECT * FROM conversations WHERE id=?", (conversation_id,)
            ).fetchone()
            if conversation is None:
                fail(404, "Conversation not found")
            if user["id"] not in (conversation["buyer_id"], conversation["seller_id"]):
                fail(403, "You cannot rate this conversation")
            rated_id = (
                conversation["seller_id"] if user["id"] == conversation["buyer_id"]
                else conversation["buyer_id"]
            )
            rating_id = uuid.uuid4().hex
            try:
                db.execute(
                    """INSERT INTO ratings(id,rater_id,rated_id,conversation_id,stars,comment,created_at)
                       VALUES(?,?,?,?,?,?,?)""",
                    (rating_id, user["id"], rated_id, conversation_id, stars, comment, iso_time()),
                )
            except sqlite3.IntegrityError:
                fail(409, "You already rated this conversation")
        return {"id": rating_id, "ratedId": rated_id, "stars": stars}

    def ratings_summary(self, user_id: str) -> dict:
        with self.db() as db:
            row = db.execute(
                "SELECT COUNT(*) AS n, COALESCE(AVG(stars),0) AS avg FROM ratings WHERE rated_id=?",
                (user_id,),
            ).fetchone()
        return {"count": row["n"], "average": round(row["avg"], 2) if row["n"] else 0}

    def admin_reset_password(self, target_id: str, password: str) -> None:
        with self.db() as db:
            target = db.execute("SELECT id FROM users WHERE id=?", (target_id,)).fetchone()
            if target is None:
                fail(404, "User not found")
            db.execute(
                "UPDATE users SET password_hash=? WHERE id=?",
                (password_hash(password), target_id),
            )
            db.execute("DELETE FROM sessions WHERE user_id=?", (target_id,))

    def resolve_report(self, report_id: str, body: dict) -> dict:
        status = body.get("status", "resolved")
        if status not in {"resolved", "dismissed"}:
            fail(400, "Report status must be resolved or dismissed")
        with self.db() as db:
            report = db.execute("SELECT * FROM reports WHERE id=?", (report_id,)).fetchone()
            if report is None:
                fail(404, "Report not found")
            removed = False
            if body.get("removeListing") is True:
                db.execute(
                    "UPDATE listings SET status='deleted',updated_at=? WHERE id=?",
                    (iso_time(), report["listing_id"]),
                )
                removed = True
            db.execute("UPDATE reports SET status=? WHERE id=?", (status, report_id))
        if removed:
            self.purge_listing_media(report["listing_id"])
        return {"id": report_id, "status": status}


def require_id(value: str) -> str:
    if not ID_RE.fullmatch(value):
        fail(404, "Resource not found")
    return value


def request_client_ip(peer_ip: str, forwarded_for: str | None) -> str:
    if os.environ.get("LIBROLAB_TRUST_PROXY") != "true" or not forwarded_for:
        return peer_ip
    if len(forwarded_for) > 2048:
        return peer_ip
    # Only trust a proxy hop from a local/private peer; never truncate the
    # header before choosing the rightmost valid address.
    try:
        peer = ipaddress.ip_address(peer_ip)
        if not (peer.is_loopback or peer.is_private):
            return peer_ip
    except ValueError:
        return peer_ip
    for candidate in reversed(forwarded_for.split(",")):
        candidate = candidate.strip()
        if not candidate:
            continue
        try:
            return str(ipaddress.ip_address(candidate))
        except ValueError:
            # A malformed hop means the chain is untrustworthy.
            return peer_ip
    return peer_ip


class LibroLabHandler(BaseHTTPRequestHandler):
    server_version = "LibroLabAPI"
    sys_version = ""

    def __init__(self, *args, service: LibroLabService, **kwargs):
        self.service = service
        super().__init__(*args, **kwargs)

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, fmt: str, *args) -> None:
        logging.info("%s - %s", self.client_address[0], fmt % args)

    def allowed_origin(self) -> str | None:
        origin = self.headers.get("Origin")
        if not origin:
            return None
        allowed = {"null", "about:blank", "http://localhost", "https://localhost", "file://"}
        allowed.update(x.strip() for x in os.environ.get("LIBROLAB_ALLOWED_ORIGINS", "").split(",") if x.strip())
        if origin in allowed:
            return origin
        # Local preview/WebView origins used by the bundled app.
        if origin.startswith("oc-preview://") or origin.startswith("file://"):
            return origin
        if re.fullmatch(r"https?://(?:localhost|127\.0\.0\.1|10\.0\.2\.2):\d+", origin):
            return origin
        return None

    def _headers(self, content_type: str = "application/json; charset=utf-8", length: int = 0) -> None:
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        origin = self.allowed_origin()
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "cross-origin")
        self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        self.send_header("Permissions-Policy", "geolocation=(), camera=(), microphone=()")
        if os.environ.get("LIBROLAB_HTTPS_PROXY") == "true":
            self.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains")

    def _json(self, status: int, data: object) -> None:
        payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self._headers(length=len(payload))
        self.end_headers()
        self.wfile.write(payload)

    def _empty(self, status: int = 204) -> None:
        self.send_response(status)
        self._headers(length=0)
        self.end_headers()

    def _body(self) -> dict:
        raw_length = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_length)
        except ValueError:
            fail(400, "Invalid content length")
        if length < 0 or length > MAX_BODY_BYTES:
            fail(413, "Request body is too large")
        if not length:
            return {}
        try:
            value = json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            fail(400, "Request must contain valid JSON")
        if not isinstance(value, dict):
            fail(400, "Request JSON must be an object")
        return value

    def _token(self) -> str | None:
        authorization = self.headers.get("Authorization", "")
        if not authorization.startswith("Bearer "):
            return None
        return authorization[7:].strip()

    def _current_user(self) -> sqlite3.Row:
        return self.service.authenticate(self._token())

    def _require_admin(self, user: sqlite3.Row) -> None:
        if user["role"] != "admin":
            fail(403, "Administrator access is required")

    def _media(self, filename: str) -> None:
        if not MEDIA_RE.fullmatch(filename):
            fail(404, "Photo not found")
        path = (self.service.media_dir / filename).resolve()
        if path.parent != self.service.media_dir.resolve() or not path.is_file():
            fail(404, "Photo not found")
        content_type = {
            "jpg": "image/jpeg",
            "png": "image/png",
            "webp": "image/webp",
        }[path.suffix[1:]]
        size = path.stat().st_size
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.send_header("X-Content-Type-Options", "nosniff")
        origin = self.allowed_origin()
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Vary", "Origin")
        self.send_header("Cross-Origin-Resource-Policy", "cross-origin")
        if os.environ.get("LIBROLAB_HTTPS_PROXY") == "true":
            self.send_header("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        self.end_headers()
        with path.open("rb") as stream:
            while True:
                block = stream.read(64 * 1024)
                if not block:
                    break
                self.wfile.write(block)

    def _dispatch(self) -> None:
        parsed = urlsplit(self.path)
        path = unquote(parsed.path)
        method = self.command
        if method == "OPTIONS":
            self._empty()
            return
        if path.startswith("/media/") and method == "GET":
            self._media(path.removeprefix("/media/"))
            return
        if path == "/api/health" and method == "GET":
            self._json(200, {"ok": True, "service": "librolab-api"})
            return
        if path == "/privacy" and method == "GET":
            privacy = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>LibroLab Privacy Policy</title>
<style>body{font-family:system-ui,sans-serif;max-width:700px;margin:40px auto;padding:0 20px;color:#201c17;line-height:1.6}h1{font-family:Georgia,serif}h2{margin-top:28px;font-size:18px}</style>
<h1>LibroLab Privacy Policy</h1>
<p>LibroLab is a city-based marketplace for buying and selling used books. This policy explains what data the app stores and why.</p>
<h2>What we collect</h2>
<ul><li>Account: name, email address, city, optional phone number, and optional meetup address.</li>
<li>Listings: book title, category, condition, price, and photos you choose to upload.</li>
<li>Messages: text you send to other users, and contact details only when you explicitly share them.</li>
<li>Location: an approximate city suggestion only if you tap the GPS button. We do not store continuous location.</li>
<li>Technical: a random session token and server logs such as IP address and request time.</li></ul>
<h2>How we use it</h2><p>To create accounts, show nearby listings, connect buyers and sellers, prevent abuse, and enforce listing/chat limits. We do not sell your data and we do not run ads.</p>
<h2>Storage and sharing</h2><p>Data is stored in a SQLite database and uploaded photos on the API server. Messages and contact details are visible only to the participants in a conversation. Listing photos are publicly accessible by their URL. The API is served through a reverse proxy/tunnel; that provider may see request metadata.</p>
<h2>Retention and your choices</h2><p>Sessions expire after 30 days. Deleted listings are removed from the database and their photo files are deleted. You can request account deletion by contacting the operator. No payment information is collected in the app; payments and handovers are arranged directly between users.</p>
<h2>Contact</h2><p>Contact the operator at librolab.support@gmail.com.</p>
</html>"""
            payload = privacy.encode("utf-8")
            self.send_response(200)
            self._headers("text/html; charset=utf-8", len(payload))
            self.end_headers()
            self.wfile.write(payload)
            return

        if path == "/api/auth/register" and method == "POST":
            client_ip = request_client_ip(
                self.client_address[0], self.headers.get("X-Forwarded-For")
            )
            _auth_limiter.check(f"register:{client_ip}")
            self._json(201, self.service.create_account(self._body()))
            return
        if path == "/api/auth/login" and method == "POST":
            client_ip = request_client_ip(
                self.client_address[0], self.headers.get("X-Forwarded-For")
            )
            _auth_limiter.check(f"login:{client_ip}")
            self._json(200, self.service.login(self._body()))
            return
        if path == "/api/auth/logout" and method == "POST":
            self.service.logout(self._token())
            self._json(200, {"ok": True})
            return

        known_roots = (
            "/api/me", "/api/books", "/api/favorites", "/api/cart",
            "/api/chats", "/api/blocks", "/api/admin", "/api/ratings", "/api/users",
        )
        if path.startswith("/api/") and not path.startswith(known_roots):
            fail(404, "Endpoint not found")

        user = self._current_user()
        if path == "/api/me" and method == "GET":
            self._json(200, {"user": self.service.user_wire(user)})
            return
        if path == "/api/me" and method == "PATCH":
            self._json(200, {"user": self.service.update_profile(user, self._body())})
            return
        if path == "/api/me/listings" and method == "GET":
            self._json(200, {"books": self.service.my_listings(user)})
            return
        if path == "/api/me/limits" and method == "GET":
            self._json(200, self.service.usage_limits(user))
            return
        if path == "/api/books" and method == "GET":
            self._json(200, {"books": self.service.listings(user, parse_qs(parsed.query))})
            return
        if path == "/api/books" and method == "POST":
            self._json(201, {"book": self.service.create_listing(user, self._body())})
            return
        if path == "/api/favorites" and method == "GET":
            self._json(200, {"books": self.service.favorites(user)})
            return
        if path == "/api/cart" and method == "GET":
            self._json(200, {"books": self.service.cart(user)})
            return
        if path == "/api/chats" and method == "GET":
            self._json(200, {"chats": self.service.list_chats(user)})
            return
        if path == "/api/chats" and method == "POST":
            listing_id = require_id(self._body().get("listingId", ""))
            self._json(200, {"chat": self.service.open_chat(user, listing_id)})
            return
        if path == "/api/blocks" and method == "GET":
            self._json(200, {"users": self.service.blocked(user)})
            return
        if path == "/api/ratings" and method == "POST":
            self._json(201, self.service.create_rating(user, self._body()))
            return
        if path == "/api/admin/reports" and method == "GET":
            self._require_admin(user)
            status = parse_qs(parsed.query).get("status", ["open"])[0]
            self._json(200, {"reports": self.service.admin_reports(status)})
            return
        if path == "/api/admin/users" and method == "GET":
            self._require_admin(user)
            self._json(200, {"users": self.service.admin_users()})
            return
        if path == "/api/admin/stats" and method == "GET":
            self._require_admin(user)
            self._json(200, self.service.admin_stats())
            return
        if path == "/api/admin/listings" and method == "GET":
            self._require_admin(user)
            self._json(200, {"listings": self.service.admin_listings()})
            return

        pieces = path.strip("/").split("/")
        if len(pieces) == 4 and pieces[:2] == ["api", "users"] and pieces[3] == "ratings":
            if method == "GET":
                self._json(200, self.service.ratings_summary(require_id(pieces[2])))
                return
        if len(pieces) == 3 and pieces[:2] == ["api", "books"]:
            listing_id = require_id(pieces[2])
            if method == "GET":
                self._json(200, {"book": self.service.get_listing(listing_id, user)})
                return
            if method == "PATCH":
                body = self._body()
                self._json(
                    200,
                    {"book": self.service.update_listing_status(user, listing_id, body.get("status", ""))},
                )
                return
            if method == "DELETE":
                self.service.delete_listing(user, listing_id)
                self._empty()
                return

        if len(pieces) == 4 and pieces[:2] == ["api", "books"] and pieces[3] == "report" and method == "POST":
            listing_id = require_id(pieces[2])
            self._json(201, self.service.create_report(user, listing_id, self._body()))
            return

        if len(pieces) == 3 and pieces[:2] == ["api", "favorites"]:
            listing_id = require_id(pieces[2])
            if method == "PUT":
                self.service.set_favorite(user, listing_id, True)
                self._empty()
                return
            if method == "DELETE":
                self.service.set_favorite(user, listing_id, False)
                self._empty()
                return
        if len(pieces) == 3 and pieces[:2] == ["api", "cart"]:
            listing_id = require_id(pieces[2])
            if method == "PUT":
                self.service.set_cart_item(user, listing_id, True)
                self._empty()
                return
            if method == "DELETE":
                self.service.set_cart_item(user, listing_id, False)
                self._empty()
                return
        if len(pieces) == 3 and pieces[:2] == ["api", "blocks"]:
            target_id = require_id(pieces[2])
            if method == "PUT":
                self.service.block_user(user, target_id, True)
                self._empty()
                return
            if method == "DELETE":
                self.service.block_user(user, target_id, False)
                self._empty()
                return
        if len(pieces) == 4 and pieces[:2] == ["api", "chats"] and pieces[3] == "messages":
            conversation_id = require_id(pieces[2])
            if method == "GET":
                try:
                    after = max(0, int(parse_qs(parsed.query).get("after", ["0"])[0]))
                except ValueError:
                    fail(400, "Message cursor must be an integer")
                self._json(
                    200,
                    {"messages": self.service.messages(user, conversation_id, after)},
                )
                return
            if method == "POST":
                self._json(
                    201,
                    {"message": self.service.send_message(user, conversation_id, self._body())},
                )
                return
        if len(pieces) == 4 and pieces[:2] == ["api", "admin"] and pieces[2] == "reports":
            self._require_admin(user)
            if method == "PATCH":
                report_id = require_id(pieces[3])
                self._json(
                    200,
                    {"report": self.service.resolve_report(report_id, self._body())},
                )
                return
        if len(pieces) == 5 and pieces[:2] == ["api", "admin"] and pieces[2] == "users" and pieces[4] == "password":
            self._require_admin(user)
            if method == "PATCH":
                body = self._body()
                password = body.get("password")
                if not isinstance(password, str) or not 12 <= len(password) <= 128:
                    fail(400, "New password must be between 12 and 128 characters")
                self.service.admin_reset_password(require_id(pieces[3]), password)
                self._json(200, {"ok": True})
                return
        if len(pieces) == 4 and pieces[:2] == ["api", "admin"] and pieces[2] == "users":
            self._require_admin(user)
            if method == "DELETE":
                self.service.delete_user(user, require_id(pieces[3]))
                self._empty()
                return
        if len(pieces) == 5 and pieces[:2] == ["api", "admin"] and pieces[2] == "books" and pieces[4] == "pin":
            self._require_admin(user)
            if method == "PATCH":
                self._json(200, self.service.pin_listing(require_id(pieces[3]), hours=1))
                return
        if len(pieces) == 4 and pieces[:2] == ["api", "admin"] and pieces[2] == "books":
            self._require_admin(user)
            if method == "DELETE":
                listing_id = require_id(pieces[3])
                self.service.delete_listing(user, listing_id, admin=True)
                self._empty()
                return
        fail(404, "Endpoint not found")

    def _handle(self) -> None:
        try:
            self._dispatch()
        except ApiError as error:
            self._json(error.status, {"error": error.message})
        except (BrokenPipeError, socket.timeout, TimeoutError):
            pass
        except Exception:
            logging.exception("Unhandled API error for %s %s", self.command, urlsplit(self.path).path)
            try:
                self._json(500, {"error": "The server could not complete this request"})
            except (BrokenPipeError, socket.timeout, TimeoutError):
                pass

    do_GET = _handle
    do_POST = _handle
    do_PUT = _handle
    do_PATCH = _handle
    do_DELETE = _handle
    do_OPTIONS = _handle


_auth_limiter = RateLimiter(limit=100, window_seconds=900)
_account_limiter = RateLimiter(limit=10, window_seconds=900)


def run_server(host: str, port: int) -> None:
    service = LibroLabService()
    handler = lambda *args, **kwargs: LibroLabHandler(*args, service=service, **kwargs)
    server = ThreadingHTTPServer((host, port), handler)
    server.daemon_threads = True
    logging.info("LibroLab API listening on http://%s:%s", host, port)
    logging.info("Data directory: %s", DATA_DIR)
    if host in {"0.0.0.0", "::"} and os.environ.get("LIBROLAB_HTTPS_PROXY") != "true":
        logging.warning("LAN mode uses unencrypted HTTP. Use only on a trusted development network.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logging.info("Stopping LibroLab API")
    finally:
        server.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(description="LibroLab API server")
    parser.add_argument("--host", default=os.environ.get("LIBROLAB_HOST", "127.0.0.1"))
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PORT", os.environ.get("LIBROLAB_PORT", "8765"))),
    )
    parser.add_argument(
        "--create-admin",
        action="store_true",
        help="Create the first administrator account interactively",
    )
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    service = LibroLabService()
    if args.create_admin:
        import getpass

        email = input("Admin email: ").strip()
        name = input("Admin display name: ").strip()
        city = input("Admin city: ").strip()
        password = getpass.getpass("Admin password (12+ characters): ")
        service.create_admin(email, name, city, password)
        print("Administrator created. Use the same email and password in Admin login.")
        return 0
    run_server(args.host, args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
