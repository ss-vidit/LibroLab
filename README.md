<p align="center">
  <img src="brand/librolab-icon-512.png" alt="LibroLab Logo" width="84" height="84">
</p>

<h1 align="center">LibroLab</h1>

<p align="center">
  <strong>A zero-dependency, city-based peer-to-peer marketplace for buying and selling used books locally.</strong>
</p>

<p align="center">
  <a href="https://prateekss.pythonanywhere.com/">Live Website</a> •
  <a href="https://prateekss.pythonanywhere.com/app/">Open Web App (PWA)</a> •
  <a href="#screenshots">Screenshots</a> •
  <a href="#architecture">Architecture</a> •
  <a href="#running-locally">Run Locally</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Backend-Pure%20Python%203-3776AB?style=flat-square" alt="Pure Python">
  <img src="https://img.shields.io/badge/Database-SQLite%20WAL-003B57?style=flat-square" alt="SQLite WAL">
  <img src="https://img.shields.io/badge/Frontend-Vanilla%20JS%20PWA-F7DF1E?style=flat-square" alt="Vanilla JS PWA">
  <img src="https://img.shields.io/badge/Android-WebView%20API%2023--35-3DDC84?style=flat-square" alt="Android">
  <img src="https://img.shields.io/badge/Tests-15%2F15%20Passing-4b6b4f?style=flat-square" alt="Tests Passing">
</p>

<p align="center">
  <img src="android/store/feature-graphic-1024x500.png" alt="LibroLab Feature Banner" width="100%">
</p>

---

## Overview

Selling a ?200–?600 used book online rarely makes sense with courier costs and platform commissions. **LibroLab** keeps book exchanges local across four supported cities (**Pune**, **Mathura**, **Ranchi**, and **Bhubaneswar**) with **no in-app payment gateway**—readers browse listings in their city, message each other in-app, share contact cards only when ready, and meet locally to hand over the book.

### Key Features

- **City-Scoped Discovery:** Listings, search, and chats are strictly scoped to the user's selected city (with optional GPS city suggestion).
- **3D Interactive Welcome Stage:** Lightweight WebGL book preview powered by bundled `three.min.js` (`three-scene.js`).
- **Smart Cover Auto-Crop:** Client-side HTML5 Canvas edge detection (`cropBookCover`) crops and compresses uploaded book photos before sending them to the server.
- **Privacy-First Chat & Contact Cards:** Phone numbers and meetup addresses are never public; they are shared only when a user explicitly taps **Share contact card** in a conversation.
- **Sold-Listing Privacy Purge:** Marking a book as `sold` retains the record for city sales/revenue metrics while permanently deleting all listing photos from disk and purging chats, favorites, cart items, and reports.
- **Moderation & Admin Console:** Bidirectional user blocking, listing reporting, 1–5 star ratings, 1-hour listing pinning, password resets, and city-by-city analytics.
- **Zero External Dependencies:** Pure Python standard library backend, vanilla HTML/CSS/JS PWA, and a Gradle-free native Android WebView wrapper.

---

## Screenshots

| Welcome & 3D Preview | City Feed & Discovery | Sell & Auto-Crop | Public Landing Page |
| :---: | :---: | :---: | :---: |
| <img src="android/store/screenshots/1-welcome.png" alt="Welcome Screen" width="200"> | <img src="android/store/screenshots/2-home.png" alt="Home Screen" width="200"> | <img src="android/store/screenshots/3-sell.png" alt="Sell Screen" width="200"> | <img src="pythonanywhere/web/static/preview-home.png" alt="Landing Preview" width="200"> |

---

## Architecture

```text
+--------------------------+   +--------------------------+   +--------------------------+
¦  Android App (APK / AAB) ¦   ¦    Browser PWA (/app/)   ¦   ¦   Landing & SEO (/)      ¦
¦  MainActivity.java       ¦   ¦    index.html + app.js   ¦   ¦   landing.html + sitemap ¦
¦  (local assets WebView)  ¦   ¦    + sw.js offline cache ¦   ¦   robots.txt + JSON-LD   ¦
+--------------------------+   +--------------------------+   +--------------------------+
             ¦ HTTPS                        ¦ HTTPS                        ¦ HTTPS
             +------------------------------+------------------------------+
                                            ?
                             +------------------------------+
                             ¦   PythonAnywhere WSGI        ¦
                             ¦   pythonanywhere/wsgi.py     ¦
                             +------------------------------+
                                            ?
                             +------------------------------+
                             ¦   Backend API (server.py)    ¦
                             ¦   LibroLabHandler + Service  ¦
                             +------------------------------+
                                    ?               ?
                       +-----------------+   +-----------------+
                       ¦ SQLite (WAL)    ¦   ¦ Disk Media      ¦
                       ¦ 11 Tables       ¦   ¦ /media/*.jpg    ¦
                       +-----------------+   +-----------------+
```

### Tech Stack

| Layer | Technology | Details |
| :--- | :--- | :--- |
| **Frontend / PWA** | HTML5, CSS3, ES6+ JS, Three.js | Single-page app (`index.html`, `app.js`), offline shell via `sw.js` (`librolab-v49`), 12s live polling |
| **Backend API** | Python 3 (`ThreadingHTTPServer`) | Dependency-free REST API (`backend/server.py`) with 11-table SQLite WAL database |
| **Hosting** | PythonAnywhere WSGI | `pythonanywhere/wsgi.py` adapts WSGI `environ` to `LibroLabHandler` (also includes `render.yaml` & `setup-oci.sh`) |
| **Android** | Java (`android.webkit.WebView`) | Serves bundled assets from `http://localhost/assets/` via `shouldInterceptRequest`; built directly with `javac`, `d8`, `aapt`/`aapt2`, `bundletool` |

---

## Security & Privacy Design

- **Password Hashing:** `scrypt` (`N=2^16, r=8, p=1`) serialized via a semaphore to bound memory on small hosts, plus constant-time `hmac.compare_digest` and dummy-hash timing equalization on login.
- **Session Tokens:** Cryptographically random bearer tokens stored only as `SHA-256` hex digests in SQLite with a 30-day TTL.
- **Atomic Abuse Controls:** `BEGIN IMMEDIATE` transactions enforce server-side limits (5 listings per 7 days, 5 new seller chats per 24 hours, 40 messages per 5 minutes) alongside IP-based auth rate limiting.
- **Proxy-Safe IP Extraction:** `X-Forwarded-For` is trusted only when `LIBROLAB_TRUST_PROXY=true` and the direct peer is loopback/private.
- **Strict Media Validation:** Photo uploads validate Base64 Data URLs, enforce `1.5 MB` per-photo / `4 MB` combined limits, verify binary magic bytes (`JPEG`, `PNG`, `WEBP`), and store files under random UUID names.
- **Android WebView Hardening:** Global cleartext traffic is disabled (`usesCleartextTraffic="false"`); local asset loading is locked to an explicit file allowlist on `http://localhost`.

---

## Project Structure

```text
LibroLab/
+-- index.html                  # PWA single-page shell & CSS design system
+-- app.js                      # Frontend router, API client, cover cropper, chat, admin UI
+-- api-config.js               # Backend API base URL configuration
+-- three-scene.js              # WebGL 3D book preview stage
+-- sw.js                       # Service worker for offline static asset caching
+-- manifest.webmanifest        # PWA manifest
+-- backend/
¦   +-- server.py               # Zero-dependency REST API & SQLite service
¦   +-- test_server.py          # 15 end-to-end integration tests
¦   +-- setup-oci.sh            # Oracle Cloud deployment script
+-- pythonanywhere/
¦   +-- wsgi.py                 # WSGI adapter serving landing, PWA, SEO & API
¦   +-- web/                    # landing.html, terms.html, robots.txt, sitemap.xml
+-- android/
¦   +-- AndroidManifest.xml     # Permissions, SDK targets (23–35), security config
¦   +-- build-apk.ps1           # Direct SDK APK build & signing script
¦   +-- src/.../MainActivity.java
¦   +-- store/                  # Play Store screenshots, feature graphic & AAB build script
+-- brand/                      # SVG & PNG brand logos and icons
+-- render.yaml                 # Render deployment blueprint
```

---

## Running Locally

### 1. Start the Backend API

```bash
python backend/server.py
# Listening on http://127.0.0.1:8765
```

### 2. Serve the Frontend

```bash
python -m http.server 8080
# Open http://localhost:8080/index.html
```

*(Note: `api-config.js` points to the live PythonAnywhere backend by default. Clear `window.LIBROLAB_API_BASE` in `api-config.js` to point the local frontend at `http://127.0.0.1:8765/api`.)*

### 3. Run the Integration Test Suite

```bash
python -m unittest discover -s backend -p "test_*.py" -v
```

Covers authentication, 12-character password enforcement, city normalization, mutual user blocking, owner-only mutations, weekly listing quotas, magic-byte photo validation, sold-listing privacy purging, ratings, and admin endpoints (**15/15 tests passing**).

---

## Building the Android APK

Requires Android SDK Build Tools (`36.0.0` / platform `android-36`) and JDK:

```powershell
# Build debug/local-signed APK
.\android\build-apk.ps1

# Build Play Store release AAB (requires signing keystore & env var)
$env:LIBROLAB_RELEASE_PASSWORD = "<your-keystore-password>"
.\android\store\build-aab.ps1
```
