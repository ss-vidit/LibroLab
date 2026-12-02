# LibroLab — City-Based Used Book Marketplace

LibroLab is a lightweight, zero-dependency marketplace for buying and selling used books locally with readers in your city (**Pune**, **Mathura**, **Ranchi**, and **Bhubaneswar**). No in-app payments or delivery fees — buyers and sellers chat, share contact cards when ready, and arrange local handovers directly.

- **Live Web App & Landing Page:** https://prateekss.pythonanywhere.com/

## Architecture

- **Frontend / PWA** (`index.html`, `app.js`, `three-scene.js`, `sw.js`, `manifest.webmanifest`): Vanilla HTML/CSS/JS single-page app with offline asset caching, client-side cover auto-crop, 3D WebGL book preview (`three.min.js`), and an Admin Console.
- **Backend API** (`backend/server.py`): Dependency-free Python `ThreadingHTTPServer` backed by SQLite in WAL mode (`PRAGMA foreign_keys = ON`), `scrypt` password hashing, SHA-256 session tokens, magic-byte image validation, and IP/account rate limiting.
- **Deployment** (`pythonanywhere/wsgi.py`, `render.yaml`, `backend/setup-oci.sh`): WSGI adapter serving the landing page, PWA, and API together on PythonAnywhere (plus configs for Render and Oracle Cloud).
- **Android App** (`android/`): Lightweight native Java `WebView` wrapper (`MainActivity.java`) serving bundled assets via `shouldInterceptRequest` with strict origin/asset allowlists, built directly with Android SDK tools (`build-apk.ps1`, `store/build-aab.ps1`).

## Running Locally

```bash
# Start the API server (default: http://127.0.0.1:8765)
python backend/server.py

# Serve the frontend in another terminal
python -m http.server 8080
```

## Running Tests

```bash
python -m unittest discover -s backend -p "test_*.py" -v
```
