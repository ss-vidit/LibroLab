# LibroLab — Play Store submission checklist

## Build artifact

- **Signed AAB:** `android/store/LibroLab-release.aab`
- **Package:** `app.librolab.mobile`
- **Version code:** 2 · **Version name:** 1.1
- **Target SDK:** 35 · **Min SDK:** 23
- **Release keystore:** `android/store/librolab-release.keystore`
  - Alias: `librolab`
  - Store/key password: set `LIBROLAB_RELEASE_PASSWORD` in your environment. The value is not stored in this repository.
  - **Back this keystore and its password up privately. If you lose them you cannot update the app.**

The AAB was built with `aapt2` (proto format) + `bundletool 1.17.2`, then signed with `jarsigner` (SHA-256withRSA). Verified with `jarsigner -verify`.

> The AAB bundles the current web assets. If you change `index.html`, `app.js`, or `api-config.js`, rebuild the AAB before uploading.

## Store listing

| Field | Value |
|---|---|
| App name | LibroLab |
| Short description | Buy and sell used books with readers in your city |
| Category | Shopping (or Education → Books & Reference) |
| Tags | used books, marketplace, books, Pune, Mathura, Ranchi, Bhubaneswar |
| Content rating | Everyone |
| App type | Physical goods / marketplace |
| Ads | No ads declared |

### Full description

LibroLab is a city-based marketplace for buying and selling used books. List a book with a photo, set your price, and message local readers to arrange a meetup. No delivery fees, no platform checkout — you agree on payment and handover directly with the buyer or seller.

- Browse books in Pune, Mathura, Ranchi, and Bhubaneswar
- Create a listing with a book name, category, condition, price, and up to three photos
- Auto-crop the front cover so your listing looks its best
- Save books, message sellers, share contact details explicitly, and block users
- Reports and an admin console keep the marketplace trustworthy

## Graphics

- `android/store/ic_launcher-512.png` — 512×512 app icon
- `android/store/feature-graphic-1024x500.png` — 1024×500 feature graphic
- `android/store/screenshots/1-welcome.png`
- `android/store/screenshots/2-home.png`
- `android/store/screenshots/3-sell.png`

Play Console requires at least 2 phone screenshots; the three above are 430px wide. If the console rejects their aspect ratio, re-capture on a real device at 1080×1920.

## Privacy policy

- Local copy: `PRIVACY_POLICY.md`
- Live URL: `https://prateekss.pythonanywhere.com/privacy`

Play Console requires a public URL. The tunnel URL is temporary — before submission, host the policy on a permanent page (GitHub Pages, your website, etc.) and paste that URL into the **Privacy policy** field.

## Data safety declaration

| Data | Collected | Purpose | Encrypted in transit | Shared |
|---|---|---|---|---|
| Email, name, city, phone (optional) | Yes | Account, city-scoped listings | Yes (HTTPS) | Other chat participants only if you share contact |
| Photos | Yes (listing photos) | Show the book | Yes | Publicly accessible by URL |
| Messages | Yes | Buyer/seller chat | Yes | Conversation participants only |
| Approximate location (city) | Only if GPS tapped | Suggest nearest supported city | Yes | Not stored as coordinates |
| Session token, IP, request logs | Yes | Authentication and abuse prevention | Yes | Infrastructure providers |

No data is sold, no third-party ads, no payment data collected in the app.

## Permissions justification

- `INTERNET` — required to call the API.
- `ACCESS_COARSE_LOCATION` / `ACCESS_FINE_LOCATION` — optional; only used when the user taps the GPS button on sign-up to suggest a supported city.
- `POST_NOTIFICATIONS` — optional; lets the app show local notifications for new chat activity while it is running.

## Before you click Publish

1. **Permanent backend.** The current Cloudflare Quick Tunnel can change URL or go offline. Move the API to a permanent HTTPS host (see `OCI_DEPLOYMENT.md`) and update `api-config.js`, then rebuild the AAB.
2. **Upload the AAB**, not the APK.
3. **Privacy policy URL** — replace the temporary tunnel URL.
4. **Real-device test** — install the AAB-generated APK on at least one phone before release. Emulation cannot verify touch targets, safe areas, keyboard behavior, or WebView rendering.
5. **Store signing** — Play Console may offer to sign the app for you. If you opt in, keep your local keystore safe anyway.
6. **App access / tester accounts** — if you add a login requirement, provide the admin test account (password held privately) or a normal test account. Public support contact: `librolab.support@gmail.com`.

## What could not be verified here

- Real-device performance, touch feel, safe-area insets, keyboard overlap, and WebView rendering must be checked on hardware.
- Play Console may require a different screenshot size, a specific app content rating questionnaire, or a target-API compliance declaration for the current year.
