# Student Portal (Vue + frappe-ui, installable app)

Students see their dashboard, courses, attendance, timetable, exams and grades, pay fees and exam
charges, ask for certificates and transcripts, book venues, apply for placements, manage hostel
requests and raise helpdesk tickets. Since 2026-12-07 the portal is a Vue 3 + frappe-ui app, the same
way as the [Faculty](faculty_portal.md) and [Parent](parent_portal.md) portals. It replaced the
server-rendered Jinja pages (`www/student-portal/*`) with the same URLs and the same rules; bugs found
in the old pages are listed in [student_portal_audit.md](student_portal_audit.md).

## URLs

| URL | Page |
|---|---|
| `/student/login` | Sign-in (the unified login on the **Faculty & Student** tab) inside the installed app; offers **Install Student Portal** |
| `/student` | Front door: signed in → `/student-portal`, else `/student/login` (keeps `redirect-to`) |
| `/student-portal` | Dashboard |
| `/student-portal/announcements` | Announcements |
| `/student-portal/courses`, `/attendance`, `/timetable`, `/enrollment`* | Academics |
| `/student-portal/exam-timetable`, `/exam-schedule`, `/results`, `/grade-appeal`, `/re-exam` | Examinations |
| `/student-portal/fees`, `/fee-certificate`, `/transcript-request`* | Fees |
| `/student-portal/support`, `/hostel`, `/venue-booking`, `/placement`, `/documents`*, `/leave-request`* | Services |
| `/student-portal/profile` | My Profile (account menu) |
| `/student-portal/notifications`, `/notifications/settings` | Notification centre and push settings |
| `/student-portal.webmanifest`, `/student-portal-sw.js` | Installable app manifest and service worker (public) |

\* Not in the menu (as before); opened from links on other pages and notifications.

Signed-out visitors to `/student-portal/...` go to `/student/login?redirect-to=…` **with the query
string** (before, `?payment_ref=` from a payment gateway was lost when the session had ended).
`/student-portal/index` and `/student-portal/helpdesk` still work; an unknown page opens the first page
switched on. Payment gateways keep returning to `/student-portal/fees|re-exam|results|transcript-request`
and `/student-portal/support?new=1` with `?payment_ref=`; the page shows the outcome once and drops the
parameter from the address.

## Who can see what (server-side)

Every Student Portal API starts with `slcm.student_portal.access.require_student(section)`:

1. a signed-in user with the **Student Portal** role from Roles & Permissions > Portals (default
   `slcm_Student`, `Student`); before, only the page URLs checked it;
2. a Student Master linked to the user (`user`, then `email`, then `official_email_id`); all data is the
   student's own, the client never sends a student name;
3. the page is switched on in Student Portal Settings (`section`), so a page hidden from the menu also
   refuses its API;
4. writes are POST only, with no explicit commits.

Accounts without a Student Master see "Not a Student Account" with Sign out. There is no admin preview
(as before).

The existing student endpoints the app reuses now check the same role: `slcm.api.student_payment`
(`_require_student`) and `slcm.api.student_portal` (`_get_student`, which returns nothing without it).
Payment, transcript, certificate and venue writes are POST only. `slcm.api.student_portal.add_guardian`
(old address, kept) runs the portal's validated `add_guardian`.

Writes that the old pages sent to `slcm.www.student-portal.*` (leave request, grade appeal, placement
apply, hostel requests) never worked for students: `slcm.security.api_guard` blocks `slcm.www.*` for
website users. They now live in `slcm/api/student_portal_*.py`. Existing endpoints the old pages used
(`slcm.api.student_payment`, `slcm.api.student_portal`, `slcm.api.transcript_request`,
`slcm.api.fee_certificate`) are reused unchanged; the Parent Portal shares some of them.

## Settings (Student Portal Settings)

| Setting | Effect |
|---|---|
| Portal Title / Subtitle, Navbar Brand Text, Show Logo, Portal Logo, Favicon | Navbar brand (logo falls back to Website Settings > Banner Image); title names the browser tab and the installed app |
| App Icon (installed app) | Icon of the installed app (home screen, Android, iPhone, notifications); six sizes generated on save, built-in icon when blank. See [portal_app_icon.md](portal_app_icon.md) |
| Font Family / Size | Merriweather, Poppins, Roboto (Google Fonts), Inter (bundled), System; size scales the portal (93 / 100 / 107 %) |
| Primary / Secondary Colour, Page / Card Background | Buttons, links, active menu item, highlights; account avatar; backgrounds. Lifted automatically in dark mode |
| Navbar Background / Text, Sidebar Background / Text | As named; an unreadable text colour falls back to a readable one |
| Success / Warning / Danger / Info | Badges, alerts, attendance bands |
| Grading Colours + labels | A grade takes the colour of the band whose label lists it; failing grades the fail colour |
| Attendance Thresholds + labels | Good / Low / Critical bands |
| Sidebar Position / Width, Navbar Height, Corner Style, Layout Density | Layout |
| Show Student ID in Sidebar | The sidebar's profile block |
| Dashboard Features | Announcements ticker, CGPA, today's classes, fee summary, quick actions, course insights, enrolment info |
| **Navigation Menus** (`menu_*`) | Which pages exist. The Jinja portal ignored these (except Placements); the app hides the page **and** its API refuses. Re-Exam follows **Enable Re Exam Menu** |
| Counter payment switches, Improvement exam menu, Show uploaded documents | As on the old pages |
| Important links (Academic Calendar, Student Handbook, Examination Guidelines) | Dashboard links (only real web addresses) |
| Custom CSS | Added after the portal's styles; class hooks `sp-nav`, `sp-sidebar`, `sp-nav-item`, `sp-main`, `sp-card`, `sp-card-header`, `sp-stat-card` |
| Google login, fee reminder e-mails, receipt print formats, login background | Server side only (unchanged) |

The navbar moon button is a per-device dark mode switch (`sp-dark`, the old portal's key); the
collapsed sidebar is remembered per device (`sp-sidebar-mini`).

### Loading states

Every page shows a skeleton shaped like the page while its data loads
(`components/common/PageSkeleton.vue`), so nothing jumps when the content arrives. A page passes its
sections top to bottom as `blocks`, e.g. `['kpi-4', 'tabs', 'list-4', 'calendar']` for Attendance;
block types: `hero` / `hero-lg`, `kpi-N`, `tabs`, `toolbar`, `table-N`, `list-N`, `calendar`, `cards-N`,
`grid2`, `form-N`, `steps-N`. Shells use `.sp-card`, so Corner Style, card colour and dark mode apply.
The page header stays visible above it; screen readers hear "Loading <page>…" (`role="status"`,
`aria-busy`). If the data fails, the page's error card with Retry replaces the skeleton. Helpdesk shows
a ticket-list skeleton until its frame loads; Notifications keeps the shared list skeleton.

### Wording

All text the student sees is in British English (enrolment, programme, colour, centre, cancelled,
-ise endings). Code names, routes (`/enrollment`), DocType and field names (Student Enrollment) and
stored values keep their spelling. Names that come from records are shown as stored: e.g. the
generic Fee Component "Program Fee" (created by `slcm.api.student_payment`) appears on Fees as is.

### Sidebar menu groups

As on the old portal, **Academics**, **Examinations** and **Services** are collapsible menu groups
(Dashboard, Announcements and Fees & Payments stay top-level). Groups come from `config/nav.js`
(a group with a `label` collapses; `icon` is its header icon), filtered by the Navigation Menus
settings; a group with no item switched on is not shown.

- One group open at a time; opening one closes the others.
- The group of the current page opens by itself, on load and when a link elsewhere (dashboard card,
  notification) leads into another group. Closing it keeps a dot and a bold label on its header.
- The open group is remembered per device (`sp-navgroup`); storage errors are ignored.
- Links in a closed group are `inert` (not reachable with Tab or screen readers); headers are
  buttons with `aria-expanded` / `aria-controls`.
- Collapsed to icons (desktop), there are no group headers: every page icon shows, with a divider
  between groups, so no page is out of reach. The icons-only width (68 px) applies from 768 px up only;
  the phone drawer always opens full width with the groups collapsible.

## Pages

Each area has its own spec with the details:

- [Home](student_portal_home.md): Dashboard, Announcements, Timetable, Profile, Documents
- [Academics](student_portal_academics.md): Courses, Attendance, Enrolment, Leave Requests
- [Examinations](student_portal_exams.md): Exam Timetable, Assessment Schedule, Grades, Re-Exam, Grade Appeal
- [Fees](student_portal_fees.md): Fees & Payments, Fee Certificate, Transcript Requests
- [Services](student_portal_services.md): Helpdesk, Hostel, Venue Booking, Placements

Navbar bell: the shared portal bell ([Portal notifications](../notifications/portal_notifications.md)).
**Needs attention** lists live items (upcoming exams, results, attendance shortfall, condonation, leave
and grade appeal updates: `slcm.api.student_portal_app.get_attention`); **Latest** the stored
notifications. Signing out unsubscribes this browser from push.

## Screen sizes and phones

Phones (< 768 px) get a bottom tab bar (Home, Courses, Attendance, Fees, Helpdesk, also in View as
Student; when the Helpdesk menu is off or the helpdesk app is missing the last tab is More → the menu drawer, which the top-bar menu button also opens) and
card layouts instead of wide tables; tablets (768–1023 px) the icon sidebar; from 1024 px the full
sidebar, collapsible to icons. Built to the `mobile-native` rules: no tap flash, no pull-to-refresh over
the app, 16 px inputs on touch screens (no iOS zoom), instant taps (`touch-action: manipulation`), no
long-press text selection on controls, hover effects only for a real pointer (Tailwind
`hoverOnlyWhenSupported`, shared by all frappe-ui apps in slcm), safe-area padding with
`viewport-fit=cover`, `100dvh` app height, the phone drawer's scroll contained, 40 px tap targets for
frappe-ui buttons, inputs, selects and tab buttons on touch screens, and the status bar colour following
the navbar (light and dark). Checked with touch emulation (Pixel 7): no control under 32 px, no input
under 16 px, no sideways scroll.

## Installable app (PWA)

`slcm/portal_pwa/student.py` serves the manifest and the shared portal service worker from the site
root; scope `/student` covers `/student/login` and `/student-portal/...`, start page `/student-portal`.
The worker never caches pages or API data, only build files and icons, and receives push.
`frontend/src/shared/pwa.js` serves all three apps (`configurePWA("parent" | "faculty" | "student")`).

## Code

| Layer | Where |
|---|---|
| Page shell, boot data | `slcm/www/student-portal.html`, `student_portal.py`, `slcm/student_portal/boot.py` |
| Sign-in | `slcm/www/student/login.py` (+ `login.html`), `slcm/www/student/index.py` |
| Access gate | `slcm/student_portal/access.py` |
| API | `slcm/api/student_portal_app.py` (boot, bell) + `student_portal_home.py`, `_academics.py`, `_exams.py`, `_fees.py`, `_services.py` |
| Data builders | `slcm/student_portal/<page>.py` |
| Vue app | `frontend/src/student_portal/` (shared checkout: `composables/useCheckout.js`) |

## Tests

- `bench --site <site> run-tests --module slcm.tests.student_portal.test_shell` (gate, boot, menu
  switches, sign-in redirect) and `…test_home`, `…test_academics`, `…test_exams`, `…test_fees`,
  `…test_services`.
- Browser: `cd slcm/tests/student_portal/ui && STUDENT_PORTAL_SID=<sid> npx playwright test`.
- Dev sessions: `bench --site <site> execute slcm.tests.student_portal.session.make_sid --kwargs "{'user': '<email>'}"`.

## Open decisions

- **Guardians:** a student can still add any e-mail as a parent, which gives that person Parent Portal
  access. Needs a review step or an office-only rule.
- **Hostel:** complaint and hostel-leave endpoints exist (POST, validated) but there is no form, as
  before; Hostel Complaint / Hostel Leave Request are readable by System Manager only.
- **Condonation / FA-MFA:** notifications link to Attendance, which has no form for them (the old page
  had none either).
- Audit items left as business rules: Publish Result Setting `no_publish_unpaid` /
  `no_publish_no_feedback`, the whole-programme scholarship in `_effective_invoice_outstanding` (Parent
  Portal per-invoice pay), Fee Certificate "fully paid" counting only Fee Demands.

## Deployment

`bench --site <site> migrate`, `bench build --app slcm` (the build output is not in git), `bench
restart`, then clear the website cache. Before deploying, check Student Portal Settings > Navigation
Menus: those switches now take effect, so any page an admin unticked in the past will disappear.
Also check **Enable Improvement Exam Menu** and **Enable Counter Payment (Improvement)**: the old portal
ignored them; the app honours them, and a site that stores 0 (the local copy does) switches improvement
exam registration off.
