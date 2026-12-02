# Free, no-card permanent hosting (PythonAnywhere Beginner)

This works without a credit card and does not depend on your computer staying on.
Free tier limits are small but enough for testing and a small reader community:
one web app, HTTPS on `<username>.pythonanywhere.com`, 512 MB storage, persistent files.

## 1. Create the free account

1. Go to https://www.pythonanywhere.com/pricing/
2. Under **Explore with a limited account**, choose **Create a Beginner account**.
3. Register with an email. No card is required.

Send me your chosen username (not the password) when done.

## 2. Upload the app files

1. In PythonAnywhere, open the **Files** page.
2. Create a folder: `/home/<your-username>/librolab/`
3. Upload both files from `pythonanywhere-deploy.zip`:
   - `server.py`
   - `wsgi.py`
4. The app will create its database and upload folder at `/home/<your-username>/librolab-data/` automatically on first request.

## 3. Create the web app

1. Open the **Web** tab.
2. Click **Add a new web app**.
3. Choose **Manual configuration** → **Python 3.11** (or 3.10).
4. Set:
   - Source code directory: `/home/<your-username>/librolab`
   - WSGI configuration file: `/home/<your-username>/librolab/wsgi.py`
5. Click **Reload**.

## 4. Verify

Open:

```
https://<your-username>.pythonanywhere.com/api/health
```

Expected:

```json
{"ok":true,"service":"librolab-api"}
```

Also check:

```
https://<your-username>.pythonanywhere.com/privacy
```

Once those work, send me the URL. I will:
- update `api-config.js` and the privacy-policy URL,
- rebuild the signed APK and AAB,
- give you a final APK you can share.

## Notes

- PythonAnywhere free accounts have restricted outbound internet. LibroLab does not need outbound internet; OCR/catalogue code was removed.
- The Android app loads its own UI from bundled assets; only API calls go to this URL.
- Live updates still work: the app polls listings/inbox every 12 seconds while open.
- For heavier traffic you will eventually need a paid host, but this removes the "failed to fetch" problem caused by the temporary tunnel and your computer being offline.
