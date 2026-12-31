# Portal App Icon (installable app icon, set from the desk)

The Student, Parent and Faculty portals install as apps (PWA). Their icon can be changed from the
desk without a deploy.

## Where

**Student / Parent / Faculty Portal Settings > Branding > App Icon (installed app)** (`pwa_icon`,
Attach Image), next to Portal Logo and Portal Favicon. Each portal has its own. Blank = the
portal's built-in icon (`/assets/slcm/pwa/<portal>/`).

| Field | Used for |
|---|---|
| Portal Logo | Navbar logo inside the portal |
| Portal Favicon | Browser tab icon (overrides the App Icon's 32 px tab icon on portal pages) |
| **App Icon** | Home-screen / app-switcher icon, Android adaptive icon, iPhone icon, notification icon, offline page, sign-in page tab icon |

## What happens on save (`slcm/portal_pwa/icons.py`)

- The upload is checked: PNG, JPG or WebP (no SVG), at least 192 × 192, at most 40 MP.
  A bad file is refused with a message and nothing is saved.
- Six files are generated into the site's public files,
  `/files/pwa/<portal>/<version>/`:

  | File | Size | Look |
  |---|---|---|
  | icon-192.png, icon-512.png | 192, 512 | logo fills the square; transparent margins if not square |
  | maskable-192.png, maskable-512.png | 192, 512 | logo at 60 % in the centre on white, inside Android's safe zone (never cropped by circle / squircle masks) |
  | apple-touch-icon.png | 180 | like the 512 but on white (iOS turns transparency black) |
  | favicon-32.png | 32 | tab icon |

- `<version>` is derived from the uploaded file's URL, so a new upload gets new URLs: browsers,
  the manifest cache (10 min) and the service worker pick it up. Older sets are deleted.
- Clearing the field deletes the generated files and the built-in icons return.
- If the generated files are missing (e.g. a site restored without its files), the built-in icons
  are served until the settings are saved again.

`icon_dir(portal)` feeds every consumer: the web app manifest, the `<head>` tags of the portal and
its sign-in page (`/student/login`, `/parent`, `/faculty`), the service worker (cache, push
notification icon and badge, offline page).

## Limits

- An app already installed on a phone keeps its old icon until the OS refreshes it: Android
  updates it by itself after a while; iPhone / iPad usually need the app removed and added to the
  Home Screen again.
- Pathways (a separate app) still uses its built-in icons.

## Tests

`bench --site <site> run-tests --module slcm.tests.test_portal_app_icon`: sizes and formats,
manifest / head / service worker use the uploaded set, new upload replaces the old one, clearing,
bad files refused, one icon per portal, fallback when files are missing.

## Deployment

`bench --site <site> migrate` (adds the field to the three Settings DocTypes), `bench restart`.
No `bench build` needed for this feature.
