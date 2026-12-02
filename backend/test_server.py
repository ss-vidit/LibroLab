import base64
import json
import os
import tempfile
import threading
import unittest
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

from server import LibroLabHandler, LibroLabService, _account_limiter, _auth_limiter, request_client_ip


ONE_PIXEL_PNG = base64.b64encode(
    bytes.fromhex(
        "89504e470d0a1a0a0000000d4948445200000001000000010804000000b51c0c02"
        "0000000b4944415478da63fcff1f00030200efbfa10000000049454e44ae426082"
    )
).decode("ascii")


class ApiIntegrationTests(unittest.TestCase):
    def test_password_requires_twelve_characters(self):
        status, response = self.call(
            "POST",
            "/api/auth/register",
            {
                "email": "long-password@example.invalid",
                "name": "Long Password",
                "city": "Pune",
                "password": "twelvechars1",
            },
        )
        self.assertEqual(status, 201, response)

        status, response = self.call(
            "POST",
            "/api/auth/register",
            {
                "email": "short-password@example.invalid",
                "name": "Short Password",
                "city": "Pune",
                "password": "elevenchars",
            },
        )
        self.assertEqual(status, 400, response)
        self.assertIn("between 12 and 128", response["error"])

    def test_proxy_ip_is_used_only_when_proxy_trust_is_enabled(self):
        forwarded_for = "198.51.100.24, 203.0.113.9"
        with patch.dict(os.environ, {"LIBROLAB_TRUST_PROXY": "true"}):
            self.assertEqual(request_client_ip("10.0.0.3", forwarded_for), "203.0.113.9")
            self.assertEqual(request_client_ip("10.0.0.3", "invalid"), "10.0.0.3")
        with patch.dict(os.environ, {"LIBROLAB_TRUST_PROXY": "false"}):
            self.assertEqual(request_client_ip("10.0.0.3", forwarded_for), "10.0.0.3")

    def setUp(self):
        # Each test runs in isolation; do not leak the module-level auth limiter.
        with _auth_limiter.lock:
            _auth_limiter.events.clear()
        with _account_limiter.lock:
            _account_limiter.events.clear()
        self.temp = tempfile.TemporaryDirectory(prefix="librolab-api-")
        root = self.temp.name
        self.service = LibroLabService(
            db_path=Path(root) / "test.sqlite3",
            media_dir=Path(root) / "uploads",
        )
        handler = partial(LibroLabHandler, service=self.service)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.httpd.daemon_threads = True
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.httpd.server_port}"
        self.seller = self.register("seller@example.invalid", "Seller Name", "Pune")
        self.buyer = self.register("buyer@example.invalid", "Buyer Name", "Pune")

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=3)
        self.temp.cleanup()

    def call(self, method, path, body=None, token=None):
        headers = {}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urlopen(request, timeout=5) as response:
                payload = response.read()
                return response.status, json.loads(payload) if payload else None
        except HTTPError as error:
            with error:
                payload = error.read()
            return error.code, json.loads(payload) if payload else None

    def register(self, email, name, city):
        status, response = self.call(
            "POST",
            "/api/auth/register",
            {
                "email": email,
                "name": name,
                "city": city,
                "password": "Correct horse battery staple 44",
            },
        )
        self.assertEqual(status, 201, response)
        self.assertNotIn("password", response["user"])
        return response

    def create_book(self, token, title="A real used book"):
        status, response = self.call(
            "POST",
            "/api/books",
            {
                "t": title,
                "a": "A. Writer",
                "p": 120,
                "c": "Good",
                "k": "Academic",
                "ph": [f"data:image/png;base64,{ONE_PIXEL_PNG}"],
            },
            token,
        )
        self.assertEqual(status, 201, response)
        return response["book"]

    def test_empty_account_and_real_marketplace_flow(self):
        status, response = self.call(
            "GET", "/api/books?city=Pune", token=self.buyer["token"]
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["books"], [])

        book = self.create_book(self.seller["token"])
        status, response = self.call(
            "GET", "/api/books?city=Pune", token=self.buyer["token"]
        )
        self.assertEqual(status, 200)
        self.assertEqual([item["id"] for item in response["books"]], [book["id"]])
        self.assertEqual(response["books"][0]["sel"], "Seller Name")

        status, response = self.call(
            "GET", "/api/books?city=Delhi", token=self.buyer["token"]
        )
        self.assertEqual(status, 403)
        status, response = self.call(
            "GET", "/api/me/limits", token=self.buyer["token"]
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["listingsUsed"], 0)
        self.assertEqual(response["newChatsUsed"], 0)

        image_path = self.service.media_dir / book["ph"][0].rsplit("/", 1)[1]
        self.assertTrue(image_path.is_file())
        self.assertEqual(
            urlopen(self.base + book["ph"][0], timeout=5).headers.get_content_type(),
            "image/png",
        )

        status, _ = self.call(
            "PUT", f"/api/favorites/{book['id']}", token=self.buyer["token"]
        )
        self.assertEqual(status, 204)
        status, response = self.call("GET", "/api/favorites", token=self.buyer["token"])
        self.assertEqual([item["id"] for item in response["books"]], [book["id"]])

        status, _ = self.call(
            "PUT", f"/api/cart/{book['id']}", token=self.buyer["token"]
        )
        self.assertEqual(status, 204)
        status, response = self.call("GET", "/api/cart", token=self.buyer["token"])
        self.assertEqual([item["id"] for item in response["books"]], [book["id"]])
        status, _ = self.call("PUT", f"/api/cart/{book['id']}", token=self.seller["token"])
        self.assertEqual(status, 400)

        status, response = self.call(
            "POST",
            "/api/chats",
            {"listingId": book["id"]},
            self.buyer["token"],
        )
        self.assertEqual(status, 200, response)
        conversation_id = response["chat"]["id"]
        status, _ = self.call(
            "POST",
            f"/api/chats/{conversation_id}/messages",
            {"body": "Is this book still available?"},
            self.buyer["token"],
        )
        self.assertEqual(status, 201)
        status, response = self.call(
            "PATCH", "/api/me",
            {"phone": "9876543210", "address": "12 Main Street, Pune"},
            self.buyer["token"],
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["user"]["address"], "12 Main Street, Pune")
        status, response = self.call(
            "POST",
            f"/api/chats/{conversation_id}/messages",
            {"shareDetails": True},
            self.buyer["token"],
        )
        self.assertEqual(status, 201)
        status, response = self.call(
            "GET",
            f"/api/chats/{conversation_id}/messages",
            token=self.seller["token"],
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["messages"][0]["body"], "Is this book still available?")
        self.assertTrue(response["messages"][1]["contact"])
        self.assertEqual(response["messages"][1]["contact"]["name"], "Buyer Name")
        self.assertEqual(response["messages"][1]["contact"]["phone"], "9876543210")
        self.assertEqual(response["messages"][1]["contact"]["address"], "12 Main Street, Pune")

        outsider = self.register("outsider@example.invalid", "Other Person", "Pune")
        status, _ = self.call(
            "GET",
            f"/api/chats/{conversation_id}/messages",
            token=outsider["token"],
        )
        self.assertEqual(status, 403)

        status, _ = self.call(
            "POST",
            f"/api/books/{book['id']}/report",
            {"reason": "The listing information looks misleading"},
            self.buyer["token"],
        )
        self.assertEqual(status, 201)
        status, _ = self.call(
            "GET", "/api/admin/reports", token=self.buyer["token"]
        )
        self.assertEqual(status, 403)

        self.service.create_admin(
            "admin@example.invalid",
            "Admin",
            "Pune",
            "Admin only password 55",
        )
        status, admin = self.call(
            "POST",
            "/api/auth/login",
            {
                "email": "admin@example.invalid",
                "password": "Admin only password 55",
            },
        )
        self.assertEqual(status, 200)
        status, response = self.call(
            "GET", "/api/admin/reports", token=admin["token"]
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(response["reports"]), 1)

        status, _ = self.call(
            "PATCH",
            f"/api/admin/reports/{response['reports'][0]['id']}",
            {"status": "resolved", "removeListing": True},
            admin["token"],
        )
        self.assertEqual(status, 200)
        status, response = self.call(
            "GET", "/api/books?city=Pune", token=self.buyer["token"]
        )
        self.assertEqual(response["books"], [])

    def test_changing_city_keeps_session_and_refreshes_city_filtered_listings(self):
        status, response = self.call(
            "PATCH",
            "/api/me",
            {"city": "Ranchi"},
            token=self.seller["token"],
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["user"]["city"], "Ranchi")
        book = self.create_book(self.seller["token"])

        status, response = self.call(
            "PATCH",
            "/api/me",
            {"city": "Ranchi"},
            token=self.buyer["token"],
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["user"]["city"], "Ranchi")

        status, response = self.call("GET", "/api/me", token=self.buyer["token"])
        self.assertEqual(status, 200)
        self.assertEqual(response["user"]["city"], "Ranchi")
        status, response = self.call(
            "GET", "/api/books?city=Ranchi", token=self.buyer["token"]
        )
        self.assertEqual(status, 200)
        self.assertEqual([item["id"] for item in response["books"]], [book["id"]])

    def test_user_cities_are_restricted_and_normalized(self):
        status, response = self.call(
            "POST",
            "/api/auth/register",
            {
                "email": "outside@example.invalid",
                "name": "Outside User",
                "city": "Delhi",
                "password": "Correct horse battery staple 44",
            },
        )
        self.assertEqual(status, 400)
        self.assertIn("Pune, Mathura, Ranchi, Bhubaneswar", response["error"])

        status, response = self.call(
            "PATCH",
            "/api/me",
            {"city": "mAtHuRa"},
            token=self.buyer["token"],
        )
        self.assertEqual(status, 200)
        self.assertEqual(response["user"]["city"], "Mathura")
        status, response = self.call(
            "PATCH",
            "/api/me",
            {"city": "Delhi"},
            token=self.buyer["token"],
        )
        self.assertEqual(status, 400)

    def test_admin_can_list_all_users_but_regular_users_cannot(self):
        status, response = self.call(
            "GET", "/api/admin/users", token=self.buyer["token"]
        )
        self.assertEqual(status, 403)

        self.service.create_admin(
            "admin@example.invalid",
            "Admin User",
            "Ranchi",
            "Admin only password 55",
        )
        status, admin = self.call(
            "POST",
            "/api/auth/login",
            {
                "email": "admin@example.invalid",
                "password": "Admin only password 55",
            },
        )
        self.assertEqual(status, 200)

        status, response = self.call(
            "GET", "/api/admin/users", token=admin["token"]
        )
        self.assertEqual(status, 200)
        users = response["users"]
        self.assertEqual(
            {item["email"] for item in users},
            {"seller@example.invalid", "buyer@example.invalid", "admin@example.invalid"},
        )
        self.assertEqual(
            {item["city"] for item in users},
            {"Pune", "Ranchi"},
        )
        self.assertTrue(all("password_hash" not in item and "phone" not in item for item in users))

    def test_owner_checks_blocking_and_server_side_listing_limit(self):
        first = self.create_book(self.seller["token"])
        status, _ = self.call(
            "PATCH",
            f"/api/books/{first['id']}",
            {"status": "sold"},
            self.buyer["token"],
        )
        self.assertEqual(status, 403)

        for index in range(4):
            self.create_book(self.seller["token"], f"Book {index + 2}")
        status, response = self.call(
            "POST",
            "/api/books",
            {
                "t": "Sixth book",
                "a": "A. Writer",
                "p": 120,
                "c": "Good",
                "k": "Academic",
                "ph": [f"data:image/png;base64,{ONE_PIXEL_PNG}"],
            },
            self.seller["token"],
        )
        self.assertEqual(status, 429)
        self.assertIn("five listings", response["error"])

        status, _ = self.call(
            "PUT",
            f"/api/blocks/{self.seller['user']['id']}",
            token=self.buyer["token"],
        )
        self.assertEqual(status, 204)
        status, response = self.call(
            "GET", "/api/books?city=Pune", token=self.buyer["token"]
        )
        self.assertEqual(response["books"], [])

        status, _ = self.call(
            "DELETE",
            f"/api/blocks/{self.seller['user']['id']}",
            token=self.buyer["token"],
        )
        self.assertEqual(status, 204)
        status, response = self.call(
            "GET", "/api/books?city=Pune", token=self.buyer["token"]
        )
        self.assertEqual(len(response["books"]), 5)

    def test_listing_without_photos_is_allowed(self):
        status, response = self.call(
            "POST",
            "/api/books",
            {
                "t": "No photo book",
                "a": "—",
                "p": 150,
                "c": "Good",
                "k": "Fiction",
                "ph": [],
            },
            self.seller["token"],
        )
        self.assertEqual(status, 201, response)
        self.assertEqual(response["book"]["ph"], [])

    def test_admin_delete_frees_email_for_reuse(self):
        self.service.create_admin("delete-admin@example.invalid", "Delete Admin", "Pune", "AdminPass123")
        status, admin = self.call(
            "POST", "/api/auth/login",
            {"email": "delete-admin@example.invalid", "password": "AdminPass123"},
        )
        self.assertEqual(status, 200)

        payload = {
            "email": "recycle@example.invalid",
            "name": "First User",
            "city": "Pune",
            "password": "longpassword123",
        }
        status, first = self.call("POST", "/api/auth/register", payload)
        self.assertEqual(status, 201, first)
        old_token = first["token"]

        status, _ = self.call(
            "DELETE", f"/api/admin/users/{first['user']['id']}", token=admin["token"]
        )
        self.assertEqual(status, 204)

        # The old session no longer works and the email is available again.
        status, _ = self.call("GET", "/api/me", token=old_token)
        self.assertEqual(status, 401)
        payload["name"] = "Second User"
        status, second = self.call("POST", "/api/auth/register", payload)
        self.assertEqual(status, 201, second)
        self.assertNotEqual(second["user"]["id"], first["user"]["id"])

    def test_marking_sold_purges_deal_data_but_keeps_sales_record(self):
        book = self.create_book(self.seller["token"])
        filename = book["ph"][0].rsplit("/", 1)[1]
        path = self.service.media_dir / filename
        self.assertTrue(path.exists())

        self.call("PUT", f"/api/favorites/{book['id']}", token=self.buyer["token"])
        self.call("PUT", f"/api/cart/{book['id']}", token=self.buyer["token"])
        chat = self.call("POST", "/api/chats", {"listingId": book["id"]}, self.buyer["token"])[1]
        self.call(
            "POST", f"/api/chats/{chat['chat']['id']}/messages",
            {"body": "Is it available?"}, self.buyer["token"],
        )

        status, response = self.call(
            "PATCH", f"/api/books/{book['id']}", {"status": "sold"}, self.seller["token"]
        )
        self.assertEqual(status, 200)
        self.assertTrue(response["book"]["sold"])
        self.assertEqual(response["book"]["ph"], [])

        self.assertFalse(path.exists())
        self.assertEqual(self.call("GET", "/api/favorites", token=self.buyer["token"])[1]["books"], [])
        self.assertEqual(self.call("GET", "/api/cart", token=self.buyer["token"])[1]["books"], [])
        self.assertEqual(self.call("GET", "/api/chats", token=self.buyer["token"])[1]["chats"], [])

        self.service.create_admin("sold-admin@example.invalid", "Sold Admin", "Pune", "AdminPass123")
        admin = self.call(
            "POST", "/api/auth/login",
            {"email": "sold-admin@example.invalid", "password": "AdminPass123"},
        )[1]["token"]
        stats = self.call("GET", "/api/admin/stats", token=admin)[1]
        self.assertEqual(stats["totalSold"], 1)
        self.assertEqual(stats["totalRevenue"], book["p"])

    def test_ratings_and_admin_password_reset(self):
        book = self.create_book(self.seller["token"])
        chat = self.call("POST", "/api/chats", {"listingId": book["id"]}, self.buyer["token"])[1]
        conversation_id = chat["chat"]["id"]
        status, rating = self.call("POST", "/api/ratings", {
            "conversationId": conversation_id, "stars": 5, "comment": "Great seller"
        }, self.buyer["token"])
        self.assertEqual(status, 201)
        self.assertEqual(rating["ratedId"], self.seller["user"]["id"])
        status, _ = self.call("POST", "/api/ratings", {
            "conversationId": conversation_id, "stars": 4
        }, self.buyer["token"])
        self.assertEqual(status, 409)
        summary = self.call("GET", f"/api/users/{self.seller['user']['id']}/ratings", token=self.buyer["token"])[1]
        self.assertEqual(summary.get("count"), 1, str(summary))
        self.assertEqual(summary["average"], 5.0)

        self.service.create_admin("reset-admin@example.invalid", "Reset Admin", "Pune", "AdminPass123")
        admin = self.call("POST", "/api/auth/login", {
            "email": "reset-admin@example.invalid", "password": "AdminPass123"
        })[1]["token"]
        status, _ = self.call("PATCH", f"/api/admin/users/{self.buyer['user']['id']}/password", {
            "password": "newpassword123"
        }, admin)
        self.assertEqual(status, 200)
        self.assertEqual(self.call("GET", "/api/me", token=self.buyer["token"])[0], 401)
        status, _ = self.call("POST", "/api/auth/login", {
            "email": self.buyer["user"]["email"], "password": "newpassword123"
        })
        self.assertEqual(status, 200)

    def test_admin_stats_report_city_breakdown(self):
        self.service.create_admin("stats@example.invalid", "Stats Admin", "Pune", "AdminPass123")
        status, admin = self.call(
            "POST", "/api/auth/login",
            {"email": "stats@example.invalid", "password": "AdminPass123"},
        )
        self.assertEqual(status, 200)
        book = self.create_book(self.seller["token"])
        self.call("PATCH", f"/api/books/{book['id']}", {"status": "sold"}, self.seller["token"])
        status, stats = self.call("GET", "/api/admin/stats", token=admin["token"])
        self.assertEqual(status, 200)
        self.assertEqual(stats["totalUsers"], 3)
        self.assertEqual(stats["totalSold"], 1)
        self.assertEqual(stats["totalRevenue"], book["p"])
        self.assertIn("usersByCity", stats)
        self.assertIn("revenueByCity", stats)

    def test_blocking_applies_to_favorites_and_cart(self):
        book = self.create_book(self.seller["token"])
        status, _ = self.call(
            "PUT", f"/api/blocks/{self.seller['user']['id']}", token=self.buyer["token"]
        )
        self.assertEqual(status, 204)
        status, _ = self.call("PUT", f"/api/favorites/{book['id']}", token=self.buyer["token"])
        self.assertEqual(status, 403)
        status, _ = self.call("PUT", f"/api/cart/{book['id']}", token=self.buyer["token"])
        self.assertEqual(status, 403)

    def test_deleting_listing_removes_its_photos(self):
        book = self.create_book(self.seller["token"])
        filename = book["ph"][0].rsplit("/", 1)[1]
        path = self.service.media_dir / filename
        self.assertTrue(path.exists())
        status, _ = self.call("DELETE", f"/api/books/{book['id']}", token=self.seller["token"])
        self.assertEqual(status, 204)
        self.assertFalse(path.exists())

    def test_bad_password_and_invalid_photo_are_rejected(self):
        status, response = self.call(
            "POST",
            "/api/auth/login",
            {"email": "seller@example.invalid", "password": "wrong password"},
        )
        self.assertEqual(status, 401)
        self.assertEqual(response["error"], "Email or password is incorrect")

        status, response = self.call(
            "POST",
            "/api/books",
            {
                "t": "Not an image",
                "a": "A. Writer",
                "p": 10,
                "c": "Good",
                "k": "Academic",
                "ph": ["data:image/png;base64,SGVsbG8="],
            },
            self.seller["token"],
        )
        self.assertEqual(status, 400)
        self.assertIn("content", response["error"])


if __name__ == "__main__":
    unittest.main()
