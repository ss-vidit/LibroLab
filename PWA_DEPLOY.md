# LibroLab PWA + landing page deployment

This adds two public pages to the existing free PythonAnywhere app:

- `/` — landing page
- `/app/` — installable PWA (Add to Home Screen)

The API, `/api/health`, and `/privacy` keep working as before.

## What is in `librolab-pwa-deploy.zip`

```text
wsgi.py          updated: serves landing, PWA, privacy, API, and the APK download
server.py        updated: support contact on /privacy
web/             landing.html, terms.html, static assets
app/             index.html, app.js, api-config.js, sw.js, manifest, assets, logo
downloads/       LibroLab-v1.1.apk for the Download Android app link
```

## Deploy

1. Upload `librolab-pwa-deploy.zip` to `/home/prateekss/` on PythonAnywhere.
2. In a Bash console, unzip it into the folder the web app actually loads from:
   ```bash
   cd ~/librolab
   unzip -o ~/librolab-pwa-deploy.zip
   ```
3. PythonAnywhere **Web** tab → **Reload** `prateekss.pythonanywhere.com`.
4. Open:
   - `https://prateekss.pythonanywhere.com/`
   - `https://prateekss.pythonanywhere.com/app/`

## Verify

- Landing page loads with the phone preview.
- `/app/` shows the splash, then the LibroLab login screen.
- `https://prateekss.pythonanywhere.com/api/health` still returns `{"ok":true,"service":"librolab-api"}`.
- `/privacy` and `/terms` open.
- `/downloads/LibroLab-v1.1.apk` downloads the signed APK as a file.

## Notes

- The PWA is served from the same domain as the API, so there are no CORS issues.
- `sw.js` is served with `Cache-Control: no-cache` so updates appear quickly.
- Users on Android can choose **Add to Home Screen** from the browser menu. No APK install is required.
- PythonAnywhere free tier still needs the monthly **Run until 1 month from today** click.
