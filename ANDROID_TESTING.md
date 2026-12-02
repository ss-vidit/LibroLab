# LibroLab local backend and Android testing

LibroLab now uses a self-hosted HTTP API backed by SQLite. On a fresh install,
the database contains **no users, books, or sample conversations**. Users create
their own accounts; listings, photos, saved books, carts, blocks, and messages
are stored on the backend and shared across devices connected to that server.

## What is connected

- Email/password account registration and sign-in; passwords are stored as
  salted scrypt hashes, and API sessions expire after 30 days.
- Registration and profile city choices limited to Pune, Mathura, Ranchi, and
  Bhubaneswar.
- City-scoped book search, optional listing photos (up to three, with automatic
  front-cover cropping), category/price filters, saved books, and owner-only
  sold/delete actions. The cart API still exists but the app uses a
  meetup-and-message flow instead of a checkout.
- The listing form is a single screen: book name, category, condition, price,
  and optional photos; drafts are saved explicitly.
- A light "paper and ink" editorial marketplace interface with city-aware
  search, a featured book coverflow, category browsing, and consistent styling
  across home, detail, chat, profile, listing, and admin screens. Book covers
  use subtle 3D motion; reduced-motion preferences are respected.
- Persistent buyer/seller conversations, explicit contact sharing, and user
  blocking. There are no delivery charges or platform payments — buyers and
  sellers arrange the meetup, payment, and handover themselves.
- Listing reports and an administrator report queue.
- Server-enforced limits of five listings per rolling seven days and five new
  seller conversations per rolling 24 hours.

The cart is a meetup planning list, not a checkout. LibroLab does not collect
payments. The local backend does not send email or SMS, verify email ownership,
reset passwords, or provide Google OAuth. Admin accounts must be created by a
trusted operator on the backend machine.

## Run the API on Windows

Python 3.10+ is required; the backend uses only Python's standard library.

1. In a terminal at the project folder, run:

   ```powershell
   .\backend\run-backend.ps1
   ```

2. Keep that terminal open. The API listens on port `8765`. The first run
   creates `backend\data\librolab.sqlite3` and `backend\data\uploads\`.
3. If Windows Firewall prompts, allow access only on your private network.
4. The Android test build permits cleartext only for `localhost`, `127.0.0.1`,
   and `10.0.2.2`. The emulator can use `http://10.0.2.2:8765/api`, but a
   physical phone cannot reach a LAN address over HTTP with this build. For a
   physical device, use a public HTTPS URL (tunnel or permanent host) and
   rebuild the APK. If you temporarily widen the network-security config for
   LAN testing, do so only on a trusted private network.
5. Create a normal account in the app. No account is preconfigured.

If sign-up cannot reach the server, keep the backend terminal open and check
that the phone's configured address uses the computer's private Wi-Fi IPv4
address, not `127.0.0.1` or `10.0.2.2` (those addresses are for the computer
itself and the Android emulator). The app now reports a connection timeout
instead of leaving the sign-up button disabled.

To use location, allow LibroLab's location permission in the Android system
prompt and make sure device Location is turned on. If permission was denied
earlier, change it under Android Settings, Apps, LibroLab, Permissions,
Location. Location suggests the nearest supported city; if none is nearby, enter
choose Pune, Mathura, Ranchi, or Bhubaneswar manually. On Home, tap **Change
city** and select a city to save it and refresh listings without signing out.
The new city is also used for your next listing.

Administrators can review every account in the **Users** section of the admin
page, grouped by city. Listing reports remain available below the user list.

The API binds to all network interfaces only when started with the included
LAN script. To create an administrator, use a separate terminal:

```powershell
python .\backend\server.py --create-admin
```

The command prompts for the admin's email, display name, city, and password.
There is no default admin account or password.

## Public hosting

If you do not have a payment card, [NO_CARD_TESTING.md](./NO_CARD_TESTING.md)
shows how to test the existing backend online temporarily using a Cloudflare
Quick Tunnel. It needs no Cloudflare account or domain, but your computer must
stay on, the tunnel URL changes when restarted, and it has no uptime guarantee.
Use it for testing only.

For a no-cost self-managed deployment, follow [OCI_DEPLOYMENT.md](./OCI_DEPLOYMENT.md).
It configures an OCI Ubuntu VM, persistent SQLite and photo storage, and HTTPS
through Caddy. OCI Always Free capacity and availability are limited, and its
account signup may require payment-card verification; its idle-instance policy
also means this is not an uptime guarantee.

The root `render.yaml` is an alternative paid setup with persistent storage.
Review [Render pricing](https://render.com/pricing) before deploying; Render's
free service sleeps when idle and loses local files, so it cannot safely retain
this app's SQLite data and photos.

No permanent OCI or Render service has been provisioned. The current
`api-config.js` points to the local API at `http://127.0.0.1:8765/api`, which
works for a browser on the same computer. Set a public HTTPS URL and rebuild
the APK before installing it on another device. Keep the database and uploaded
photos backed up. This single-instance SQLite setup is for testing and
small-scale use; move to managed database and object storage before scaling to
multiple API instances or significant traffic.

## Build and install the Android test APK

```powershell
.\android\build-apk.ps1
```

The locally signed APK is written to `android\build\LibroLab.apk`. Android
loads bundled app files from a restricted local WebView origin and asks for
location permission only if the location button is used.

**Development-network warning:** the Android test APK permits cleartext only
for the local WebView origin and the emulator host. Do not reuse an important
password and do not expose this server directly to the internet. A public
deployment needs HTTPS, a production hosting/database plan, email verification
and password recovery, operational backups, and a release Android build signed
with a protected release keystore.

## Tests

```powershell
Set-Location .\backend
python -m unittest -v test_server.py
```

Integration tests run against temporary databases and remove their temporary
users and image files afterward; they do not populate the app's database.

## Research and implementation notes

The supplied requirements describe a city-based used-book marketplace,
photo listings, saved/cart items, buyer/seller chat, explicit phone sharing,
blocking, and an admin login. These now map to real API routes and persistent
records; mock Google sign-in and mock seller replies have been removed.

- OWASP recommends adaptive password hashing and lists scrypt with `N=2^17`,
  `r=8`, `p=1` as a baseline when Argon2id is unavailable. LibroLab uses these
  scrypt parameters from Python's standard library:
  [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).
- API authorization checks are applied to each listing, conversation, and
  administrative action, reflecting the OWASP API risks for broken object-
  level authorization, authentication, and resource consumption:
  [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/).
- Android recommends HTTPS and a Network Security Configuration that opts out
  of cleartext for release apps. Cleartext is enabled here only to make the
  self-hosted development API reachable:
  [Android Network Security Configuration](https://developer.android.com/privacy-and-security/security-config).

This backend is a working local/self-hosted foundation, not a deployed public
marketplace. Data lives on the computer running the API; closing that machine
or server makes the app unavailable until it is started again.
