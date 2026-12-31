# Faculty Portal (Vue + frappe-ui, installable app)

Faculty see their classes, mark attendance and class participation, enter grades and assessment
marks, read announcements, book venues and raise helpdesk tickets. Since 2026-11-30 the portal is a
Vue 3 + frappe-ui app; it replaced the server-rendered Jinja pages (`www/faculty-portal/*`) with the
same URLs, the same look and Faculty Portal Settings working (see the table below). The audit done
before the rebuild, with every bug found, is in [faculty_portal_audit.md](faculty_portal_audit.md).

## URLs

| URL | What |
|---|---|
| `/faculty` | Sign-in page (the unified login on the **Faculty & Student** tab) and the installed app's start page. Offers **Install Faculty Portal** |
| `/faculty/login` | Old sign-in link: forwards to `/faculty` (keeps `redirect-to`) |
| `/faculty-portal` | Dashboard |
| `/faculty-portal/communication` | Announcements |
| `/faculty-portal/my-classes` | My Courses |
| `/faculty-portal/attendance` | Attendance (deep links: `?mark=<session>[&from=dashboard]`, `?class_name=`, `?session=`, `?tab=att\|cp\|oh\|condonation`, `?pending=<task>`, `?term=`) |
| `/faculty-portal/marks` | Grades and Assessment Marks (`?course=&academic_term=&exam_plan=&view=assessments&assessment=`) |
| `/faculty-portal/venue-booking` | Venue Booking |
| `/faculty-portal/support` | Helpdesk (the Helpdesk app embedded; `?ticket=<id>`, `?hd=<path>`) |
| `/faculty-portal/profile`, `/faculty-portal/settings` | My Profile, Settings (from the account menu) |
| `/faculty-portal.webmanifest`, `/faculty-portal-sw.js` | The installable app's manifest and service worker (public) |

Signed-out visitors to `/faculty-portal/...` are sent to `/faculty?redirect-to=…`. The removed
`course-offerings` page (it never worked) now opens My Courses.

## Who can see what (server-side)

Every Faculty Portal API (`slcm/api/faculty_portal.py`, `slcm/api/faculty_grades.py`,
`slcm/api/faculty_assessment_marks.py`, the faculty methods of `google_calendar_sync.py`) starts with
`slcm.faculty_portal.access.require_faculty()`:

1. a signed-in user with the **Faculty Portal** role from Roles & Permissions > Portals (default
   `slcm_Faculty`). Before, only the page URLs checked it;
2. a Faculty record linked to the user (`user_id`, official email or email);
3. writes are **POST only** (no explicit commits) and refuse an **admin preview**: a System Manager
   without a Faculty record sees the first active faculty member's portal, read-only;
4. data is limited to the faculty member's own classes (`Classes.faculty`); an attendance session is also
   open to its own instructor (a substitute), so a session with no class is open only to its instructor;
5. attendance is refused for a Cancelled / Postponed session or one on a later day, and only Present /
   Absent are accepted; a new venue booking must pass the room picker's rules (venue type, capacity, the
   venue's allowed roles, free at that time). Before, these were checked only in the page.

**Student Course Marks** (desk / `/api/resource`): a user whose only marks role is `slcm_Faculty` can
read and change only the marks of courses and terms they teach (`has_permission` +
`permission_query_conditions`); office roles are unchanged.

## Settings (Faculty Portal Settings) and what they do

| Setting | Effect |
|---|---|
| Portal Title / Subtitle, Navbar Brand Text, Show Logo, Portal Logo | Navbar brand. Logo falls back to Website Settings > Banner Image; title is the browser tab title and names the installed app |
| Portal Favicon | Browser tab icon |
| App Icon (installed app) | Icon of the installed app (home screen, Android, iPhone, notifications); six sizes generated on save, built-in icon when blank. See [portal_app_icon.md](portal_app_icon.md) |
| Font Family | Merriweather / Poppins / Roboto (Google Fonts), Inter (bundled), system |
| Font Size | Scales the portal: Small 93 %, Normal 100 %, Large 107 % |
| Primary Colour | Active menu item, buttons, links, highlights; the navbar with Sidebar Theme Dark; the app's theme colour. Lifted automatically in dark mode |
| Secondary / Accent Colour | Account avatar; active menu icon on a dark sidebar |
| Page / Card Background | As named (light mode) |
| Sidebar Theme | Light: light navbar, brand-coloured text. Dark: navbar in the Primary Colour with the Navbar Text colour, navy sidebar |
| Navbar Text / Icon Colour | Navbar text with Sidebar Theme Dark (unreadable colours fall back to white / Primary) |
| Active Menu Text, Menu Text, Menu Hover Background / Text | Sidebar menu colours |
| Success / Warning / Danger / Info | Badges, alerts, attendance bands |
| Grading Colours + labels | Grade colours on Grades: a grade takes the colour of the band whose label lists it; failing grades the fail colour |
| Attendance Thresholds + labels | Good / Low / Critical bands for attendance percentages (My Courses, drill-downs, Attendance) |
| Sidebar Position / Width, Navbar Height, Corner Style, Layout Density | Layout |
| Show Faculty ID / Department in Sidebar | The sidebar's profile block |
| Dashboard Panels | Today's Schedule, Class Statistics, Pending Evaluations (Pending Tasks), Quick Actions, Announcements Ticker. Upcoming Exams has no data source |
| Enable Attendance Marking / Bulk Attendance / Student Photos | Attendance: Save (server refuses when off), Check all / Uncheck all, photos |
| Enable Marks Entry / Grade Remarks / Class Grade Statistics | Grades: editing (server refuses when off), Remarks column, statistics |
| Allow Marks Edit After Submission | Whether faculty may set Submitted marks back to Draft (off: only the examination office can) |
| Self-Service Permissions | Which of the faculty member's own preferences the Settings page offers |
| Enable LMS Navigation + LMS URL | LMS menu item (new tab) and the course title link on My Courses |
| Custom CSS | Added after the portal's styles. Hooks: `fp-nav`, `fp-sidebar`, `fp-nav-item`, `fp-main`, `fp-card`, `fp-card-header`, `fp-stat-card` |
| Enable Google Login / Allowed Domain | Sign-in page (unchanged) |

Settings with no feature behind them (assignments, office hours, student queries, leave, workload,
proxy alert, auto-close minutes, attendance edit window, internal marks, language) still do nothing;
the attendance lock comes from Attendance Settings > Attendance Lock Hours.

### Faculty member's own preferences (Settings page, Faculty Portal User Preferences)

Theme (Follow Portal / Light / Dark) and accent colour, text size, layout density, and hiding the
Today's Schedule / Pending Tasks / Class Statistics panels, each only when the admin allows it. Saved
on the server, so they follow the user to every device. The navbar moon button is a per-device switch
(`fp-dark`). "Forgot password?" emails a reset link (Frappe's standard reset).

## Pages

- **Dashboard**: faculty card, Today's / Upcoming sessions (Mark → attendance), Courses / Students /
  Attendance Tasks figures with drill-downs (search, filters, sort, CSV), Pending Tasks (5 kinds),
  My Calendar (Event / Institution / Time Table layers, Month / Week / Day, Day on phones), Google
  Calendar sync, Quick Actions, announcements ticker.
- **Announcements**: Faculty Announcements targeted at all faculty, the department or the faculty member,
  not expired, Urgent first; search, type and priority filters.
- **My Courses**: figures, search / year / term / status filters with chips, grid or list (the title opens
  the LMS in both when LMS navigation is on), details with
  the enrolled students (loaded on demand), links to Attendance and Grades.
- **Attendance**, **Grades**: see the sections below.
- **Venue Booking**: figures, my bookings (table / phone cards, status filter), new booking (only free
  venues of the type and size, for the time), details, **Cancel** while pending.
- **Profile**: details, assigned courses, edit phone / qualification / specialization / experience /
  institution / highlights, change password.
- **Helpdesk**: the Helpdesk app inside the portal (agents: all tickets, others: their own), following the
  portal's font and dark mode. The Helpdesk's own sidebar is hidden on wide screens only; on phones it
  uses its own phone layout (hiding its "first column" there blanked the page, fixed 2026-12-01).
  Needs Helpdesk permissions for `slcm_Faculty` in Roles & Permissions, like `slcm_Student` has
  (HD Ticket, HD View and the other HD DocTypes the student role has, "only if creator"). No code
  or patch grants them: without them the page shows "Insufficient Permission for HD View" and no
  tickets (seen on a local copy, 2026-12-11).

- **Attendance**: today's sessions, Completed / Marked / Pending / Upcoming tiles with drill-downs (search,
  sort, CSV), term picker, tabs Attendance / Class Participants / OH / **Condonation**, filters (course,
  type, dates, status, pending-task chip), sessions as a table (cards on phones). The mark dialog has the
  session strip, lock / reopen notes, counters, search, Check all, participation marks 0–10, RFID
  activation with countdown (the class's faculty member or the session's instructor), audit footer,
  per-student history and an unsaved-changes warning. Saving still records Present / Absent only (Late etc.
  become Present, as before); future, Cancelled and Postponed sessions are read-only in the dialog and
  refused by the server. The tab follows the address, so the bell's condonation link works on the page. **Condonation**: pending requests of the faculty member's classes with
  Recommend / Not recommend (+ remarks), stored in the new Faculty Recommendation fields of Student
  Attendance Condonation.
- **Grades** (`/faculty-portal/marks`): course / exam plan selector kept in the address, course facts,
  statistics and grade distribution, the grade sheet (amber = changed, red = invalid with the reason;
  Enter / arrows; Ctrl/Cmd+S; one request saves every change), Download Template, Upload Marks (check
  first, nothing saved unless every row is valid), Calculate Grades, Mark as Submitted / Draft (Draft only
  when allowed), Re-Exam & Improvement (improvement marks capped at the course maximum), and the
  **Assessment Marks** view (1st / 2nd submission per scheduled assessment within its window). Phones get
  one card per student.

Screen sizes: phones (< 768px) get a bottom tab bar (Home, Courses, Attendance, Grades, More → the
menu drawer), card layouts instead of wide tables (sessions, drill-downs, bookings, grade sheets) and
the calendar on Day view; tablets (768–1023px) keep the sidebar as icons only, so pages get the width;
from 1024px the full sidebar (collapsible to icons, remembered per device). Card grids size their
columns from the space available. Checked at 320, 360, 400, 768, 1024 and 1366px: no sideways scrolling
and no clipped content on any page or dialog.

Navbar bell: the shared portal bell ([Portal notifications](../notifications/portal_notifications.md)):
**Needs attention** lists pending attendance sessions and condonation requests (the sidebar's
Attendance pill and the dashboard's Attendance Tasks use the same count); **Latest** the stored
notifications (announcements, approval requests, admin messages), with *View all* at
`/faculty-portal/notifications` and push settings at `/faculty-portal/notifications/settings`.
Signing out unsubscribes this browser from push.

## Responsive layout

Checked page by page and in every dialog, drawer and menu at 320, 360, 390, 768, 1024 and 1366 px: no
sideways page scroll. Phones (< 768 px) get the bottom tab bar and the menu drawer; tablets (768–1023 px)
the icon sidebar. Tables switch to one card per row below 1024 px (attendance sessions, venue bookings,
the dashboard and attendance drill-downs); from 1024 px they show a table, and the less important
columns (session Type, booking Admin remarks, course Academic year / Credits) appear from 1280 px. The
grade sheet is a spreadsheet: it scrolls sideways inside its box with the student column pinned (cards
on phones). Table scrollers are `position: relative` (`.fp-scroll-x`), so screen-reader labels in cells
can't widen the page.

## Installable app (PWA)

Same approach as the Parent Portal. `slcm/faculty_portal/pwa.py` serves the manifest and the service
worker (the shared portal worker, `slcm/portal_pwa/service-worker.js`, which also receives push) from the site root; **scope `/faculty`** covers `/faculty` (sign-in) and `/faculty-portal/...`.
The install popup shows on `/faculty` and inside the portal (not in an admin preview): one-click Install
where the browser offers it, otherwise the steps (iPhone / iPad: Share → Add to Home Screen). "Not now"
hides it for the visit; the account menu's **Install app** brings it back. The worker never caches
pages or API data (no student data on the device), only the hashed build files and icons, and shows an
offline page without a connection. Icons: `slcm/public/pwa/faculty/`. `frontend/src/shared/pwa.js` serves
both apps (`configurePWA("faculty" | "parent")`).

## Code

| Layer | Where |
|---|---|
| Page shell, boot data | `slcm/www/faculty-portal.html`, `faculty_portal.py`, `slcm/faculty_portal/boot.py` |
| Sign-in page | `slcm/www/faculty/index.py` (+ `login.py` redirect) |
| Access gate | `slcm/faculty_portal/access.py` |
| API | `slcm/api/faculty_portal.py`, `faculty_grades.py`, `faculty_assessment_marks.py` |
| Data builders | `slcm/faculty_portal/` (`dashboard`, `attendance`, `courses`, `announcements`, `venue`, `profile`, `tasks`) |
| Vue app | `frontend/src/faculty_portal/` |

## Tests

- `bench --site <site> run-tests --module slcm.tests.test_faculty_portal` (shell, access, announcements,
  courses, venue incl. booking rules, preferences, removed endpoints), `…test_faculty_portal_dashboard`,
  `…test_faculty_portal_attendance` (incl. not-held / future sessions, status values, instructor + RFID),
  `…test_faculty_portal_grades`.
- Browser: `cd slcm/tests/faculty_portal/ui && FACULTY_PORTAL_SID=<sid> npx playwright test` (28 tests).

Removed whitelisted methods nothing called any more: `drilldown_venue_bookings` (matched bookings by
name, so it could list someone else's), `drilldown_condonation`, `drilldown_student_groups`,
`drilldown_weekly_hours` (drill-downs of the old Jinja dashboard), and the single-cell grade saves `save_mark`, `save_grade`,
`save_remark`, `save_reexam_mark`, `save_improvement_mark` (they committed inside the request; the page
saves everything through `save_changes`).

## Deployment

`bench --site <site> migrate` (condonation field), `bench build --app slcm` (the build output is not in
git), `bench restart`, then clear the website cache. Check that `allow_marks_edit_after_submission` in
Faculty Portal Settings is what the examination office wants: when off, faculty can no longer
un-submit marks themselves.
