# Student Portal — academic pages: audit before the Vue rebuild (2026-12-07)

Read-only audit of the server-rendered academic pages in `slcm/www/student-portal/`
(Courses, Attendance, Timetable + `_calendar.html`, Assessment Schedule, Exam Timetable, Grades)
and every backend method they call. Paths are relative to `apps/slcm/slcm/` unless noted.
Severity: **S** serious (security, data loss, wrong data) · **M** medium · **m** minor.
"Fixed by the rebuild" = the Vue version does not have the problem unless someone re-creates it.
Nothing was run against a site; findings are from reading the code (Frappe source checked where noted).

---

## 0. Routing, shell and shared plumbing

### Routes (hooks.py:916-952)

| URL | How it resolves | Template | Controller actually used |
|---|---|---|---|
| `/student-portal` | rule `hooks.py:936` → `student-portal/index` | index.html | index.py |
| `/student-portal/courses` | rule `hooks.py:937` (identity; folder route would do the same) | courses.html | courses.py |
| `/student-portal/attendance` | rule `hooks.py:938` (identity) | attendance.html | attendance.py |
| `/student-portal/results` | rule `hooks.py:942` (identity) | results.html | results.py |
| `/student-portal/timetable` | **folder route** (no rule) | timetable.html | timetable.py |
| `/student-portal/exam-schedule` | **folder route** | exam-schedule.html | **exam_schedule.py** |
| `/student-portal/exam-timetable` | **folder route** | exam-timetable.html | exam_timetable.py |

- Frappe maps a template to its controller by replacing `-` with `_` in the basename
  (`frappe/website/page_renderers/template_page.py:139-145`). So `exam-schedule.html` runs
  **`exam_schedule.py`**; `exam-schedule.py` is never loaded (and is not importable — hyphen).
- `.py` files under `www/` are not downloadable (`static_page.py:12-23` blocks `py`).
- The identity rules for courses/attendance/results/fees/profile/support/venue-booking are redundant
  (folder routing already serves them). For the SPA they are replaced by one
  `{"from_route": "/student-portal/<path:app_path>", "to_route": "student-portal"}` like the Parent/Faculty portals.
- PWA: `page_renderer` already lists `slcm.portal_pwa.student.StudentPortalPWAPage` (`hooks.py:905`,
  `slcm/portal_pwa/student.py` + `service-worker.js`) — reuse/align with the parent/faculty PWA pattern.
- `role_home_page`: `slcm_Student` → `/student-portal` (`hooks.py:911`).

### Shell / access (`_base.html`, shared by every page)

- Guest: `_base.html:533-534` JS-redirects to `/login?redirect-to=/student-portal` (no server 302; page
  context is still built first — every `get_context` returns early for Guest, so no data leaks).
- "Not a student" screen (`_base.html:526-545`): shown when the user has neither role `slcm_student`/`Student`
  (raw `Has Role` lookups — hardcoded role names) nor a `Student Master.user` link. **But every page's
  `get_context` already ran its queries before this check** and resolves the student by
  `Student Master.user`, then `.email`, then `.official_email_id` (`_get_student_name`, copied 6×:
  courses.py:434, attendance.py:439, timetable.py:395, exam_schedule.py:396, results.py:513,
  `api/student_portal.py:_get_student` :11, `student_payment._require_student` :180,
  `google_calendar_sync._get_student_for_session_user` :132). A user with an email equal to a student's
  `email` / `official_email_id` but no `user` link and no student role gets the data built server-side but
  sees the "Not a Student Account" screen; with the role, they see that student's data. Rebuild: one
  `require_student()` helper (role + linked Student Master) used by every API — same as `require_faculty`.
- Sidebar entries for these pages (`_base.html:729-800`): Academics → Courses, Attendance, Timetable;
  Assessments → Exam Timetable, Assessment Schedule, Re-Exam Application, Grades (Grade Appeal commented out).
- **Student Portal Settings `menu_*` checks (menu_courses, menu_attendance, menu_timetable,
  menu_exam_schedule, menu_results, …) are never read** — every link is always shown and every page is
  always reachable. Only `menu_placement` is referenced, inside an HTML comment. (Gap, see M list.)
- Theme tokens from Student Portal Settings via `get_student_portal_settings()` (`_base.html:5-66`):
  primary/secondary/background/card/nav/sidebar colours, status colours (success/warning/danger/info),
  grade colours (`--sp-grade-*`), attendance colours (`--sp-att-*`), font, corner style, nav height,
  sidebar width, `custom_css`. The academic pages consume `--sp-success/warning/danger/primary` only.

### Error handling pattern

Every page wraps its builder in `try/except Exception as e` → `frappe.log_error(...)` →
`context.portal_error = str(e)`. `str(e)` is **not** rendered anywhere (only Courses and Grades print a
generic banner; Attendance, Timetable, Assessment Schedule, Exam Timetable render their *empty state*
on error — "No attendance records yet", "No exam timetable yet" — so a crash looks like "no data").

---

## 1. Courses — `courses.html` / `courses.py`

### 1.1 Features
- Page title "Courses". `no_student` → warning "No student record found… contact the Registrar's Office".
- `portal_error` → danger banner "Error loading courses".
- Empty state "No courses found / No classes are linked to your cohort yet" when no section has courses.
- **One section per (academic year, year of study)**, newest first (`courses.py:107-120`): header with
  `term_label` ("Year N") and the academic year. Rows that are not the enrolment's current
  (year, AY) get status forced to "Completed" (`courses.py:118-119`).
- **Course card** per course (sorted by course name):
  - Course name, badges: course code, "N Credit(s)", course type (Core/Elective… when not "—").
  - "Next Session": date + time range of the next Time Table session (or "No upcoming sessions").
  - "Venue": venue of the next session (or "—"). "Faculty": next session's instructor name, else the
    class's faculty.
  - "Upcoming sessions" strip (only when ≥2 future sessions): the 2nd and 3rd upcoming sessions as chips,
    plus "View Timetable" → `/student-portal/timetable?course=<class_name>`.
- Bottom CTA "Want to see your full schedule?" → `/student-portal/timetable`.
- Computed but **not rendered**: attendance % / colour / eligibility per course (`att_*`,
  `eligible_for_exam`, `total_class_hours`, `attended_classes`, `total_classes`), course `status`,
  faculty-advisor, term tabs (`all_terms`, `active_term_label`, `active_enrollment`). Decide in the rebuild
  whether to show attendance % on the card (the data is already joined).
- No JS, no endpoints.

### 1.2 Data (`get_context`, all reads, all `ignore_permissions=True`)
1. `Student Master` doc (nav: name, registration_id, photo, department, batch) + `get_student_programme`
   (`slcm/utils/exam_schedule.py:19`).
2. **Every** `Course` row (name, course_code, credit_value) and **every** `Faculty` row (name, first/last)
   — whole tables (`courses.py:31-38`).
3. `Attendance Summary` for the student (class_name, course, attendance_percentage, total_class_hours,
   attended_classes, total_classes, eligible_for_exam) keyed by class and by course.
4. `Student Enrollment` (all, `creation desc`) + current Academic Log via
   `student_enrollment.get_current_logs` (academic_year, year_no). If none: a synthetic enrolment from
   `Student Master.programme_of_study/academic_year/current_year/batch`.
5. Per enrolment: `Student Enrollment Course` child rows (class_name, course, credits, course_type, status,
   grade, academic_year, year_no). Fallback when an enrolment has none: `Classes` of programme +
   academic_year + year_no (one per course).
6. `Classes` (course_name, faculty, credit) for the child rows' class names.
7. **Per course** (`_build_course_entry`, `courses.py:290-431`): two `Time Table` queries — future
   sessions (`schedule_date >= today`, by class_name or course) and weekly-repeating series roots
   (`repeat_frequency=Weekly`, `parent_schedule` not set); repeats expanded 30 days ahead in Python; today's
   sessions before "now" dropped; sorted.
- Credits precedence: `Course.credit_value` → `Classes.credit` → `Student Enrollment Course.credits`.

### 1.3 Settings used
None directly (colours only via `_base.html`). The attendance colour thresholds are hardcoded 75/60
(`courses.py:423-428`) instead of `att_good_threshold`/`att_warn_threshold` (unused today since attendance
isn't rendered).

### 1.4 Reuse for the rebuild
- `slcm.api.student_portal._student_class_names(student)` (`api/student_portal.py:2561`) is the canonical
  "classes of this student" set (Class Enrolled Student + Student Enrollment Course + Attendance Summary).
- `get_enrolled_courses` (`utils/exam_schedule.py:36`) gives class/course/term rows.
- Next/upcoming sessions should come from `_student_calendar_timetable` (`api/student_portal.py:2589`) for a
  short window instead of per-course queries.

---

## 2. Attendance — `attendance.html` / `attendance.py`

### 2.1 Features
- Title "Attendance". KPI tiles: **Ongoing Courses** (= number of Attendance Summary rows, all terms) and
  **Below {good threshold}%** (count; red when > 0). Alert banner "N courses below X% attendance".
- Tabs: **Overview**, **OH**, **Class Participation** (client-side tab switch, `spSwitchTab`).
- **Overview**
  - Empty state when no summaries.
  - "Course-wise Attendance" grid, one box per Attendance Summary (grouped by term, term label on the box):
    course name, code · credits, status pill (Good/Low/Critical label from settings), big %,
    "attended / total h attended", progress bar with a marker at the minimum %, facts: Minimum, Shortfall
    (or "None"), OH hours (if > 0), Condoned hours (if > 0); footer pill "Exam eligible" / "Not eligible for
    exam" (when `eligible_for_exam` is not null). Box turns "low" when pct < `minimum_required_percentage`
    (fallback: good threshold).
  - **Attendance Calendar** (month grid, Sun–Sat, prev/next month buttons, legend Present / Absent /
    Scheduled / Holiday). Data is embedded JSON for **prev, current and next month only** — navigating
    further shows empty months. Cells: holiday label; dots for present/absent/scheduled; click → **Day
    modal**: holiday banner, summary strip (sessions, total hours, present count, absent count), and one card
    per session (course, status badge, session type chip, scheduled from–to, hours, venue, RFID in/out
    times). Upcoming OH sessions are added as "Scheduled".
- **OH tab** / **Class Participation tab** (macro `_part_tab`): filters Course + Week (client-side), one
  collapsible card per Student Group (title = week name, course, date range, "x / held attended",
  "y / held participated"), table per session: Date + weekday, Time, Venue, Faculty, Session (slot), Attendance
  pill, Participation pill, **View** button → "Session Details" modal. Marks are deliberately never shown.
- **Condonation / leave features: none on the page any more.** The condonation modal was removed, but
  leftovers remain (see dead code). There is no leave feature on this page (leave is `leave-request` /
  `hostel`, out of scope).
- Endpoints called by the page JS: **none**. `spCall` (attendance.html:738) and `spUploadFile`
  (:765, uploads `is_private=0` to `/api/method/upload_file`) are defined but never called.

### 2.2 Data (`get_context`, all reads, all `ignore_permissions=True`)
- `Attendance Settings` single: `allow_condonation`, `condonation_min_percentage` (unused by the template).
- Student Portal Settings: thresholds + labels (see 2.3).
- `Condonation Reason` (all names) — unused by the template.
- `Attendance Summary` for the student (name, class_name, course, department, academic_year/term,
  total_classes, attended_classes [= credited **hours**, see `utils/attendance_calculator.py:96`],
  total_class_hours, total_attended_class_hours, total_office_hours, total_condonation_hours,
  attendance_percentage, minimum_required_percentage, eligible_for_exam, last_updated), ordered
  `academic_term desc, class_name asc`.
- **Per summary** `frappe.db.get_value("Classes", …)` (course_name, faculty, faculty_name, academic_term,
  course, credit) — N+1 (`attendance.py:100-116`).
- `Student Attendance Condonation` for the student (name, class_name, course, sessions, hours, reason,
  final_status, faculty_recommendation, remarks, creation) — unused by the template; note
  `faculty_recommendation` may not be a real column (faculty audit S11), the `try` hides that.
- `get_student_participation(student)` (`utils/class_participation.py:310`) → OH / CP groups.
- `Student Attendance` last 30 days (limit 30) → `recent_attendance` — unused by the template.
- Calendar: `Student Attendance` (prev-month start → next-month end) + batched `Time Table` (from/to,
  venue) + batched `Classes` for classes missing from summaries + `Academic Holiday` in range;
  assembled to `{date: {has_present, has_absent, has_scheduled, is_holiday, holiday_name, holiday_type,
  sessions[]}}` and dumped into `<script type="application/json">` (attendance.html:425).
- Overall stats: `avg_attendance` (plain mean of per-course % — unused), `total_courses`,
  `courses_below_75` (**hardcoded `< 75`**, attendance.py:154), `courses_eligible` (unused).

### 2.3 Settings used
`att_good_threshold`, `att_warn_threshold`, `att_label_good`, `att_label_warn`, `att_label_danger`
(attendance.py:42-57). Attendance Settings: `allow_condonation`, `condonation_min_percentage`.

### 2.4 Whitelisted condonation / OH endpoints (exist, not called by any frontend — grep of html/js/vue)

| Method | File:line | HTTP | Checks |
|---|---|---|---|
| `slcm.api.student_portal.get_condonation_reasons` | api/student_portal.py:26 | GET/POST | none (any logged-in user, incl. non-students) |
| `slcm.api.student_portal.submit_condonation_application` | api/student_portal.py:133 | **GET/POST** | not Guest; own Student Master; `allow_condonation`; one pending per class. **No check that `class_name` is one of the student's classes**; `insert(ignore_permissions)` + `frappe.db.commit()`; `frappe.throw(str(e))` |
| `slcm.api.student_portal.register_office_hours_attendance` | api/student_portal.py:351 (decorator duplicated :350-351) | **GET/POST** | not Guest; own Student Master; session status "Scheduled"; duplicate check. **No check that the student belongs to the OH group/class**; inserts a `Student Attendance` **status Present**, `source=Manual`, `ignore_permissions` + commit; `throw(str(e))` |

### 2.5 Parent Portal reuse
`slcm/parent_portal/attendance.py` already does this page better and is student-agnostic once given a
student name:
- `get_context(context, ward)` — summaries with **one** batched `Classes` query, band via
  `common.attendance_band` (settings thresholds), `required_pct`, shortfall, `None` pct for "no classes yet".
- `common.attendance_stats(summaries, good)` — avg / below / eligible, ignoring summaries with no %.
- `get_month(student_name, "YYYY-MM")` (`parent_portal/attendance.py:88`) — one month of calendar data,
  any month (fixes the 3-month window), validated month bounds.
- Split `get_context` so the summaries builder takes a student name (no `get_parent_context`), then expose
  `student_portal.attendance.summary()` / `.month(month)` endpoints with `require_student()`; add the OH/CP
  groups from `get_student_participation`, which the parent version lacks.

---

## 3. Timetable — `timetable.html` / `timetable.py` + `_calendar.html`

### 3.1 Features
- Title "Timetable"; **"Sync to My Calendar"** button (when a student record exists).
- **Course filter** (custom dropdown, `?course=<Classes name>`, "All Courses"); picking submits the GET form
  (full page reload).
- **Calendar** = shared `_calendar.html` (also used by the Dashboard `index.html:875`), variant `page`,
  title "Schedule", default view from `?view=` (day/week/month; default week), course from `?course=`.
  - Views Day / Week / Month (last view + layer choices remembered in `localStorage`
    `spd-cal-prefs-<variant>`), Prev / Next / Today, label.
  - Layers (checkbox toggles): **Class Sessions**, **University Events**, **Office Hours**.
  - Week/day: hour grid with positioned blocks (time, title, venue); month: chips (max 3 per day + more);
    clicking a day header/cell opens Day view; clicking an item (day view) or hovering shows a tooltip
    (title, layer, date, time, venue, faculty, description).
  - Loads ranges lazily and caches per day; error banner "Could not load calendar data" / "Some calendar data
    could not be loaded".
- **Sync modal**: radio choice Official email / Personal email (or "No email on file" warning) → "Sync Now".
  Toast with "Calendar invites sent for N session(s) to <email>" or the server message.

### 3.2 Endpoints

| Called from | Method | File:line | HTTP | Checks |
|---|---|---|---|---|
| `_calendar.html:273` (fetch GET) | `slcm.api.student_portal.get_student_calendar(start, end, class_name)` | api/student_portal.py:2704 | GET (no `methods=`) | not Guest; own Student Master via `_get_student`; range capped at `_CAL_MAX_DAYS`; `class_name` only filters the student's own sessions (no leak). No type hints. Items: class sessions (Time Table of `_student_class_names`), OH (Time Table `based_on=Office Hours` whose OH Student Group lists the student; ungrouped OH → student's classes), Institutional Calendar (`faculty_portal._cal_institutional`), `Event`s that are Public or list one of the student's emails as participant (repeats expanded; Time Table sync copies skipped). Errors per layer reported in `errors`. |
| `timetable.html:290` (`spCall` → `frappe.call` POST) | `slcm.slcm.doctype.time_table.google_calendar_sync.sync_student_calendar(email)` | google_calendar_sync.py:171 | **GET/POST** (no `methods=`) | own Student Master; `email` must be one of student.email / official_email_id / personal_email. Then **synchronously** for every upcoming Time Table of `_get_enrolled_classes` (no limit): creates Google event if missing, adds the student's Contact as participant, `event.save(ignore_permissions)`. Creates a `Contact` for the email if none. |

### 3.3 Data (`get_context`)
- Nav + `official_email_id`, `personal_email` (for the sync modal).
- `?view`, `?course`, `?from_date`, `?to_date` read from `form_dict`.
- `all_courses` = `Classes` (name, course_name) of `_student_class_names(student)` — the filter list.
- **Dead server work** (computed, never rendered since the page moved to `_calendar.html`): week/month/day
  bounds, `date_label`, `prev_date/next_date`, Time Table fetch + weekly-repeat expansion, Faculty names,
  `days` grid, `schedules_by_day` with pixel positions and overlap clustering, `color_map`,
  `total_this_week`, `today_count` (timetable.py:54-311). The dead `_build_days` also labels a Sunday-start
  week "Monday…Saturday" and drops Saturday (timetable.py:344-357) — harmless only because it's unused.

### 3.4 Settings used
None (Student Portal Settings `menu_timetable` ignored).

### 3.5 `_calendar.html` usage
Included by `timetable.html:220` (variant `page`, course filter) and `index.html:875` (dashboard, variant
`fill`). Context keys it reads: `cal_variant`, `cal_title`, `cal_default_view`, `cal_course`,
`calendar_today`. In the SPA this becomes one `StudentCalendar.vue` component (props: variant, defaultView,
classFilter) on both Dashboard and Timetable, mirroring the Faculty Portal calendar.

---

## 4. Assessment Schedule — `exam-schedule.html` / **`exam_schedule.py`** (exam-schedule.py is a dead copy)

### 4.1 Features
- Title "Assessment Schedule". Tiles: **Upcoming Assessments** (count of assessments with a future
  date/deadline) and **Next Assessment Date** (+ "course · assessment label").
- Empty state "No Assessment Schedule Yet".
- One section per plan (published-results plans first, then by name): header "<term> — Assessment timetable
  for this trimester", **search box** (filters rows by course name/code, client-side).
- Plan card: exam name, term, "N Course Paper(s)", "Grades Published <date>" (from Student Result Publish),
  status badge (Exam Plan status), **View Grades** → `/student-portal/results` when published.
- Table: #, Course / Paper (name + code before the first "-"), Assessment Date (next assessment date + "Next:
  label", else "To be announced"), Attendance (Present/Eligible green, Detained/Absent/Low Attendance red,
  else "Pending"), Status → "**N Assessments**" toggle (whole row clickable) expanding a sub-table:
  Assessment (label + remarks/marks text), Assessment Date (office's free-text `date_text` or formatted date),
  1st Submission Deadline, 2nd Submission Deadline, Status badge (Due Soon / Upcoming / Open /
  2nd Submission Open / Closed / Completed / To be announced).
- Static fake pagination footer ("< 1 >"), no behaviour.
- "Course papers … have not been mapped yet" when a plan has no courses.
- Assessments whose term has no visible Exam Plan get a synthetic card "Assessments" (`exam_schedule.py:231-244`).
- No endpoints.

### 4.2 Data
- `get_visible_exam_plans(student)` (`utils/exam_schedule.py:65`) → `{exam_plan: {courses}}`: plans that are
  Active or where the student has a marks row, limited to courses the student is enrolled in **for the plan's
  term** (Student Enrollment Course, not Dropped/Withdrawn) via Exam Course Schedule / Course Schema
  Assignment / own marks.
- `Student Course Marks` (plan, course, attendance_status, enrollment_status, status) for those plans.
- `Student Result Publish` (exam_plan, is_published, published_on) for the student.
- **Per plan**: `Exam Plan` get_value (exam_name, term, status, timetable_published, reexam_*,
  timetable_show_invigilator) and, if `timetable_published`, `Exam Course Schedule` rows (date, times, venue,
  hall, id_from/id_to, invigilator) → the student's room by ID range (`_student_room`, one extra
  `registration_id` query per multi-room course).
- **Per course**: `Course` get_value; `_get_attendance` → `Exam Plan.term` get_value + `Attendance Summary`
  (by course + term): Present if eligible, Detained if % < minimum, "" if no hours held.
- `_attach_assessments` — one SQL: `Exam Assessment Schedule Item` ⨝ `Exam Assessment Schedule`
  (status Active) ⨝ the student's `Student Enrollment Course` (course + `academic_term` = schedule term, row
  status **Ongoing**, enrolment not Dropped) ⨝ `Classes` (programme match, fallback enrolment programme).
- `Re Exam Registration` count (status Registered) → `reexam_requests`.
- Computed but **not rendered**: exam_date, exam_time, venue, invigilator, hall_ticket_status,
  enrollment_status, marks_status, `total_exams`, `total_courses`, `eligible_courses`,
  `results_published`, `reexam_requests`, `plan.academic_year` (never set).

### 4.3 Settings used
None (Student Portal Settings `menu_exam_schedule` ignored). Exam Plan flags as above.

---

## 5. Exam Timetable — `exam-timetable.html` / `exam_timetable.py`

### 5.1 Features
- Tiles: **Upcoming exams** (rows dated today or later) and **Next exam** (date, course · time · room).
- Empty state "No exam timetable yet".
- One card per visible plan (published first): title, term · "N papers", badge **Published** / **Not
  published yet**. Unpublished → "Timetable not published yet" message (no dates leak).
- Table: Date ("To be announced"), Session & time (+ session name), Course / paper (name, code · paper),
  Room (venue | hall), Invigilator column (only when the plan shows invigilators and any row has one),
  Status: Detained / Re-exam / Done (past) / Scheduled. Past rows greyed.
- Re-exam rows (" (Re-exam)") when `reexam_timetable_published` and the student has a `Re Exam Registration`
  with status Registered.
- Note "Not in the timetable yet: <courses>" for enrolled courses missing from a published timetable.
- No endpoints.

### 5.2 Data
- Imports helpers from the Assessment Schedule controller with
  `importlib.import_module("slcm.www.student-portal.exam_schedule")` (exam_timetable.py:11).
- `get_visible_exam_plans`; per plan: `Exam Plan` flags; batched `Course`; `Student Course Marks`
  (course → attendance_status); `Exam Course Schedule` / `Exam Reexam Schedule` rows (paper, session,
  date, times, venue, hall, id range, invigilator) → student's room by ID range; `Re Exam Registration`
  (status Registered, **any payment_status**); per re-exam course a `Course` get_value when not batched.
- Gating: dates/rooms only when `timetable_published` / `reexam_timetable_published`; invigilator only when
  `timetable_show_invigilator` / `reexam_show_invigilator`.

### 5.3 Settings used
None (no `menu_*` entry exists for Exam Timetable at all).

---

## 6. Grades — `results.html` / `results.py`

### 6.1 Features
- Title "Grades"; `portal_error` banner "Could not load your grades".
- **Student strip**: photo (fallback icon), name, meta (programme | current academic term | department |
  Batch), Registration No., Academic Year.
- Empty state "No Grades Published Yet".
- **Summary tiles**: Grades Published (number of published plans), Courses Passed, Courses Failed
  (+ "N pending").
- **Assessments** row: one card per published plan (click = filter the grid to that plan): term, exam name,
  "Published <date>", status chip (Has fail / Pending / All clear), **SGPA** (only when `show_sgpa`), **Term %**,
  **Cumul. %** (or course count), footer "N passed · M pending".
- **Academic Performance Trend** chart (Chart.js 4.4.2 from jsDelivr), only with ≥2 points: SGPA when ≥2
  SGPA points, else Term %.
- **Course Grades** toolbar: search (name/code/exam), Assessment select, Status select (Pass/Fail/Pending),
  "x / y courses" count, Reset, Card ⇄ List view (persisted in localStorage).
- **Card view**: code, name, status pill, Mfa chip, exam chip, term chip; Grade (with superscript marker:
  `Mfa`, `R`/`RR` arrear, `I` improved) and Total Marks (only if `show_total_marks`; "—" when Absent);
  strip: enrollment status, Re-exam grade, Improvement grade, "Improvement: Not eligible (CGPA)", remark;
  actions **View Marks**, **Improvement Exam** button (state paid / registered / retry / full / open).
- **List view**: same data as a table.
- **View Marks dialog** (focus-trapped modal, from a `<template>` per course): two-row header —
  component groups (Exam Component name) / component labels with "Max N"; regular components, Total Marks
  (if allowed), Grade, Enrollment, MFA, re-exam components + Re-Exam Grade, Improvement Marks/Grade
  (when an Improvement setting exists or improvement marks exist), Updated Final Marks/Grade; "Absent" in
  every mark cell when attendance_status = Absent; remark.
- **Improvement Exam modal** (built in JS): states paid (Download Receipt link), registered (pay at counter),
  retry (fee, last date, Retry Payment), open (fee or Free, last date, note, Register & Pay / Register Now).
  Razorpay checkout (lazy-loaded `checkout.razorpay.com/v1/checkout.js`) or Easebuzz redirect via
  `SlcmGateway` (defined in `_base`/shared JS).

### 6.2 Endpoints (all via `spCall` → `frappe.call` POST, or GET link)

| Action | Method | File:line | HTTP | Checks |
|---|---|---|---|---|
| Register & Pay (fee > 0) | `slcm.api.student_payment.create_improvement_exam_payment_order(exam_plan, course)` | api/student_payment.py:1918 | GET/POST | `_require_student`; `check_improvement_cgpa_eligibility` (published CGPA < limit); Improvement Exam Course Setting exists; `deadline_to` not passed; not already Paid/Refunded; registration limit; Course Schema Assignment exists; creates/reuses `Improvement Exam Registration` (`ignore_permissions`, commit ×2) and sets `Payment Initiated`; Razorpay order or Easebuzz checkout. **No check that the student has a marks row / took this course in this plan; `deadline_from` not checked.** |
| Register Now (free) | `slcm.api.student_portal.initiate_improvement_exam_registration(exam_plan, course)` | api/student_portal.py:1903 | **GET/POST** | not Guest; own student; CGPA gate; setting exists; `deadline_to`; existing → returns it; limit; schema exists; `save(ignore_permissions)` + `frappe.db.commit()`. **Same missing course-ownership and `deadline_from` checks.** Returns a fee message even for a free course with fee 0 → message "" |
| Razorpay success | `slcm.api.student_payment.confirm_improvement_exam_payment(...)` | api/student_payment.py:2025 | GET/POST | `_require_student`; `_get_owned_improvement_registration` (IDOR guard, :1851); HMAC signature; `verify_order` (order belongs to this student/registration, amount ≥ fee); payment log; sets Paid; commit |
| Modal dismissed | `slcm.api.student_payment.cancel_improvement_exam_payment(registration_name)` | api/student_payment.py:2157 | GET/POST | owned registration; only from `Payment Initiated`; commit |
| payment.failed | `slcm.api.student_payment.mark_exam_payment_failed(registration_name, kind, …)` | api/student_payment.py:1794 | GET/POST | `_require_student`; owned registration; only from `Payment Initiated`; records failure; commit |
| Download Receipt (link) | `slcm.api.student_portal.download_improvement_exam_receipt(registration_name)` | api/student_portal.py:777 | GET | not Guest; own registration; Paid/Captured only; print format from Student Portal Settings `improvement_exam_receipt_print_format` |
| (server-side in get_context) | `slcm.api.student_portal.improvement_cgpa_limit()` | api/student_portal.py:1876 | whitelisted, no checks (returns a single number — harmless) | |

### 6.3 Data (`get_context`)
- Gate: **only** `Student Result Publish` rows with `is_published = 1` for the student (term_gpa,
  term_percentage, cumulative_gpa, cumulative_percentage, published_on).
- Per published plan: `Exam Plan` (exam_name, term, status); `Publish Result Setting` doc (show_total_marks,
  show_sgpa, hide_sgpa_for_failed, publish_components); `Student Course Marks` (no status filter): total,
  grade, moderated_grade, updated_final_marks/grade, re_exam_grade, improvement_*, enrollment_status,
  attendance_status, mfa, fairness_status, remark, consider_for_sgpa.
- **Per course** (~12-15 queries each): Course get_value; `_get_component_groups` (Course Schema Assignment,
  Schema Assessment Config SQL, Schema Reexam Config SQL, Student Marks Entry); `_is_failing_grade`
  (Course Schema Assignment + Grading Schema Component `failed=1`, else heuristic {F, FF, FAIL, AB, I, W, U, E});
  `_get_attendance_fallback` (2 queries); `_get_enrollment_fallback`; `grade_markers` (R/RR);
  Improvement Exam Course Setting (get_value + get_doc); Improvement Exam Registration; registration
  COUNT SQL.
- Display rules: grade = updated > moderated > raw; total = updated_final_marks > total_marks > sum of
  effective regular components; Pass/Fail from the grading schema; SGPA/Term % hidden when
  `show_sgpa and hide_sgpa_for_failed and has_any_fail`; improvement button when a setting exists and published
  CGPA < `Examination Settings.max_cgpa_for_improvement` (0 = no limit).
- Nav extras: `academic_year` (Student Master), `academic_term` (`academic_term.get_current_term`).

### 6.4 Settings used
- Student Portal Settings: `improvement_exam_receipt_print_format` (receipt), grade colour tokens via `_base`
  (`grade_*_color`; `grade_*_label` fields are **not used** — labels are hardcoded), `enable_improvement_exam_menu`
  / `enable_counter_payment_improvement` are **not read** by this page (counter path decided by fee = 0 only).
- Publish Result Setting (per plan): `show_total_marks`, `show_sgpa`, `hide_sgpa_for_failed`,
  `publish_components`. **Not read anywhere**: `show_egradesheet`, `no_publish_unpaid`,
  `no_publish_no_feedback` (only saved by `page/result_settings/result_settings.py:76-112`).
- Examination Settings: `max_cgpa_for_improvement`.

### 6.5 Parent Portal reuse
`slcm/parent_portal/results.py:get_context(context, ward)` is a cleaned-up copy: batched Course and Improvement
setting lookups, fixed `consider_for_sgpa()` (:213), attendance fallback with settings thresholds,
`load_error` flag instead of silent empty state, chart = Term % only. It **lacks** the student-only
improvement fields (fee, deadline, registration state, limit, CGPA eligibility). Rebuild plan: extract one
`build_published_results(student, *, with_improvement)` used by both portals (and keep the parent wrapper),
then fix the shared bugs below once (both copies share `_get_component_groups`, the broken fallbacks and the
raw-marks display).

---

## 7. Bugs and gaps

### Serious

| # | Area | Problem | Where / scenario |
|---|---|---|---|
| S1 | Security | **Reflected XSS on Timetable.** `?course=` is copied raw into `context.selected_course` / `cal_course` and printed unescaped (Jinja autoescape is off — `frappe/utils/jinja.py:66` creates the env without autoescape) inside `value="…"` and `data-course="…"`. A link like `/student-portal/timetable?course="><img src=x onerror=…>` runs script in a signed-in student's session (CSRF token is on the page, so it can call any student API, e.g. start payments or sync calendars). Verified by code reading only. **Fixed by the rebuild.** | timetable.py:40,45,51 → timetable.html:198, _calendar.html:194 |
| S2 | Security / data | **Any student can mark themselves Present for any Office Hours session.** `register_office_hours_attendance` only checks that the caller is a student and the session is "Scheduled"; it never checks the student is in that OH group or class, and inserts `Student Attendance` (Present, source Manual, `ignore_permissions`, commit). Accepts GET. No UI calls it any more, but it is whitelisted and live. | api/student_portal.py:350-440 |
| S3 | Security / data | **Improvement-exam registration for a course the student never took.** Both `initiate_improvement_exam_registration` and `create_improvement_exam_payment_order` only require a published CGPA for the plan and an Improvement Exam Course Setting for (plan, course); they never check the student has a `Student Course Marks` row (or passed the course) in that plan. A student can register (free path: instantly, with commit) for any course in the plan, consuming `registration_limit` seats. `deadline_from` is never checked either (registration before the window opens). | api/student_portal.py:1903-1965; api/student_payment.py:1918-2022 |
| S4 | Gating | **"Do not publish to unpaid students" / "…without feedback" are ignored.** `Publish Result Setting.no_publish_unpaid` and `no_publish_no_feedback` are saved by the Result Settings page but no code reads them; the Grades page (and Parent Portal, Assessment Schedule "Grades Published") shows every result whose `Student Result Publish.is_published = 1`. A student with unpaid fees sees grades the office meant to withhold. (Same for `show_egradesheet`.) | results.py:37-47; parent_portal/results.py:32; page/result_settings/result_settings.py:76-112 |
| S5 | Wrong data | **Marks dialog shows raw marks, not the marks that count.** `_get_component_groups` computes `effective_marks` (moderated → revaluation → raw) but the template prints `comp.marks` (raw). After revaluation or moderation the student sees the old component marks next to a grade/total computed from the new ones. A missing entry also shows **0** instead of blank. Same code in the Parent Portal. | results.py:452-465 → results.html marks `<template>` (`comp.marks`); parent_portal/results.py:250+ |

### Medium

- **Unescaped record data everywhere** (autoescape off): course/class names, faculty, venue, term, exam
  names, assessment labels/remarks, holiday names in templates; `next_exam_course` in a `title=""`
  attribute (exam-schedule.html:805). Staff-entered values with `<`/`"` break the markup or inject script.
  **Fixed by the rebuild** (no `v-html`).
- **Attendance calendar JSON can break out of its `<script>`**: `json.dumps` does not escape `</script>`;
  a course name or holiday description containing it ends the script block (attendance.py:422 →
  attendance.html:425). **Fixed by the rebuild** (JSON over the API).
- **"Below X%" KPI and alert count `< 75` hardcoded** while the label shows the settings threshold; also
  ignores each course's `minimum_required_percentage` that the boxes use. With threshold 80 the tile says
  "Below 80%: 0" while boxes show courses at 78% as low. (attendance.py:154 vs attendance.html:318-327.)
- **Courses with no classes held yet show 0% "Critical" and "Not eligible for exam"** and count as below
  threshold (`attendance_percentage` is 0 when nothing is conducted; calculator sets eligible 0). The parent
  version treats this as "no data". (attendance.py:118-133, utils/attendance_calculator.py:110-113.)
- **Attendance calendar only has prev/current/next month**; earlier months look empty (no "no data"
  hint). Parent `get_month` already fixes it.
- **Cancelled / swapped sessions shown as upcoming**: Courses "Next Session"/"Upcoming sessions" and the
  student calendar don't filter `Time Table.session_status in (Cancelled, Swapped)`; `docstatus < 2` in
  `get_student_calendar` is meaningless (Time Table is not submittable). (courses.py:312-334;
  api/student_portal.py:2603-2613.)
- **Write endpoints accept GET** (no `methods=["POST"]`) and commit: `submit_condonation_application`,
  `register_office_hours_attendance`, `initiate_improvement_exam_registration`, `sync_student_calendar`,
  all `student_payment` improvement methods. Frappe rolls back GET-request DB writes only partly (these
  call `frappe.db.commit()` explicitly), and `sync_student_calendar` performs external Google API calls that
  cannot be rolled back — a cross-site `<img src>` can trigger invites for a signed-in student.
- **`sync_student_calendar` runs every upcoming session's Google sync in the request** (no limit, one
  Google API call + Event save per session) → request timeouts for a full term; should be `frappe.enqueue`.
  It also creates a global `Contact` per email. (google_calendar_sync.py:171-245.)
- **`submit_condonation_application` doesn't verify the class belongs to the student** — a student can file
  condonation against any class (lands in that faculty's queue); `throw(str(e))` shows raw DB errors.
  (api/student_portal.py:133-218.) Dead from the UI but whitelisted.
- **Exam Timetable and Assessment Schedule disagree on "Detained"**: Exam Timetable reads only
  `Student Course Marks.attendance_status` (exam_timetable.py:77-81,143), Assessment Schedule falls back to
  Attendance Summary (exam_schedule.py:346-367). A student detained by the summary sees "Scheduled" on the
  timetable and "Detained" on the schedule.
- **Exam Timetable lists re-exams that aren't paid**: `Re Exam Registration` filter is `status=Registered`
  only, so Payment Initiated / Cancelled / Failed registrations still show a re-exam paper (and are counted
  in `reexam_requests`). (exam_timetable.py:89-97.) Confirm the business rule (counter payment).
- **Grades: Term % stays visible when SGPA is hidden for failures** — `hide_sgpa_for_failed` only applies
  when `show_sgpa` is on, and only blanks Term GPA/%; Cumulative % is always shown. If the intent is
  "hide aggregates for students with a fail", it leaks. (results.py:223-225.)
- **Grades fallbacks are dead code that silently return ""**: `_get_attendance_fallback` reads
  `Attendance Summary.student_status` and `.exam_plan` (neither field exists → exception swallowed);
  `_get_enrollment_fallback` reads `Student Enrollment.course` / `.enrollment_status` (don't exist).
  Parent copy reads `Student Enrollment Course.student` / `.enrollment_status` (don't exist) — also dead.
  Empty marks-row statuses therefore show "Enrollment —" / no Absent handling. (results.py:280-338;
  parent_portal/results.py:323-349.)
- **Grades failing-grade heuristic** (no grading schema): treats `I`, `W`, `E` as fail and anything else as
  pass, so a course without a schema can show a wrong Pass/Fail. (results.py:374.)
- **Student Portal Settings menu toggles do nothing** (`menu_courses`, `menu_attendance`, `menu_timetable`,
  `menu_exam_schedule`, `menu_results`, `enable_improvement_exam_menu`): links always shown, pages always
  reachable. In the SPA enforce them server-side (API refuses) and in the router.
- **Errors render as empty states** on Attendance, Timetable, Assessment Schedule, Exam Timetable (no
  `portal_error` banner) — a crash reads as "No attendance records yet". Use a `load_error` flag like the
  Parent Portal.
- **N+1 / whole-table queries**: Courses loads every Course and Faculty row and runs 2 Time Table queries per
  course (the recurring query has no date floor); Attendance one `Classes` get_value per summary; Assessment
  Schedule per plan + per course (Course, Exam Plan term again, Attendance Summary, registration_id);
  Grades ~12-15 queries per course. Parent builders already batch most of these.
- **Improvement registration limit race**: COUNT then insert, no lock — two students can take the last
  seat. (api/student_portal.py:1938-1945; student_payment.py:1972-1979.)
- **Flatpickr loaded unpinned from jsDelivr** (`cdn.jsdelivr.net/npm/flatpickr`, attendance.html:8-9) for
  date inputs that no longer exist; Chart.js pinned 4.4.2 (results.html:917). Third-party script on an
  authenticated page. Removed by the rebuild.

### Minor

- Attendance hours shown as `attended_classes|int / total_class_hours|int` — truncates 7.5h to 7; and
  `attended_classes` is credited hours (incl. OH/condonation credits), labelled "attended".
- Attendance "Ongoing Courses" counts every summary of every term (not just ongoing).
- Calendar day dots and day-summary counts ignore Late / Excused / OD statuses (no dot, not counted).
- Day modal "Breakdown" only counts Present/Absent.
- Assessment Schedule fake pagination footer and dead `.row-count-display` update in `filterExamTable`.
- Assessment Schedule `plan.academic_year` referenced but never set; course code display `split('-')[0]`
  may cut legitimate codes with hyphens (also Exam Timetable `_row`).
- `_assessment_entry` "Due Soon" uses `(first - now).days < 3` (whole days) — 2 days 23 h = "Due Soon",
  3 days 1 h = "Upcoming/Open".
- `consider_for_sgpa = int(m.consider_for_sgpa or 1)` turns an explicit 0 into 1 (results.py:171) — not
  rendered today; the Parent Portal already fixed it (`consider_for_sgpa()`).
- Grades: Absent courses still counted in Passed/Failed tiles while their grade shows "—".
- Grades improvement button still shown after `deadline_to` passed (server rejects on click).
- `get_student_calendar` / `get_condonation_reasons` lack type hints; `get_condonation_reasons` is open to any
  logged-in user (harmless list).
- Courses: when a section has no class (synthetic enrolment) the Time Table fallback filters by course only,
  so another section's sessions can show as the student's next session (courses.py:307-327).
- Courses attendance colours hardcode 75/60 instead of settings (not rendered today).
- `register_office_hours_attendance` has a duplicated `@frappe.whitelist()` decorator (:350-351).
- Six copies of `_get_student_name` / nav helpers across the pages (drift risk).
- Timetable sync toast and Grades improvement messages put server text into `innerHTML`
  (`spToast`, `_spImprovShowMsg`) — server messages could carry markup.
- Hardcoded role names in `_base.html:527-529` (`slcm_student`, `Student`) for the not-a-student gate
  (DocPerm-based `require_student()` in the rebuild).

---

## 8. Dead code / duplicate files

| Item | Status |
|---|---|
| `www/student-portal/exam-schedule.py` | **Byte-identical duplicate** of `exam_schedule.py` (diff empty). Never loaded (Frappe loads `exam_schedule.py`; a hyphenated module is not importable). Delete. |
| `timetable.py:54-311` | Entire week/month/day grid builder, Time Table fetch, recurring expansion, faculty lookup, overlap clustering, `color_map`, counts — unused since the page renders `_calendar.html` (only `all_courses`, `selected_course`, `cal_*`, emails are used). Includes the buggy `_build_days` (Mon–Sat labels on a Sunday-start week). |
| `courses.py` | `all_terms`, `active_term_label`, `active_enrollment`, per-course attendance fields, `status` — computed, not rendered. |
| `attendance.py` | `condonation_reasons`, `student_cos`, `condonation_applications`, `recent_attendance`, `avg_attendance`, `courses_eligible`, `allow_condonation`, `min_condonation_pct`, `can_apply_condonation` — computed, not rendered (condonation UI removed). |
| `attendance.html` | Flatpickr include + `#cond-from-date/#cond-to-date` init, `SP_CSRF`, `spCall`, `spUploadFile` (public upload), `spBindFileInput('cond-proof', …)`, `spShowAlert`/`spHideAlert`, empty "Office Hours Registration" block — all leftovers of the removed condonation/OH-registration UI. |
| `exam_schedule.py` | exam_date / venue / exam_time / invigilator / hall_ticket_status / marks_status per course, `total_exams`, `total_courses`, `eligible_courses`, `results_published`, `reexam_requests` — not rendered (Exam Timetable owns dates). |
| `results.py` | `fairness_status`, `consider_for_sgpa`, `improvement_limit` — not rendered; `_get_attendance_fallback` / `_get_enrollment_fallback` always fail (non-existent fields). |
| Whitelisted, no caller | `get_condonation_reasons`, `submit_condonation_application`, `register_office_hours_attendance` (api/student_portal.py). Decide: re-add condonation to the Vue Attendance page with a class-ownership check, or remove. Remove `register_office_hours_attendance` (OH attendance is faculty-marked via Student Groups now). |
| Heads-up, out of this scope | `re-exam.py` (13 409 B, newer) **differs** from `re_exam.py` (8 057 B) — Frappe runs `re_exam.py`, so edits made in `re-exam.py` never take effect. Also routable leftovers: `fees_clean.html`, `fees_rebuild.html`, `student_portal_base.html(.py)`. |

---

## 9. What the Vue rebuild needs (API surface for these pages)

All under a new `slcm/api/student_portal_*` (or `slcm/student_portal/`) module, `@frappe.whitelist(methods=[...])`,
typed params, one `require_student(write=False)` gate (role via DocPerm + linked Student Master, settings menu
toggle check), reading only the caller's own records:

| Page | GET endpoints | POST endpoints |
|---|---|---|
| Courses | `courses()` — sections per (AY, year), course cards incl. attendance %, next 3 sessions (exclude Cancelled/Swapped) | — |
| Attendance | `attendance_summary()` (reuse parent builder + OH/CP groups), `attendance_month(month)` (reuse `parent_portal.attendance.get_month`) | `submit_condonation(...)` only if the feature returns — must verify class ∈ `_student_class_names` |
| Timetable | `calendar(start, end, class_name)` (existing `get_student_calendar`, add session_status filter), `my_classes()` | `sync_calendar(email)` → enqueue |
| Assessment Schedule | `assessment_schedule()` (exam_schedule builder, batched) | — |
| Exam Timetable | `exam_timetable()` (exam_timetable builder; one Detained rule; paid re-exams only) | — |
| Grades | `grades()` (shared builder with parent, effective marks, enforce publish settings) | existing improvement payment endpoints, switched to POST, with a "took this course in this plan" check and `deadline_from` |

Tests to add (per CLAUDE.md): timetable XSS param ignored/escaped; OH self-attendance endpoint removed or
refuses non-members; improvement registration refused for a course without a marks row; publish settings
gating; effective-marks display; calendar excludes cancelled sessions; restricted vs full-access user and a
direct API call for each endpoint.
