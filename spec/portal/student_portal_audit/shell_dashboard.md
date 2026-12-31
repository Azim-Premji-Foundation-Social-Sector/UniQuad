# Student Portal: shell, Dashboard, Announcements, Notifications, Profile, Helpdesk (audit before the Vue rebuild, 2026-12-07)

Read-only audit of the server-rendered Student Portal (`slcm/www/student-portal/*`) for the parts the
Vue + frappe-ui rebuild needs first: the **shell** (layout, navbar, sidebar, theme, dark mode, ticker,
bell, shared JS), **Dashboard** (`index` + `_calendar`), **Announcements**, **Notifications**,
**Profile**, **Helpdesk** (`support`), **Student Portal Settings**, how the signed-in user is resolved
to a **Student Master**, the portal access checks, routes and the API guard.
Target architecture is the Faculty/Parent portals (`slcm/faculty_portal/`, `slcm/api/faculty_portal.py`,
`frontend/src/faculty_portal`, `spec/portal/faculty_portal.md`).

Severity: **S** serious (security, data loss, wrong data) · **M** medium · **m** minor.
"Fixed by the rebuild" = the Vue version does not have the problem without a separate decision.
Nothing was run; all findings are from reading the code (file:line as of today).

---

## 0. Files in scope

| File | Lines | Role |
|---|---|---|
| `slcm/www/student-portal/_base.html` | 1369 | The shell every page extends: `<head>`, theme CSS vars, dark mode, navbar, bell panel, ticker, sidebar, logout modal, shared JS (`spCall`, notifications, PWA, gateway return). |
| `slcm/www/student-portal/student_portal_base.html` + `.py` | 867 + 8 | **Dead.** Old Tailwind-CDN shell. Not extended by any page; its route `/student-portal/student_portal_base` only redirects to `/student-portal`. |
| `slcm/www/student-portal/__init__.py` | 0 | empty |
| `index.html` / `index.py` | 900 / 441 | Dashboard |
| `_calendar.html` | 515 | "My Calendar" partial (Dashboard; also included by `timetable.html` with `cal_*` options) |
| `announcements.html` / `.py` | 453 / 193 | Announcements |
| `notifications.html` / `.py` | 301 / 120 | Notifications (+ embedded Vue push settings `frontend/src/student_notifications`) |
| `profile.html` / `.py` | 1187 / 247 | My Profile (+ add guardian, one-time bank details, passbook upload) |
| `support.html` / `.py` | 251 / 70 | Helpdesk (iframe of the Helpdesk app `/helpdesk/my-tickets`) |
| `slcm/api/student_portal.py` | 2744 | APIs the pages call (`get_portal_notifications`, `get_student_calendar`, `add_guardian`, `submit_bank_details`, `upload_bank_passbook`, plus many out of scope) |
| `slcm/api/portal_notifications.py` | – | Stored notifications (Notification Log), read state, push (shared by 3 portals) |
| `slcm/portal_pwa/student.py` | – | `/student-portal.webmanifest`, `/student-portal-sw.js` (page_renderer) |
| `slcm/slcm/doctype/student_portal_settings/*` | json 1041, py 328, js 832 | Settings single + `get_student_portal_settings()` (Jinja global) |
| `slcm/utils/portal_access.py`, `slcm/utils/auth_routing.py`, `slcm/security/api_guard.py`, `slcm/security/student_scope.py`, `slcm/hooks.py` | – | Access and routing |

---

## 1. How a request reaches a page

**Routes** (`slcm/hooks.py:936-943`): explicit `website_route_rules` for `/student-portal` → `student-portal/index`
and `/courses`, `/attendance`, `/fees`, `/profile`, `/support`, `/results`, `/venue-booking`. Every other page
(`/announcements`, `/notifications`, `/timetable`, `/exam-timetable`, `/exam-schedule`, `/re-exam`, `/hostel`,
`/fee-certificate`, plus menu-hidden `/enrollment`, `/documents`, `/leave-request`, `/transcript-request`,
`/grade-appeal`, `/placement`) is served by Frappe's folder routing of `www/student-portal/<name>.html`.
`role_home_page` sends `slcm_Student` to `/student-portal` (`hooks.py:909-913`). For the rebuild: replace the 8 rules
with one `{"from_route": "/student-portal/<path:app_path>", "to_route": "student-portal"}` like Parent/Faculty
(`hooks.py:945,953`) and delete the folder pages.

**`before_request` order** (`hooks.py:699-709`):
1. `slcm.utils.domain_routing.redirect_domain_home`
2. `slcm.security.api_guard.guard` — for **Website Users** only: blocks methods under `STAFF_PREFIXES`
   (incl. `slcm.www.` and `slcm.slcm.api.`) unless allow-listed, and MCP; applicant-only accounts lose generic
   write APIs. Students are not applicant-only, so `/api/resource` + `frappe.client.*` writes stay open to
   them, governed by DocPerm + `student_scope` hooks. `slcm.api.student_portal.*` is **not** a staff prefix →
   reachable by any signed-in user.
3. `slcm.slcm.utils.exam_plan_access.gate`
4. `slcm.utils.auth_routing.intercept_login` (`auth_routing.py:106-108`) — a **Guest** on `/student-portal` or
   `/student-portal/...` is 302'd to `/login?tab=faculty-student&redirect-to=<path>` (query string dropped).
   `/student-portal.webmanifest` and `/student-portal-sw.js` stay public.
5. `slcm.utils.portal_access.guard` (`portal_access.py:66-80`) — signed-in non-Administrator on a
   `/student-portal[/...]` **page URL** must hold one of the Student Portal roles (default
   `["slcm_Student", "Student"]`, configurable in Roles & Permissions > Portals, stored as global
   `uniquad_portal_roles`). Otherwise `PermissionError`. **APIs are not covered** (see S2).

**Logout**: `on_logout` → `auth_routing.handle_logout` sets cookie `logged_out_from=student` from the Referer, so
`/login` opens on the Faculty & Student tab.

---

## 2. Resolving the signed-in user to a Student Master

There is **no single helper**. The same 3-step lookup is copy-pasted ~25 times:

```python
name = frappe.db.get_value("Student Master", {"user": user}, "name")
or  frappe.db.get_value("Student Master", {"email": user}, "name")
or  frappe.db.get_value("Student Master", {"official_email_id": user}, "name")
```

| Helper | Where | Notes |
|---|---|---|
| `_get_student()` | `slcm/api/student_portal.py:11-19` | **The API-side resolver** used by every endpoint in scope (bell, calendar, guardian, bank). |
| `_get_student_name()` | `www/student-portal/index.py:337-350` | Same order, **plus writes `Student Master.user`** when empty (`frappe.db.set_value`, on a GET page → rolled back by `frappe.app.sync_database`, so it never persists). |
| `_get_student_name()` | `announcements.py:162`, `profile.py:196`, `support.py:38` (+ 18 other pages) | Same lookup, no write. |
| `get_student_name()` | `slcm/api/fee_certificate.py:122-128` | Used by `notifications.py:4,28`. |
| `own_students(user)` | `slcm/security/student_scope.py:37-50` | **Permission side** (`has_permission` / `permission_query_conditions` for 15 DocTypes). `WHERE user = u OR email = u OR official_email_id = u` → returns **all** matches, cached per request. |
| `get_student_for(user)` | `slcm/utils/login_page.py:172-175` | Google sign-in linking: **`official_email_id` first**, then `user`; then `enforce_google_login` writes `Student Master.user` (`login_page.py:455-458`). |
| `_get_student_for_user`, `_get_student_for_session_user` | `venue_booking.py:708`, `google_calendar_sync.py:132` | more copies |

None of `user`, `email`, `official_email_id` is unique on Student Master (`student_master.json`). See M13.
**Rebuild:** one `slcm/student_portal/access.py::require_student(write=False)` mirroring
`slcm/faculty_portal/access.py:23-37` (Guest → AuthenticationError, `require_portal_access("student")`, resolve by
`user` first, refuse ambiguity, admin preview read-only), and make `student_scope.own_students` use the same rule.

**Role checks in the pages** are hardcoded, not `has_portal_access`:
- `index.py:43-50` — `slcm_student`/`student` (lower-cased) in roles, else `not_a_student`.
- `_base.html:526-536` — two `Has Role` queries + one Student Master query **in the template**, shows the
  "Not a Student Account" screen when neither a student role nor a `Student Master.user` link exists.

---

## 3. The shell (`_base.html`)

### 3.1 Features (parity list)

**Head**
- `<title>{block title} — SLCM</title>`; Google Fonts (Merriweather/Inter/Poppins, or Roboto via
  `font_google_url`), Material Symbols Outlined, `/assets/slcm/css/student_portal.css` (9 331 lines).
- `<style id="sp-custom-vars">`: CSS variables from settings (§6): `--sp-primary(-dark/-light/-mid)`,
  `--sp-secondary`, `--sp-bg`, `--sp-card(-bg)`, `--sp-nav-bg/-text`, `--sp-sidebar-bg/-text`,
  `--sp-success/warning/danger/info`, `--sp-font-family`, `--sp-font-size` (unused by CSS),
  `--sp-corner-radius` (unused by CSS), `--sp-nav-h`, `--sp-sidebar-w`, fixed text/border tokens,
  `--sp-grade-*`, `--sp-att-*` (from non-existent fields, always defaults).
- ~400 lines of inline "Parent Portal look" CSS, then **admin `custom_css` injected raw** (`_base.html:335-337`),
  then more overrides (incl. a typo rule `.sp-nav-item-m { isplay: flex }`, `_base.html:360-361`).
- Dark-mode palette on `body.sp-dark` (`_base.html:404-495`): navy surfaces, lifted rose `#d64a66` accent,
  attribute-selector overrides for inline `#920c24`/`#fff` styles, form controls.
- PWA: `<link rel="manifest" href="/student-portal.webmanifest">`, `theme-color` = primary colour,
  apple-mobile-web-app meta, apple-touch-icon `/assets/slcm/pwa/student/apple-touch-icon.png`.

**Body states** (`_base.html:526-563`)
- Guest → JS redirect to `/login?redirect-to=/student-portal` (in practice `intercept_login` already redirected).
- `not_a_student` (Dashboard only) **or** no student role and no `Student Master.user` link → full-screen card
  "Not a Student Account" + "Sign Out & Login Again" (POST `/api/method/logout`, then `/login`).
- Otherwise the portal.

**Top navbar** (`_base.html:567-631`)
- Hamburger (mobile) toggles sidebar + overlay.
- Brand link to `/student-portal`: logo box if `show_logo` (image = `portal_logo` → Website Settings
  `banner_image` → text "SP"), name = `nav_brand_text` → `portal_title` → "Student Portal",
  subline = `portal_subtitle` → "Student Portal" (hidden < 480 px).
- Dark-mode toggle (icon `dark_mode`/`light_mode`), persisted in `localStorage['sp-dark']`, applied before first
  paint by an inline script.
- Notification bell with badge (count, "99+", `urgent` class when an unread Urgent item exists).
- Avatar (photo or user-icon SVG; a broken photo URL is swapped to the SVG by a capture-phase `error` listener,
  `window.SP_PHOTO`) → dropdown: "Name (Student ID)", login email, My Profile, Helpdesk, Sign Out.

**Announcement ticker** (`_base.html:635-646`, filled at `1261-1284`) — only when `show_announcements_ticker`.
"Notices" label + `<marquee>` of items whose `type == 'announcement'` from the bell feed (⚠ Urgent / ● Important /
◆ Normal, coloured classes), each click → `/student-portal/announcements`; "View All ›". Bar stays hidden when empty.

**Notification panel** (`_base.html:649-665`, rendered at `1202-1258`) — header with "N unread", list of up to 20
items (icon tinted by priority / check_circle / cancel; category; title; subtitle; unread dot), each a link that
marks the item read in localStorage and closes the panel; footer "View All Notifications ›" → `/notifications`.
Loading state "Loading…", empty state "No new notifications". Fetch starts 600 ms after DOM ready.

**Sidebar** (`_base.html:674-863`) — hardcoded, settings menus ignored (M17):
- Section "Menu": Dashboard, Announcements (top-level links);
  group **Academics** → Courses, Attendance, Timetable (Enrollment commented out);
  group **Assessments** → Exam Timetable, Assessment Schedule, Re-Exam Application, Grades (Grade Appeal commented);
  **Fees & Payments** (top-level); group **Helpdesk / Services** → Helpdesk, Fee Certificate, Hostel Management,
  Venue Booking (Documents, Leave Requests, Transcript Requests commented out).
  An HTML-commented "Campus & Support" group (Notifications, Announcements, Helpdesk, My Profile, Placements if
  `menu_placement`) still renders inside `<!-- -->`.
- Active item from `context.active_page`. Accordion groups: one open at a time, open state in
  `localStorage['sp-navgroup-<id>']`, a group with the active child is forced open.
- Divider + collapse button → icon-only "mini" sidebar (`localStorage['sp-sidebar-mini']`), with fixed-position
  hover tooltips from `data-label`; every item also gets a native `title`.
- Commented-out student card (photo, name, ID if `show_student_id_sidebar`) and Sign Out item.
- Mobile (≤768 px): off-canvas 270 px with overlay. Desktop: only `.sp-main` scrolls (`overflow:hidden` on body).

**Logout modal** (`_base.html:868-889`) — "Are you sure…?" Cancel / Sign Out (spinner, POST `/api/method/logout`
with CSRF, then `/login?redirect-to=<current path>`); click outside closes.

**Shared JS** (`_base.html:890-1365`)
- `window._sp_csrf` = session CSRF token.
- `window.spPortalNotify(method, params)` → POST `slcm.api.portal_notifications.<method>` with `portal=student`.
- `?n=<Notification Log>` on any page → `mark_read` + strip `n` from the URL (`_base.html:906-916`).
- Service worker `/student-portal-sw.js`, scope `/student`; SW `message {type:'slcm-navigate', url}` navigates
  if the URL starts with `/student-portal`.
- `window.spNotifRead` — per-user, per-browser read set for live (non-stored) items:
  `localStorage['sp-notif-read:<user>']`, max 300 ids.
- `window.spRefreshNotifBadge()` re-renders the bell from the last data (used by Notifications page).
- `spToggleSidebar/spCloseSidebar/spToggleMini/spToggleNavGroup/spToggleDropdown/spToggleNotifPanel`,
  outside-click closes dropdown/panel; `spToggleSection`/`spInitSections` (dead, no matching markup).
- `spCall(method, args, ok, err)` — `frappe.call` branch (never taken: no frappe.js on these pages) else
  form-encoded POST with CSRF; parses `_server_messages` for the error text; `alert()` if no handler.
- `/assets/slcm/js/portal_payment_gateway.js?v=4` + `SlcmGateway.handleReturn()` on every page: if
  `?payment_ref=` is present, strips it and polls `slcm.api.easebuzz_payment.get_payment_result`
  (`easebuzz_payment.py:244-249`, payer or System Manager only) and shows the outcome.

### 3.2 Data the shell needs from every page's context
`is_guest`, `not_a_student` (Dashboard only), `active_page`, `student_name`, `student_id`, `student_photo`
(+ `student_initial`, `programme_name`, `department`, `batch_year` set but unused by `_base.html`).
Each page builds these itself with its own `_set_student_nav()` / `_set_nav_defaults()` copy
(defaults: User `full_name` / email prefix, `user_image`).
`sp_settings` comes from the Jinja global `get_student_portal_settings()` (`_base.html:4`) and also from
`update_website_context` (`slcm/admission/utils/portal.py:800-806`) — computed twice per page, and on every
website page of the site.

### 3.3 Endpoints the shell calls

| Call | Backend | HTTP | Checks |
|---|---|---|---|
| Bell + ticker: `slcm.api.student_portal.get_portal_notifications` (`_base.html:1166-1194`, POST fetch) | `api/student_portal.py:1176-1532` | any (no `methods=`) | Guest → empty; `_get_student()` → empty if none. **No portal-role check.** Read-only, all queries `ignore_permissions` but filtered by the resolved student. |
| `slcm.api.portal_notifications.mark_read` (`?n=` handling) | `portal_notifications.py:195-198` | POST | `_portal()` → Guest refused, `require_portal_access("student")`; only own `Notification Log` rows (`_own_logs`). |
| `/api/method/logout` | Frappe | POST | – |
| `slcm.api.easebuzz_payment.get_payment_result` (only with `?payment_ref=`) | `easebuzz_payment.py:244` | any | intent's user == session user or System Manager |
| `/student-portal-sw.js`, `/student-portal.webmanifest` | `slcm/portal_pwa/student.py` (page_renderer) | GET, public | manifest name/colour from settings `portal_title` / `primary_color` |

### 3.4 Bell feed shape (`get_portal_notifications`) — what the rebuild must reproduce
Returns `{notifications: [...first 20], count: <all>, urgent_count}`. Item:
`{id, date (YYYY-MM-DD), type, category, priority, title, subtitle, icon, link, sort_key}`
(+ `log`, `read`, `lucide`, `document_type`, `document_name` for stored ones). Sources, in order:
1. **Student Announcement** active, `publish_date <= today`, not expired, 30 rows, audience filter
   (All / Specific Programme(s) vs `programme_of_study` / Specific Batch Year(s) vs `batch` or `academic_year` /
   Specific Student(s)) → link `/student-portal/announcements`.
2. **Exam Course Schedule** rows (`exam_date >= today`) of published Exam Plans for any course in the student's
   Attendance Summaries (5, one per course) → `/exam-timetable`.
3. **Student Result Publish** `is_published=1` (3) "Results Published: <exam_name>", GPA → `/results`.
4. **FA MFA Application** Approved/Rejected (5) → `/attendance`.
5. **Student Attendance Condonation** final Approved/Rejected (5) → `/attendance`.
6. **Student Leave Applications** Approved/Rejected (5) → `/leave-request` (page hidden from menu).
6b. **Grade Appeal** Under Review/Resolved/Rejected in last 30 days (5) → `/grade-appeal` (hidden from menu).
7. **Office Hours Session** scheduled, upcoming, in the student's classes (3) → `/attendance`.
Then `_with_stored_notifications` (`student_portal.py:1160-1173`): unread stored `Notification Log`
(`portal_notifications.student_feed_items`, 20, `slcm_portal='Student'`, not dismissed, link via `safe_link` + `?n=`)
first, then live items minus announcements that have a stored log, then read stored ones.

---

## 4. Pages

### 4.1 Dashboard — `/student-portal` (`index.py`, `index.html`, `_calendar.html`)

**Features (what renders today)**
1. **No-student state** (`no_student`): "No Student Record Found" + "Contact Support" → `/student-portal/support`.
2. **Hero card**: avatar (photo or icon), full name, status pill (`student_status`: Active = success tone,
   Graduated/Alumni = muted, else warning), meta line `programme | current_term | Batch <batch>`, facts
   "Student ID" (`registration_id` → name) and "Academic Year" (`Student Master.academic_year`).
3. **KPI tiles** (links): "Current Courses" = `course_count` → `/courses`; "Fee Outstanding" = ₹`total_outstanding`
   (0 when no dues, smaller font ≥ ₹1 lakh) → `/fees`. A "Payment due / All fees cleared" foot is commented out.
4. **Quick Actions** (if `show_quick_actions`): Attendance, Grades (`/results`), Course Materials (`/courses`),
   Fees & Payments.
5. **My Calendar** (`_calendar.html`): Day / Week / Month views (Day default; view + layers remembered in
   `localStorage['spd-cal-prefs-fill']`), Prev / Next / Today, label; layer toggles **Class Sessions**,
   **University Events**, **Office Hours**; month cells (3 chips + "+N more", holiday tint, today), time grid
   with overlap columns, all-day row, now-line, auto-scroll to the first item (≤ 8 AM); clicking a month cell or
   week column header opens that Day; in Day view a click shows the tooltip; hover tooltip (title, layer/subtitle,
   date, time or "All day", venue, faculty, description ≤300 chars); errors "Could not load calendar data" /
   "Some calendar data could not be loaded". Loaded days are cached client-side.
6. **Important Links**: Academic Calendar, Student Handbook, Assessment Guidelines (settings Attach fields,
   `#` when unset, open in new tab).

**Data (`index.py:31-334`)**
- Student Master (`get_doc`), `_get_active_enrollment` (latest Enrolled, else latest any; + Academic Log
  `academic_year`, `year_no` via `get_current_log`).
- `course_count`: `Student Enrollment Course` rows of that enrollment for the log's academic year (no status/term
  filter), fallback = Attendance Summaries (≤50).
- `total_outstanding`: runs the **whole Fees page `get_context`** (`_fees_page_outstanding`, `index.py:12-28`)
  and takes `charge_cards[0].outstanding`; fallback = sum of `Fee Invoice.outstanding_amount` (20 latest).
- `current_term` = `Student Master.current_term` → site `get_current_term()`; `academic_year`, `student_status`.
- `important_links` from Student Portal Settings.
- `calendar_today` = server today.
- **Computed but never rendered** (dead): `attendance_summaries`, `avg_attendance`, `courses_eligible`,
  `fee_invoices`, `outstanding_count`, `has_dues` (used), `cgpa`, `courses_display`, `todays_classes`,
  `week_classes`, `upcoming_sessions`, `registration_status`, `current_year`, `year_of_study`, `is_hosteller`,
  `enrollment` — incl. one `Classes` lookup per attendance summary (≤50) and per course (≤6).

**Endpoint** — `GET /api/method/slcm.api.student_portal.get_student_calendar?start=&end=[&class_name=]`
(`_calendar.html:283-285`) → `api/student_portal.py:2704-2744`, any method; Guest → PermissionError; no student →
DoesNotExistError; **no portal-role check**; range capped at `_CAL_MAX_DAYS = 100` (`faculty_portal.py:1021`).
Layers: `_student_calendar_timetable` (`:2589-2657`: Time Table rows of `_student_class_names` + OH rows of the
student's "Office Hours" Student Groups, older OH occurrences resolved through `parent_schedule`), institutional
calendar `_cal_institutional` (`faculty_portal.py:1140`) and `_student_calendar_events` (`:2660-2701`: Public
Events + Events listing one of the student's emails, repeats expanded, Time-Table-synced copies skipped).
Item: `{id, layer, title, start_date, end_date, start_time, end_time, all_day, subtitle, venue, faculty,
class_name, description, is_holiday}`; response `{start, end, today, items, errors}`.
`_student_class_names` (`:2561-2586`) = Classes where an Enrolled `Class Enrolled Student` row points to one of
the student's enrollments ∪ `Student Enrollment Course.class_name` (all years) ∪ Attendance Summary class names.

**Settings used**: `show_quick_actions`, `academic_calendar`, `student_handbook`, `examination_guidelines`
(+ shell). `show_cgpa`, `show_today_classes`, `show_fee_summary`, `show_course_insights`, `show_enrollment_info`
have no panel any more.

### 4.2 Announcements — `/student-portal/announcements`

**Features**
- No-student warning; page header; generic error banner when `portal_error`.
- **Active list** (not expired): sorted Urgent → Important → Normal, newest first. Toolbar: search box
  (title + plain text), category chips "All" + each `announcement_type` (only when >1 category), "N / M shown".
- Card: type icon (Academic/school, Administrative, Hostel, Placement, General), title, "New" tag (≤3 days),
  Urgent/Important tag, type tag; 240-char plain-text preview with **Read more / Show less** toggling the full
  HTML; footer: publish date + "Today / Yesterday / N days ago", expiry ("Expires today/tomorrow/in N days",
  "Until <date>", red when ≤2 days), audience ("For you" for Specific Student(s), else the audience name).
- No-match state with "Reset filters"; empty state "You're all caught up".
- **Past announcements**: expired within 180 days, max 100, grouped by expiry month, `<details>` rows (icon,
  title, priority tag, "publish – expiry" dates, full content), paged 5 at a time ("Show N more" / "Show less"),
  own search when paged.

**Data (`announcements.py:19-125`)** — two queries on `Student Announcement` (`is_active=1`,
`publish_date <= today`): active (≤200, expiry unset or ≥ today) and past (≤400, expired within 180 days), fields
`name, title, content, announcement_type, priority, publish_date, expiry_date, target_audience`; audience filter
`_is_for_student` (one child-table query per targeted row). Counters `total_count`, `urgent_count`,
`important_count`, `expiring_count` are computed but not rendered. No JS endpoints (all client-side filtering).
Visiting the page does **not** mark the matching stored announcement notifications read.

**Settings used**: none (shell only).

### 4.3 Notifications — `/student-portal/notifications`

**Features**
- No-student warning; header "Notifications" / subtitle.
- **Push settings** (when the Vite entry is built): `<div id="sp-push-settings" data-user>` mounts
  `frontend/src/student_notifications/main.js` → shared `PushSettings.vue` (`portal: "student"`), dark mode synced
  from `body.sp-dark`. Assets via `slcm.utils.vite_assets.get_entry_assets("src/student_notifications/main.js")`.
- Toolbar: "N unread of M" / "All M read", search, **Mark all as read**.
- Tabs: All (count), Unread (count), one per category (count).
- Feed grouped **Upcoming / Today / This week / Earlier**, each row: icon (red when Urgent), category, "Urgent"
  flag, title, subtitle (date part removed), relative "when" (Tomorrow / In N days / Today / Yesterday / N days ago
  / date), chevron; unread styling; click marks read (localStorage) and navigates.
- No-match state ("You're all caught up" on Unread tab).

**Data** — `notifications.py:11-56` calls `get_portal_notifications()` server-side (same 20 items as the bell),
groups with `_group_by_date`. **Endpoints**: `slcm.api.portal_notifications.mark_all_read`
(`portal_notifications.py:201-204`, POST, portal-role checked, own logs) on "Mark all as read" (also adds every id
to localStorage); push component calls `get_push_config` (GET, `:228`), `register_subscription` (POST, `:275`),
`unregister_subscription` (POST, `:356`), `get_devices` (GET, `:366`), `send_test` (POST, `:379`) — all via
`_portal()` (Guest refused + `require_portal_access`), device ops scoped to the user.

**Settings used**: none.

### 4.4 Profile — `/student-portal/profile`

**Features**
- No-student / load-error banners (generic text).
- **Hero**: photo (or icon), Student Name, Student ID, tags "Programme: …" and status (maroon when Active).
- **Personal Information**: Full Name, Date of Birth (`dd MMMM yyyy`), Gender, Nationality, Category / Quota.
- **Contact Information**: Login Email (session user), Official Email, Personal Email, Phone, Present Address,
  Permanent Address (only if different).
- **Academic Information**: Student ID, Programme, Department (defaults to "AAD"), Batch ("N/A"), Current Term,
  Academic Year, Admission Type.
- **Bank Details**: locked note "Submitted on …" or "mandatory, only once" note; Savings account (masked
  `•••• 1234`, holder, bank, branch, IFSC masked `••••1234`, Passbook: "View passbook" link / "Upload passbook"
  after submission when missing / "—"); Education Loan (Availed?, Scheme, Other scheme, loan account masked,
  holder, bank, branch, IFSC masked, loan passbook). Button **Add/Update Bank Details** (only before submission)
  → modal with all fields (client checks: required, IFSC `^[A-Z0-9]{11}$`, passbook PDF/JPG/PNG ≤5 MB, loan
  fields only when "Yes", "Others" scheme text) → **confirm modal** ("Go Back" / "Yes, Save") → private uploads →
  submit → reload. Unmasked values pre-fill the form (`bank_prefill`, only while editable).
- **Parent / Guardian** list (initial, name, relation chip, phone, email, occupation) + **"+ Add Guardian"** modal
  (First Name*, Last Name, Relation* free text, Phone, Email, Occupation) → reload.
- **Hostel** card: always "Resident · Hostel accommodation allotted" (M11), Hostel Name, Room Number, Mess Type.
- **Prior Qualifications** (UG Degree Detail: degree, college, year, CGPA/percentage).
- **Quick Actions**: Fees & Payments, Hostel Details, Raise a Ticket (`/student-portal/helpdesk` — 404),
  View Timetable.

**Data (`profile.py:17-193`)** — Student Master (`get_doc`) fields listed in `context.profile`
(`profile.py:58-118`), latest Enrolled enrollment + Academic Log `year_no`, `get_student_programme`,
`Student Parent` rows, `UG Degree Detail` rows; **computed, not rendered**: `id_card` (ID Card Generation query),
`can_download_application`, `can_download_registration`, `current_cgpa`, `academic_status`, `specialisation`,
`programme_system`, `hostel_bed`, `marital_status`, `city/pincode/country`, `application_number`.

**Endpoints**

| Action | Method | Backend | HTTP | Checks |
|---|---|---|---|---|
| Add Guardian | `slcm.api.student_portal.add_guardian` (`profile.html:1009`) | `api/student_portal.py:2404-2421` | any | `_get_student()` only; appends `Student Parent`; `student.save()` with `ignore_permissions` (full Student Master save → all its hooks). No validation of any field. See **S1**. |
| Upload passbook file | `/api/method/upload_file` (`profile.html:1122`) | Frappe | POST | `is_private=1`, owner = user |
| Submit bank details | `slcm.api.student_portal.submit_bank_details` (`profile.html:1168`) | `:2433-2499` | POST | `_get_student()`; refuses when `bank_details_submitted`; whitelisted value sets for loan/scheme; required fields; `validate_bank_details`; `_claim_passbook_file` (own private file, not attached elsewhere, extension) ; `frappe.db.set_value` + comment. No portal-role check. |
| Upload a missing passbook later | `slcm.api.student_portal.upload_bank_passbook` (`profile.html:1142`) | `:2528-2552` | POST | `_get_student()`; kind ∈ savings/loan; loan only if availed; refuses replacing; `_claim_passbook_file`. |

**Settings used**: none.

### 4.5 Helpdesk — `/student-portal/support`

**Features** — header "Helpdesk"; loading spinner; full-height **iframe** of the Helpdesk app:
`/helpdesk/my-tickets` (list), `?ticket=<id>` → `/helpdesk/my-tickets/<id>`, `?new=1[&payment_ref=]` →
`/helpdesk/my-tickets/new` (return from an Easebuzz transcript checkout). The parent page mirrors the iframe route
into its own query string every 500 ms so refresh restores it. Injected CSS into the iframe: hides the Helpdesk
sidebar and the "Student ID"/"Year" quick filters, forces Merriweather and portal sizes, maroon "Pay" button,
navy dark-mode token overrides; dark mode synced by setting `data-theme` on the iframe `<html>` (never writes the
Helpdesk's localStorage). Iframe resized to the viewport.

**Data** — only nav fields (`support.py`). Helpdesk ticket creation is prefilled server-side by
`slcm.api.helpdesk_assignment.prefill_student_context_before_insert` (`hooks.py:594`). No SLCM endpoints;
`create_support_ticket` / `get_my_support_tickets` in `api/student_portal.py` are unused (see Dead code).
**Settings used**: none. The no-student state is not handled (the iframe loads anyway).

---

## 5. Endpoint summary (in scope)

| Endpoint | File:line | HTTP | Own-record check | Portal role | Notes |
|---|---|---|---|---|---|
| `slcm.api.student_portal.get_portal_notifications` | `api/student_portal.py:1176` | any | yes (`_get_student`) | **no** | ~50 queries; read-only |
| `slcm.api.student_portal.get_student_calendar` | `:2704` | any | yes | **no** | `class_name` only narrows own items |
| `slcm.api.student_portal.add_guardian` | `:2404` | **any** | own record | **no** | S1 |
| `slcm.api.student_portal.submit_bank_details` | `:2433` | POST | yes | **no** | one-time lock |
| `slcm.api.student_portal.upload_bank_passbook` | `:2528` | POST | yes | **no** | |
| `slcm.api.portal_notifications.mark_read / mark_all_read` | `api/portal_notifications.py:195,201` | POST | own logs | yes | |
| `slcm.api.portal_notifications.get_push_config / register_subscription / unregister_subscription / get_devices / send_test` | `:228-381` | GET/POST | own | yes | via `PushSettings.vue` |
| `slcm.api.easebuzz_payment.get_payment_result` | `api/easebuzz_payment.py:244` | any | payer / SM | no | only with `?payment_ref=` |
| `slcm.api.student_portal.create_support_ticket` | `:226` | **any** | – | no | **unused**, explicit `frappe.db.commit()` |
| `slcm.api.student_portal.get_my_support_tickets` | `:318` | any | yes | no | **unused** |
| `slcm.www.student-portal.profile.add_guardian` | `www/student-portal/profile.py:229` | any | own | no | **unused** duplicate; blocked for Website Users by `api_guard` (`slcm.www.` prefix) |

---

## 6. Student Portal Settings — every field and where it is used

Single DocType, read/write System Manager + Administrator only. `get_student_portal_settings()`
(`student_portal_settings.py:226-328`) returns every field with `_DEFAULTS` applied (check fields: default unless a
`tabSingles` row exists), replaces invalid hex colours with defaults, maps legacy `sidebar_theme` onto
navbar/sidebar backgrounds, and derives `primary_dark/light/mid`, `*_bg`, `grade_*_bg`, `nav_text_rgba_80`,
`font_family_css`, `font_google_url`, `nav_height_css`, float thresholds and `body_classes`
(`sp-font-sm/lg`, `sp-compact`, `sp-corners-sharp/pill`, `sp-sidebar-narrow/wide`, `sp-right-sidebar`,
`sp-nav-compact/tall`). Exposed as a Jinja global (`hooks.py:130`) and as `sp_settings` on every website page
(`admission/utils/portal.py:806`). The form JS adds "Preview Portal", "Reset to Defaults", "Send Fee Reminders"
(calls `slcm.slcm.page.fee_reminder_tool.fee_reminder_tool.*`), colour/layout previews and select-all syncing.

Legend: **Shell** = `_base.html`; **Login** = unified `/login` (`slcm/utils/login_page.py:247-259`);
**unused** = read nowhere.

| Field | Type | Used where |
|---|---|---|
| `portal_title` | Data | Shell brand name fallback; Login brand title; PWA manifest name (`portal_pwa/student.py:30`); old `www/student/login.py` |
| `portal_subtitle` | Data | Shell brand subline; Login subtitle; old student login |
| `academic_calendar` | Attach | Dashboard Important Links (`index.py:312`) |
| `student_handbook` | Attach | Dashboard Important Links |
| `examination_guidelines` | Attach | Dashboard Important Links ("Assessment Guidelines") |
| `show_logo` | Check | Shell logo box |
| `nav_brand_text` | Data | Shell brand name (first choice) |
| `portal_logo` | Attach Image | Shell logo image (falls back to Website Settings `banner_image`) |
| `portal_favicon` | Attach Image | **Login page logo only** (`login_page.py:256`); the portal sets no favicon |
| `login_page_background_image` | Attach Image | Login background; old `www/student/login.py` |
| `font_family` | Select | Shell `--sp-font-family` (+ Roboto Google Fonts URL); Login font |
| `font_size` | Select | Shell `--sp-font-size` (no CSS reads it) and body class `sp-font-sm/lg` (works) |
| `primary_color` | Color | Shell `--sp-primary` (+ derived dark/light/mid), `theme-color` meta; Login primary; PWA manifest `theme_color` |
| `secondary_color` | Color | Shell `--sp-secondary` |
| `background_color` | Color | Shell `--sp-bg` |
| `card_background` | Color | Shell `--sp-card`, `--sp-card-bg` |
| `nav_bg_color` | Color | Shell `--sp-nav-bg` |
| `nav_text_color` | Color | Shell `--sp-nav-text` |
| `sidebar_bg_color` | Color | Shell `--sp-sidebar-bg` |
| `sidebar_text_color` | Color | Shell `--sp-sidebar-text` |
| `sidebar_theme` | Color | Legacy: copied onto nav/sidebar bg when those were never saved (`student_portal_settings.py:251-256`) |
| `success_color`, `warning_color`, `danger_color`, `info_color` | Color | Shell `--sp-success/warning/danger/info` (+ derived `*_bg` not emitted by the shell) |
| `grade_color` | Color | Shell `--sp-grade-color` (Grades page CSS) |
| `grade_excellent_color`, `grade_good_color`, `grade_average_color`, `grade_fail_color` | Color | Shell `--sp-grade-*` |
| `grade_excellent_label`, `grade_good_label`, `grade_average_label`, `grade_fail_label` | Data | **unused** in the Student Portal (the same-named fields elsewhere belong to Faculty/Parent settings) |
| `att_good_threshold`, `att_warn_threshold` | Percent | Attendance page colours (`attendance.py:47-48`) |
| `att_label_good`, `att_label_warn`, `att_label_danger` | Data | Attendance page labels (`attendance.py:49-51`) |
| `sidebar_position` | Select | Body class `sp-right-sidebar` (CSS exists) |
| `sidebar_width` | Select | `--sp-sidebar-w` + body class |
| `nav_height` | Select | `--sp-nav-h` + body class |
| `corner_style` | Select | `--sp-corner-radius` (no CSS reads it) + body class `sp-corners-*` (works) |
| `layout_density` | Select | Body class `sp-compact` |
| `show_student_id_sidebar` | Check | Only inside the commented-out sidebar student card → **effectively unused** |
| `show_announcements_ticker` | Check | Shell ticker |
| `show_cgpa` | Check | **unused** (no CGPA card) |
| `show_today_classes` | Check | **unused** |
| `show_fee_summary` | Check | **unused** |
| `show_quick_actions` | Check | Dashboard Quick Actions |
| `show_course_insights` | Check | **unused** |
| `show_enrollment_info` | Check | **unused** |
| `menu_note_html` | HTML | form note only |
| `select_all_menus` | Check | form JS only (toggles the menu checks) — **no effect on the portal** |
| `menu_dashboard`, `menu_courses`, `menu_attendance`, `menu_timetable`, `menu_exam_schedule`, `menu_fees`, `menu_results`, `menu_announcements`, `menu_enrollment`, `menu_venue_booking`, `menu_profile`, `menu_documents`, `menu_grade_appeal`, `menu_transcript_request`, `menu_placement`, `menu_helpdesk` | Check ×16 | **unused** — the sidebar is hardcoded. (`_base.html:766` reads `sp_settings.menu_placement`, which is not a field, inside an HTML comment.) |
| `payments_exams_banner` | HTML | form only |
| `enable_re_exam_menu` | Check | Re-Exam page redirects to Dashboard when 0 (`re_exam.py:11`); the menu link stays |
| `enable_counter_payment_re_exam` | Check | Re-Exam page (`re-exam.html:551,575`) |
| `re_exam_receipt_print_format` | Link | Re-exam receipt PDF (`api/student_portal.py:757-760`) |
| `enable_improvement_exam_menu` | Check | **unused** |
| `enable_counter_payment_improvement` | Check | **unused** |
| `improvement_exam_receipt_print_format` | Link | Improvement-exam receipt PDF (`api/student_portal.py:833`) |
| `enable_counter_payment_fees` | Check | Fees page (`fees.html:536`) |
| `show_uploaded_documents` | Check | Documents page (menu-hidden) (`documents.py:25`) |
| `reminders_action_banner` | HTML | form only |
| `enable_fee_reminders` | Check | Fee reminder scheduler (`slcm/slcm/fee/scheduler.py`), Fee Dashboard (`fee_dashboard.py:242`) |
| `reminder_sender_name`, `reminder_from_email` | Data | Fee reminder scheduler |
| `enable_7day_reminder`, `reminder_7day_template` | Check / Link | Fee reminder scheduler |
| `enable_1day_reminder`, `reminder_1day_template` | Check / Link | Fee reminder scheduler |
| `enable_overdue_notice`, `overdue_notice_offset`, `overdue_notice_template` | Check / Int / Link | Fee reminder scheduler |
| `enable_google_login` | Check | Login (`login_page.google_enabled("student")`) |
| `google_login_allowed_domain` | Data | Login / `enforce_google_login` |
| `custom_css` | Code | Shell, injected raw at the end of the variables `<style>` |

Totals (non-layout fields, 112): ~31 drive the shell/theme/login, ~25 other pages / scheduler,
**~30 unused** (16 `menu_*`, `select_all_menus`, 5 dashboard `show_*`, `show_student_id_sidebar`, 4 grade labels,
2 improvement toggles) + 3 HTML banners.

---

## 7. Findings

### Serious

| # | Area | Problem | Where |
|---|---|---|---|
| S1 | Security / data | **A student can add any person as Parent/Guardian, unreviewed.** `add_guardian` appends a `Student Parent` row with whatever name/relation/phone/**email** the student types (no format check, no approval, no limit) and saves the whole Student Master with `ignore_permissions`. Parent Portal wards are resolved purely from `Student Parent.email` (`slcm/slcm/utils/parent_portal.py:7-24`, `api/student_payment.py:2919-2944`), the Parent Login Invite Tool creates `slcm_parent` users from those emails, and parent alerts (RFID/attendance/fees, `slcm/notifications/recipients.py`, `parent_rfid_alert.py`) go to them. So the student — not the Registrar — decides who gets parent access to their attendance, fees, grades and payments; the student cannot edit/remove rows afterwards; and the full-document save runs every Student Master hook (fee-structure sync, RFID validate) as a side effect. Method also accepts GET (rolled back on GET, but should be POST). | `api/student_portal.py:2404-2421`, `profile.html:994-1018` |
| S2 | Security | **No portal-role check in the APIs.** `portal_access.guard` covers only `/student-portal` page URLs. Removing the Student Portal role from a user (graduated, suspended, or Roles & Permissions > Portals changed) blocks the pages but `get_portal_notifications`, `get_student_calendar`, `add_guardian`, `submit_bank_details`, `upload_bank_passbook` (and the rest of `slcm.api.student_portal`) keep working for any account whose login matches a Student Master. Same issue as Faculty audit S3. | `api/student_portal.py:11-19` and every method above |

### Medium

| # | Area | Problem | Where |
|---|---|---|---|
| M1 | Security | **Unescaped record data** (www autoescape is off). `student_name` goes into `alt="…"` — Frappe's sanitizer skips values without `<`/`>`, so a name like `x" onload="…` breaks out of the attribute (`_base.html:607,680`, `profile.html:363`); guardian fields the student writes via S1 (`profile.html:645-660`), addresses, notification titles/subtitles/categories (`notifications.html:166,187,188`), `href="{{ n.link }}"` (`:178`), announcement titles (`announcements.html:255,333`), `portal_logo`/`student_photo` in `src`. **Fixed by the rebuild.** | as listed |
| M2 | Security | **Announcement preview decodes HTML entities and renders them raw.** `_plain_text` does `html.unescape` after stripping tags, so text an Academic Admin typed as `<img src=x onerror=…>` (stored as `&lt;…&gt;`) becomes live HTML in every targeted student's browser; ordinary text like "marks < 40" breaks the card. | `announcements.py:128-131`, `announcements.html:262` (also `263`, `339` render `content` raw) |
| M3 | Broken | **The ticker no longer shows new announcements.** Since portal notifications shipped, every announcement save creates a Notification Log (`notifications/events.py:92-106`); `_with_stored_notifications` then drops the live `announcement:` item in favour of the stored one (`type: "stored"`), and the ticker only shows `type == 'announcement'`. Also limited to whatever survives the first 20 feed items (unread stored items come first). | `api/student_portal.py:1160-1173`, `_base.html:1261` |
| M4 | Wrong data | **Bell unread count is wrong.** `count` is the total feed size (read stored items included); the JS adds `count − 20` as "unread" (`_base.html:1207`). Live items' read state is localStorage only, so a new phone/browser shows everything unread; "Mark all as read" marks live items read only in that browser. | `_base.html:1195-1222`, `api/student_portal.py:1522-1532` |
| M5 | Gap | **"View All Notifications" shows the same 20 items** as the bell — no paging, nothing older. (The shared `NotificationCentre.vue` + `portal_notifications.get_feed` already page stored items.) | `notifications.py:41`, `api/student_portal.py:1527` |
| M6 | Wrong data | Bell content: exams come from courses in **any** Attendance Summary (all years) and any published Exam Plan containing that course code (other programmes' plans included); students without Attendance Summaries get no exam items; announcement programme targeting compares `programme_of_study` while the portal shows the enrollment programme (`get_student_programme`); leave and grade-appeal items link to pages hidden from the menu. | `api/student_portal.py:1213-1282` (announcements), `1284-1330` (exams), `1420-1479` (leave, grade appeal) |
| M7 | Performance | **N+1 queries**: the bell runs ~1 child-table query per targeted announcement plus a `Course`/`Classes`/`Exam Plan` lookup per item (~50 queries) on **every page load**, and twice on Notifications; Announcements runs one query per targeted announcement over up to 600 rows; Dashboard looks up `Classes` per attendance summary (≤50) for data it never shows. | `api/student_portal.py:1218-1514`, `announcements.py:69,134-159`, `index.py:95-112,174-206` |
| M8 | Performance / coupling | Dashboard runs the **entire Fees page `get_context`** for one number (fee demands, invoices, re-exam fees, hostel fines…), and the Fees context tries to write Student Master on GET (`fees.py:92,1080`; rolled back). Plus ~15 context values computed and never rendered (`attendance_summaries`, `todays_classes`, `week_classes`, `upcoming_sessions`, `cgpa`, …). | `index.py:12-28,71-306` |
| M9 | Wrong data | **"Current Courses" overcounts**: all `Student Enrollment Course` rows of the academic year, every term and every status (Withdrawn, Dropped, Completed, Carry Forward); fallback counts up to 50 Attendance Summaries from all years. | `index.py:118-145` |
| M10 | Broken | **Dashboard 500 on any internal error**: the `except` sets `portal_error` (never displayed) but leaves `total_outstanding` undefined; `index.html:837` compares it (`>= 100000`) under Frappe's `DebugUndefined` → `UndefinedError`. | `index.py:329-332`, `index.html:836-837` |
| M11 | Wrong data | **Profile Hostel card says "Resident · Hostel accommodation allotted" for every student**, ignoring `is_hosteller`; `hostel_bed` never shown; Department shows "AAD" and Batch "N/A" when empty. | `profile.html:676-700`, `profile.py:83-84,213-214` |
| M12 | Broken | Profile quick action **"Raise a Ticket" → `/student-portal/helpdesk` (404)**; the page is `/student-portal/support`. | `profile.html:747` |
| M13 | Security / data | **Student resolution is ambiguous.** Fallback by `email` / `official_email_id` on non-unique fields; pages take the first `get_value` hit (arbitrary when two Student Masters share an email, e.g. siblings registered from a parent's email or a re-admission), Google linking prefers `official_email_id` first, and `student_scope.own_students` ORs all three and returns **every** match — so REST (`/api/resource/Fee Receipt`, `Attendance Summary`, …) exposes the other student's records while the portal shows one of them. ~25 copies of the lookup. | `api/student_portal.py:11-19`, `security/student_scope.py:37-50`, `utils/login_page.py:172-175`, every page's `_get_student_name` |
| M14 | Access | Pages hardcode role names (`slcm_student`/`student`) instead of `has_portal_access("student")`: users given the Student Portal through a different role in Roles & Permissions > Portals pass the guard and then see "Not a Student Account" unless their `Student Master.user` is set. `_base.html` also runs 3 DB queries in the template for this. | `index.py:43-50`, `_base.html:526-536` |
| M15 | Security | **Unused `create_support_ticket` is still whitelisted, accepts GET and calls `frappe.db.commit()`**: a link/`<img>` on any site makes a signed-in user raise a ticket and emails the support address HTML built by f-string from unescaped `category/subject/description/attachment` (phishing link in an official mail). | `api/student_portal.py:226-315` |
| M16 | Performance | Calendar: the Time Table query pulls **every Office Hours row on the site** in the range (≤100 days) via `or_filters` and filters in Python; the Event query has **no date filter** (all open Public Events ever + participant events) on every navigation. | `api/student_portal.py:2601-2613,2672-2679` |
| M17 | Gap | **Menu settings do nothing**: 16 `menu_*` + `select_all_menus` are ignored, the sidebar is hardcoded; Re-Exam stays in the menu when `enable_re_exam_menu` is off (the page then bounces to the Dashboard). 5 dashboard `show_*` toggles and `show_student_id_sidebar` have no UI. | `_base.html:698-855`, §6 |
| M18 | Fragile | Helpdesk is an iframe restyled by **CSS selectors against Helpdesk's internal markup** (`.flex.h-screen.w-screen > div:first-child`, `.rounded-lg.border.bg-surface-gray-1.p-4 > button`, quick-filter placeholders) — breaks silently on a Helpdesk upgrade; a 500 ms `setInterval` polls the iframe forever; no no-student state. | `support.html:26-75,90-125` |
| M19 | Gap (PWA) | Installed app scope is `/student`, but students sign in at `/login` (outside the scope → the installed app opens a browser tab), unlike Parent (`/parent`) and Faculty (`/faculty`). `/student` has no page; `www/student/login.py` is an old unused login page. | `portal_pwa/student.py:19`, `auth_routing.py:106-108`, `www/student/` |

### Minor

| # | Problem | Where |
|---|---|---|
| m1 | `custom_css` is printed raw inside `<style>` (an admin can close the tag and add script); `portal_logo`/`font_google_url` raw in attributes. Admin-only. | `_base.html:335-337,10-14,575-576` |
| m2 | `_get_student_name` writes `Student Master.user` during a GET page render — always rolled back, so it silently never works. | `index.py:344-349` |
| m3 | Defaults disagree: JSON `sidebar_text_color #475569` vs `_base.html` fallback `#920c24`; grade labels (`A+ / A` vs `A+ / A / S`, `F / AB / AS` vs `D / F`); `--sp-primary-light` fallback is a navy rgba. | `student_portal_settings.json`, `.py:8-101`, `_base.html:22-75` |
| m4 | `_validate_colors` skips the excellent/good/average grade colours (invalid values are silently reset at render). | `student_portal_settings.py:145-156` |
| m5 | Stale test: expects default primary `#1a3c6e` (now `#920c24`) → fails. | `test_student_portal_settings.py:16-19` |
| m6 | Shell reads settings keys that don't exist (`att_good_color`, `att_warn_color`, `att_danger_color`, `menu_placement`) and emits `--sp-font-size` / `--sp-corner-radius` that no CSS uses. | `_base.html:46-47,69-71,766` |
| m7 | Settings computed twice per page (`update_website_context` on every website page + Jinja global), each with `get_single` + `get_singles_dict`; `Website Settings` fetched in the template. | `admission/utils/portal.py:800-806`, `_base.html:4,574` |
| m8 | Important Links default to `#` (opens a blank new tab); a private attachment is unreadable for students (the Single is System-Manager-only). | `index.py:311-317`, `index.html:884-895` |
| m9 | `current_term` falls back to the **site's** current term, not the student's. | `index.py:323`, `profile.py:86` |
| m10 | Bank details: passbooks are uploaded before submit, so a failed submit leaves orphan private files; two quick submits can both pass the "already submitted" check. | `profile.html:1149-1160`, `api/student_portal.py:2444-2446` |
| m11 | `spCall`'s `frappe.call` branch never runs (no frappe.js on these pages); `alert()` fallback for errors. | `_base.html:1301-1355` |
| m12 | Iframe `allow="same-origin"` is not a valid permissions-policy value. | `support.html:25` |
| m13 | Live-item read ids include the status (`fa_mfa:<name>:<status>`), and only the last 300 are kept per browser, so old items can resurface as unread. | `_base.html:929-945`, `api/student_portal.py:1349,1375,1407` |
| m14 | Announcements page doesn't mark the matching stored notifications read, so the bell stays unread after reading them. | `announcements.html` |

**Counts: S 2 · M 19 · m 14.**

Checks asked for, summarised:
- *Record belongs to the signed-in student?* Yes for every in-scope endpoint (all resolve `_get_student()`
  and use only that name); the weakness is the resolver itself (M13) and the missing role check (S2).
- *Writes on GET?* `add_guardian` and `create_support_ticket` accept GET; `index._get_student_name` and the Fees
  context (via Dashboard) write during GET renders (rolled back). Only `create_support_ticket` commits.
- *`frappe.db.commit` in requests?* `create_support_ticket` (`:282`). (Out of scope but nearby:
  `bulk_update_venue_booking_status` `:2401`.)
- *Unescaped record data?* Yes, throughout (M1, M2).
- *`str(e)` to users?* `portal_error = str(e)` is set on all 5 pages but never printed (generic messages only;
  the Dashboard doesn't render it and crashes instead, M10).
- *N+1?* Yes (M7, M8, M16).

---

## 8. Dead code

| What | Where |
|---|---|
| Old shell page + redirect stub | `www/student-portal/student_portal_base.html`, `student_portal_base.py` |
| ~15 dashboard context values and their queries (`attendance_summaries`, `avg_attendance`, `courses_eligible`, `fee_invoices`, `outstanding_count`, `cgpa`, `courses_display`, `todays_classes`, `week_classes`, `upcoming_sessions`, `registration_status`, `current_year`, `year_of_study`, `is_hosteller`, `enrollment`), `_fmt_time`, `_ordinal_year` | `index.py:71-306,384-429` |
| `data-fallback` attribute (never read) | `index.html:790` |
| Profile context never rendered: `id_card` query, `can_download_application`, `can_download_registration`, several `profile.*` keys | `profile.py:36-41,125-136,163-167` |
| Announcements counters `total_count`, `urgent_count`, `important_count`, `expiring_count` | `announcements.py:114-117` |
| `create_support_ticket`, `get_my_support_tickets` (whitelisted, unused — see M15) | `api/student_portal.py:226-348` |
| `add_guardian` duplicate in a www module (unreachable for Website Users through `api_guard`) | `www/student-portal/profile.py:229-247` |
| `spToggleSection` / `spInitSections` (no `.sp-section-toggle`, no `my-info` section), `spCall` frappe.call branch, `.sp-nav-item-m` CSS (typo), commented student card / Sign Out / menu blocks, HTML-commented "Campus & Support" group | `_base.html` |
| Unused settings (§6): 16 `menu_*`, `select_all_menus`, `show_cgpa`, `show_today_classes`, `show_fee_summary`, `show_course_insights`, `show_enrollment_info`, `show_student_id_sidebar`, 4 grade labels, `enable_improvement_exam_menu`, `enable_counter_payment_improvement` | `student_portal_settings.json` |
| Old student login page (unified `/login` is used) | `www/student/login.py`, `login.html` |
| Each page's private copies of `_get_student_name`, `_set_student_nav`, `_set_nav_defaults` | every `www/student-portal/*.py` |

---

## 9. Notes for the rebuild (shell + these pages)

- **Access** — one `require_student(write=False)` (Guest → AuthenticationError; `require_portal_access("student")`;
  resolve by `Student Master.user` only, falling back to `official_email_id`/`email` only when exactly one
  record matches; refuse admin-preview writes). Use it in every student API (fixes S2, M13, M14). Align
  `student_scope.own_students` with it.
- **Boot** — `slcm.api.student_portal.get_boot` (like `faculty_portal/boot.py`): user, student (name, ID, photo,
  programme, term, batch, academic year, status), theme from settings (all §6 "Shell" fields; drop the
  unused ones or wire them: menus, `show_*`), `can_open`, PWA names. Embed in the page for the first paint.
- **Shell parity** — top bar (brand, dark mode toggle, bell, avatar menu: Profile, Helpdesk, Sign out with
  confirm), ticker (fix M3: read announcements from Student Announcement directly, not from the bell feed),
  collapsible sidebar with groups, mini mode, mobile drawer, remembered dark mode / mini / open groups.
- **Notifications** — use the shared `frontend/src/shared/notifications` (`NotificationBell.vue`,
  `NotificationCentre.vue`, `PushSettings.vue`, `get_feed`/`get_unread_count`) and decide what happens to the 7
  "live" sources (exam schedule, results, FA/MFA, condonation, leave, grade appeal, office hours): either emit
  Notification Logs from doc events or keep a small live endpoint with server-side read state (M4, M5).
- **Dashboard** — return only what renders: hero, course count (current term, active statuses — M9), outstanding
  from a shared fee helper (not the Fees page context — M8), quick actions, calendar (reuse
  `get_student_calendar`; add date filters to the Event/OH queries — M16), important links.
- **Profile** — read-only sections + bank details (keep the one-time flow and masking) + guardian: make
  "Add Guardian" a **request** the office approves, or drop it (S1); fix the Hostel card (M11).
- **Helpdesk** — keep the `/helpdesk/my-tickets` embed (or link out) but drop the CSS-selector hacks if
  Helpdesk offers an embed mode (M18); keep `?ticket=` / `?new=1&payment_ref=` deep links.
- **Routes** — single `/student-portal/<path:app_path>` rule, `/student` sign-in page inside the PWA scope (M19),
  keep `/student-portal.webmanifest` and `/student-portal-sw.js` public. Deploy needs `bench build --app slcm`.
