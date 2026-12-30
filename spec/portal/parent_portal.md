# Parent Portal (Vue + frappe-ui, installable app)

Parents and guardians follow their ward's attendance, grades and fees, and pay fees online.
Since 2026-11-30 the portal is a Vue 3 + frappe-ui app; it replaced the server-rendered Jinja
pages (`www/parent-portal/*.html`) with the same URLs, the same look and every Parent Portal
Settings field working.

## URLs

| URL | What |
|---|---|
| `/parent` | Sign-in page (the unified login on the **Parent & Guardian** tab) and the installed app's start page. Offers **Install Parent Portal** |
| `/parent-portal?ward=<student>` | Dashboard |
| `/parent-portal/attendance` | Attendance: summary, course-wise bars, course table, calendar |
| `/parent-portal/results` | Grades: assessments, trend, course grades, marks |
| `/parent-portal/fees` | Fees & Payments: summary cards, all charges, Pay now / Pay all |
| `/parent-portal.webmanifest`, `/parent-portal-sw.js` | The installable app's manifest and service worker (public) |

Every portal URL carries `?ward=<Student Master>` (as before), so bookmarks, emails, the login
landing page and the payment gateway's return address (`/parent-portal/fees?ward=…`) keep working.
Signed-out visitors to `/parent-portal/...` are sent to `/parent?redirect-to=…`.

## Who can see what (server-side)

Every API method in `slcm/api/parent_portal.py`:

1. requires the **Parent Portal** role set in Roles & Permissions > Portals (default `slcm_parent`;
   `slcm.utils.portal_access.require_portal_access`). Before, this was checked only on page URLs;
2. resolves the ward through `get_parent_context()`: only students whose **Parent Details** list the
   user's email. Another student's id falls back to the parent's first ward. Administrator /
   System Manager without wards get a read-only **preview** (Parent Portal Settings > Preview Portal);
3. refuses a section switched off in **Menu Visibility** (HTTP 403), and the dashboard leaves out
   that section's figures too.

Payments and PDFs use the existing `parent_*` methods in `slcm/api/student_payment.py` and
`slcm/api/student_portal.py`, which run the same parent-of-this-student check. In a preview,
payments and downloads are turned off.

## Settings (Parent Portal Settings) and what they do

| Setting | Effect |
|---|---|
| Portal Title / Subtitle, Navbar Brand Text, Show Logo, Portal Logo | Navbar brand. Logo falls back to Website Settings > Banner Image; title is also the browser tab title |
| Portal Favicon | Browser tab icon |
| App Icon (installed app) | Icon of the installed app (home screen, Android, iPhone, notifications); six sizes generated on save, built-in icon when blank. See [portal_app_icon.md](portal_app_icon.md) |
| Grading labels | A grade takes the colour of the band whose label lists it (e.g. "A+ / A / S"); failing grades (course grading schema) take the fail colour; others the general Grade Color. A legend shows on the Grades page |
| Attendance Thresholds + labels | Good / Low / Critical bands and their names on the Attendance page, dashboard and alerts |
| Dashboard Features | Fee Summary Card, **Attendance Overview Panel** (new card), Latest Result Card |
| Menu Visibility | Hides the section everywhere (menu, phone tabs, dashboard tiles) and refuses its API; with Dashboard off, the first section still on is the home page |
| Custom CSS | Added after the portal's own styles. Hooks: `pp-nav`, `pp-sidebar`, `pp-main`, `pp-card`, `pp-card-header`, `pp-stat-card`, `pp-ward-banner` |
| Enable Google Login / Allowed Domain | Sign-in page (unchanged) |

**Theme = the student portal's.** Colours (primary, secondary, page / card / navbar / sidebar,
status and grade colours), Font Family, Font Size, Sidebar Position / Width, Navbar Height, Corner
Style and Layout Density are read from **Student Portal Settings**
(`get_parent_portal_settings` → `_apply_student_theme`, keys in `THEME_FROM_STUDENT`), and
`parent_portal/utils/theme.js` applies them with the same rules as the student portal's
`theme.js`. Those fields in Parent Portal Settings are no longer used; the form shows a note
linking to Student Portal Settings.

Dark mode: the moon button in the navbar (remembered per device, key `pp-dark`).

## Pages

- **Dashboard**: student banner (+ hostel), status notice, key figures (courses, attendance,
  grades, fees, last gate swipe), attendance overview, fee summary, time table (7 days), entry /
  exit (latest 5 swipes), latest grades. **View all** on the Entry / exit card, or the Entry / exit
  key figure, opens the **Entry / exit history** dialog over the dashboard
  (`components/dashboard/SwipesDialog.vue`): ward name and swipe count in the title, From / To date
  range (Apply / reset), swipes grouped by day under sticky day headings, in aligned columns (Time,
  Gate, Location, Device, Class, Source — a column with no data is left out, and the dialog
  narrows when only a few remain), 50 at a time with **Load more**. Only the list scrolls; on a
  phone each swipe stacks gate and details under the time. Loads when first opened.
- **Entry / exit** page (`/parent-portal/entry-exit`, by address; follows the Dashboard's menu switch): **every**
  RFID swipe of the ward, newest first, 50 at a time with **Load more**, optional From / To date
  range. Each swipe shows time (with seconds), day and date, gate (terminal alias), location,
  device, the class it marked (if any) and the source. API: `get_swipes(ward, start,
  page_length ≤ 100, from_date, to_date)` → `{total, start, has_more, items}`; builder
  `slcm/parent_portal/swipes.py`.
- **Attendance**: below-threshold alert, average / courses / below / eligible tiles, course-wise
  bars, course table (hours attended of hours conducted, e.g. "6 h 30 min of 9 h 50 min", %,
  status label, shortfall, exam eligibility), calendar for **any month** (loaded on demand) with a
  day-details dialog (each session's time in hours and minutes, and the day's total time).
  "Attended" is the summary's counted hours (`attended_classes`) and "of" its conducted hours
  (`total_class_hours`); before, it was shown against the session count (`total_classes`).
- **Grades**: totals, assessment cards (Term %, SGPA and CGPA when the publish setting allows
  SGPA), Term % trend, course grades as cards or a list with search / assessment / status filters,
  marks dialog (components, re-exam, improvement exam, updated final grade, MFA / R / RR / I).
- **Fees & Payments**: academic-year filter, No dues / Pending, **Pay now** (one payable invoice),
  scholarship and overpayment notices, Total levied / Settled / Scholarship / Outstanding (each opens
  its Academic / Non Academic split), **Pay all** (every unpaid Fee Demand, with a payment summary
  first), every charge with Pay (unpaid programme invoices), invoice and receipt PDFs, and its
  payments / refunds / scholarships / credit.

Payments: same flow as before. The server fixes the gateway per charge: a Razorpay order opens the
Razorpay popup; an Easebuzz order redirects to the hosted checkout and comes back to
`/parent-portal/fees?ward=…&payment_ref=…`, where the page reports the outcome
(`slcm.api.easebuzz_payment.get_payment_result`). Charges on different gateways are paid in parts.

## Installable app (PWA)

Same approach as Pathways. `slcm/parent_portal/pwa.py` serves the manifest and the service worker
(the shared portal worker, `slcm/portal_pwa/service-worker.js`, which also receives push) from the site root; **scope `/parent`** covers both `/parent` (sign-in) and `/parent-portal/...`,
so signing in never leaves the app window. The install popup shows on `/parent` and inside the
portal (not in a preview): one-click Install where the browser offers it (Chrome, Edge, Android),
otherwise the steps (iPhone / iPad: Share → Add to Home Screen). "Not now" hides it for the visit;
the account menu's **Install app** brings it back. The worker never caches pages, API calls or
PDFs (no student data on the device); it caches only the hashed build files and icons, and shows
an offline page when there is no connection. App icons: App Icon in Parent Portal Settings, else built-in `slcm/public/pwa/parent/`.

## Notifications

The navbar bell is the shared portal bell ([Portal notifications](../notifications/portal_notifications.md)):
**Needs attention** lists the active ward's courses below the attendance threshold (as the old
attendance-alerts bell did), **Latest** the stored notifications (absence, payments, fee
reminders, RFID alerts, announcements). Notification links carry the ward, so opening one switches
to that student. *Notifications* in the sidebar opens `/parent-portal/notifications`; push settings
are at `/parent-portal/notifications/settings`. Signing out unsubscribes this browser from push.

Note: Google sign-in opens Google's page, which an installed app shows in a browser sheet; it
returns to the app after signing in on Android/desktop Chrome.

## Code

| Layer | Where |
|---|---|
| Page shell, boot data | `slcm/www/parent-portal.html`, `parent_portal.py` |
| API | `slcm/api/parent_portal.py` |
| Data builders | `slcm/parent_portal/` (`dashboard`, `attendance`, `results`, `fees`, `common`) |
| Ward / preview resolution | `slcm/slcm/utils/parent_portal.py` (`get_parent_context(context, ward)`) |
| Vue app | `frontend/src/parent_portal/` |
| Shared install popup | `frontend/src/shared/` (also used by `/parent`) |

## Fixed in this change (from the audit of the old portal)

- A failed Fees page showed "No fee details yet" (the error flag was cleared right after being set);
  the dashboard's fee card could never show its error. Now it says "Unable to load fee information".
- A course left out of SGPA (`consider_for_sgpa = 0`) was reported as counted.
- Grades errors showed "No grades published yet"; now "Unable to load grades".
- The dashboard and the Attendance page counted courses without an attendance percentage differently
  (0 % vs left out); both now leave them out. The navbar alerts show on every page.
- The per-course attendance table (eligibility, shortfall) was computed but never shown.
- The calendar held only three months; now any month loads on demand.
- Results' attendance fallback used fixed 75 / 60 % instead of the settings' thresholds.
- With several unpaid invoices there was no way to pay them ("View invoices to pay" pointed at a
  removed tab); each unpaid invoice now has its own Pay button.
- Settings that did nothing: grade colours and labels, attendance labels, Attendance Overview Panel,
  Navbar Text colour, Font Size / Layout Density (mostly), menu visibility on the server.
- Dark mode replaced the admin's colours with a fixed palette; it now lifts the admin's colours.
- The guest redirect for `/parent-portal` also caught `/parent-portal.webmanifest` /
  `-sw.js`; it now matches the portal path exactly.
- One query per course / class / improvement setting / marker replaced by batched queries.
- The settings DocType's defaults now match the values the portal uses.

## Tests

- `bench --site <site> run-tests --module slcm.tests.test_parent_portal`: access rules (own wards
  only, non-parent, portal role, switched-off section), month validation, guest redirect and public
  PWA files, and regression tests for the fixes above (incl. full swipe history, theme from Student
  Portal Settings, attended hours of conducted hours).
- `slcm/tests/parent_portal/ui/parent_portal.spec.js` (Playwright): sign-in page and PWA, every page
  without errors, phone width without sideways scrolling, ward safety, dark mode, alerts, Grades and
  Attendance screens (hours in minutes), Entry / exit dialog (View all and the key figure open it,
  Load more, date range, Escape closes, fits a 360 px phone), dashboard alignment (tile rows and
  paired cards share heights). See the file header for how to run it.

## Deployment

`bench --site <site> migrate` (Parent Portal Settings labels / defaults), `bench build --app slcm`
(the build output is not in git), `bench restart`, then clear the website cache.
