# Test LibroLab online without a payment card

Cloudflare Quick Tunnels can temporarily expose the existing API running on
your computer. Cloudflare's documentation says Quick Tunnels need no Cloudflare
account or domain. They are for testing, not production:

- Keep your computer, backend, and tunnel terminal running for the API to stay
  reachable.
- The generated `trycloudflare.com` hostname changes when a new tunnel starts.
  Update `api-config.js` and rebuild the APK after it changes.
- Anyone who knows the URL can reach the API. Share it only with people you
  intend to test with.
- There is no uptime guarantee. Use a proper persistent host for a public
  launch.

See the official [Quick Tunnel documentation](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/)
and [cloudflared installation instructions](https://developers.cloudflare.com/tunnel/downloads/).

## 1. Start the API locally

Open PowerShell at the project folder and run:

```powershell
$env:LIBROLAB_TRUST_PROXY = "true"
$env:LIBROLAB_HTTPS_PROXY = "true"
python .\backend\server.py --host 127.0.0.1 --port 8765
```

Keep this terminal open. The API listens only on this computer's loopback
interface; do not use the LAN script for a public tunnel.

## 2. Start the temporary tunnel

Install `cloudflared` from Cloudflare's official instructions. In a second
PowerShell window, run:

```powershell
cloudflared tunnel --url http://127.0.0.1:8765
```

Copy the `https://....trycloudflare.com` URL printed by the command and check
that this URL plus `/api/health` returns the LibroLab health response.
Keep this terminal open too.

## 3. Point the APK at the tunnel

Replace the contents of `api-config.js` with the following, using the URL from
the tunnel output:

```js
window.LIBROLAB_API_BASE = "https://YOUR-TUNNEL.trycloudflare.com/api";
```

Build the APK:

```powershell
.\android\build-apk.ps1
```

The APK is at `android\build\LibroLab.apk`. If the tunnel stops or its URL
changes, the app cannot reach the server until the tunnel restarts and the APK
is rebuilt with the new URL.

The SQLite database and uploaded photos remain on this computer under
`backend\data`. Back them up, keep the computer awake and connected, and do not
use this temporary tunnel as a reliable public launch.
