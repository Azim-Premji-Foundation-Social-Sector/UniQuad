# Student Portal — audit D: student services pages (2026-12-07)

Read-only audit of the server-rendered student services pages in `slcm/www/student-portal/`, before the
Vue 3 + frappe-ui rebuild. Severity: **S** serious · **M** medium · **m** minor. Paths are relative to
`apps/slcm/slcm/` unless they start with `spec/` or `frontend/`. Line numbers are as of 2026-12-07.

Pages: Enrolment · Hostel · Placement · Documents · Grade Appeal · Leave Request · Venue Booking.

## 0. Things every page shares

- **Template:** every page extends `www/student-portal/_base.html` (theme from Student Portal Settings, nav,
  student-role gate at `_base.html:526-536`, `spCall()` helper at `_base.html:1301`, CSRF token
  `window._sp_csrf`). `spCall` uses `frappe.call` when present, otherwise a POST `fetch` with the token.
- **Guest:** `get_context` sets `is_guest` and returns; `_base.html` renders the login prompt. Non-students
  (no `slcm_student`/`Student` role and no Student Master with `user`) get the "not a student" block.
- **Student lookup:** each `.py` has its own copy of `_get_student_name()` (Student Master by `user`, then
  `email`, then `official_email_id`; first match). Same logic as `security/student_scope.own_students()` and
  `api/student_portal._get_student()`. `leave_request.py:90-105` and `venue_booking.py:132-146` also write
  `Student Master.user` when it is empty (see M1).
- **Nav header context:** each `.py` has its own `_set_student_nav()` / `_set_nav_defaults()` (name, reg no,
  photo, initial, programme via `utils/exam_schedule.get_student_programme`, department, batch).
- **Error handling:** every `get_context` wraps its work in `try/except Exception`, logs, sets
  `portal_error = str(e)` and swaps in the nav defaults. Placement, Leave Request and Venue Booking print
  `{{ portal_error }}` raw; Enrolment, Hostel, Grade Appeal print a generic text; Documents prints nothing.
- **Jinja autoescape is off** here: every `{{ x }}` below is unescaped unless it has `| e`.
- **Reads** use `frappe.get_all(..., ignore_permissions=True)` / `frappe.db.*` filtered by the resolved
  student; that is the only ownership guard.
- **Writes** (all whitelisted, none with `methods=[...]` or type hints) insert with
  `ignore_permissions=True` and call `frappe.db.commit()` themselves (see S4).

### Nav and Student Portal Settings for these pages

| Page | Route | In sidebar? (`_base.html`) | Settings toggle | Toggle enforced? |
|---|---|---|---|---|
| Enrolment | `/student-portal/enrollment` | commented out (`:735-737`) | `menu_enrollment` | no |
| Hostel | `/student-portal/hostel` | yes, Helpdesk/Services (`:830`) | none | — |
| Placement | `/student-portal/placement` | commented out (`:766-770`, inside an HTML comment) | `menu_placement` | no |
| Documents | `/student-portal/documents` | commented out (`:824-826`) | `menu_documents`, `show_uploaded_documents` | only `show_uploaded_documents` hides the list |
| Grade Appeal | `/student-portal/grade-appeal` | commented out (`:790-794`, "hidden per request") | `menu_grade_appeal` | no |
| Leave Request | `/student-portal/leave-request` | commented out (`:833-835`) | none | — |
| Venue Booking | `/student-portal/venue-booking` | yes (`:839`) | `menu_venue_booking` | no |

All seven routes answer by URL whatever the nav or settings say, and their endpoints are callable directly.
Other settings read on these pages: theme/branding/layout via `_base.html` only; `show_uploaded_documents`
(Documents). Attendance thresholds `att_good_threshold` (75) / `att_warn_threshold` (60) and labels exist but
Enrolment hard-codes 75 % (m). Examination Settings `appeal_window_days`, `revaluation_fee_per_paper` are used
by Grade Appeal (not Student Portal Settings).

---

## 1. Enrolment — `enrollment.html` (398 lines) / `enrollment.py` (294)

### Features (parity checklist)
1. Header "My Enrolment" + sub-title. Warning when no Student Master; generic warning on load error.
2. **Active enrolment hero** (first enrolment with status `Enrolled`): programme name (programme from
   `get_student_programme`, else enrolment program), chips Year N / academic year / enrolment ID, status pill,
   "Enrolled d MMM yyyy", facts list (Registration No., Department, Batch, Faculty Adviser name or
   "Not assigned"), **credit split bar** Core / Elective / Other with legend and total. Without an active
   enrolment: "No active enrolment found" warning.
3. **4 stat cards** (only with active enrolment): Current Courses (+ "N dropped"), Total Credits, Core Credits,
   Elective Credits.
4. **Enrolled Courses grid** (current academic year rows of the active enrolment, non-Dropped; Core first, then
   name): code, name, type chip, credits, term chip, faculty (class faculty, else row faculty, else
   "Faculty not assigned"), attendance % with bar and 75 % tick ("Not recorded yet" when no Attendance
   Summary), eligibility pill (Exam eligible / Not eligible / Eligibility pending), link "Details ›" to
   `/student-portal/attendance`. Empty state "No Courses Yet".
5. **Dropped Courses** list (strike-through name, code · type · credits, "Dropped" pill).
6. **Enrolment History** timeline (only if more than one entry): one `<details>` per (enrolment, academic
   year, year no) from the Academic Log, newest first; dot Current/Upcoming; title "Year N · AY"; meta
   enrolment ID · course count · credits · enrolled date; status pill (year status: Ongoing / Completed /
   last log status / Upcoming); expand → table Course (name+code) / Type / Credits / Grade / Status
   (Dropped rows struck through), faculty adviser line.
- No filters, no actions, no forms, no uploads, no JS.

### Data (`get_context`)
- `Student Enrollment` (student) → name, batch, program, status, faculty_advisor, enrollment_date, creation
  (`enrollment.py:32-39`); `get_current_logs()` (`slcm/doctype/student_enrollment/student_enrollment.py:340`)
  for academic_year / year_no.
- `Student Enrollment Course` child rows of all enrolments (`:62-69`) → course, class_name, course_type,
  credits, status, grade, academic_year, year_no; `Classes` (course_name, course, credit) for rows with only a
  class; `Course` (course_name, course_code, credit_value); `Faculty` names for advisers.
- `get_log(e.name)` per enrolment (`:129`) for history years.
- Active enrolment: child rows again filtered to current AY (`:174-183`); `Classes` (course_name, faculty,
  faculty_name, credit, academic_term); `Faculty`; **`Attendance Summary` per course row** (`:220-225`:
  attendance_percentage, eligible_for_exam).
- Context: `active_enrollment`, `enrollments` (history), `active_courses`, `dropped_courses`,
  `total_credits`, `core_credits`, `elective_credits`, nav fields.
- Endpoints: none. Writes: none.

### Bugs and gaps
- **M** N+1: one `Attendance Summary` query per course row (`enrollment.py:220`) and one `get_log` per
  enrolment (`:129`). Bulk-fetch.
- **m** Attendance threshold 75 % hard-coded (`enrollment.html:267,292,295,297,299`) instead of
  `att_good_threshold`; eligibility itself comes from `Attendance Summary.eligible_for_exam`, so the bar colour
  and the pill can disagree.
- **m** `status_cls` gives the same colours to ok / done / bad (`enrollment.html:32-34`); status is only
  readable from the text.
- **m** Unescaped staff data: programme, course names, faculty names, term, enrolment status
  (`enrollment.html:183-202, 274-284, 334-335, 356-390`).
- **m** Only the first `Enrolled` enrolment is "active"; a student with two (e.g. dual programme) sees one.

### Dead code
- `_set_nav_defaults` duplicate; page itself unreachable from nav (commented out).

---

## 2. Hostel — `hostel.html` (363) / `hostel.py` (299)

### Features
1. Header "Hostel". Generic warning on load error.
2. Not a resident (`is_hosteller` false): empty state "No Hostel Allocation … contact the Hostel Office".
3. **Accommodation hero**: hostel name (Hostel.hostel_name, else profile hostel), chips hostel code / type /
   block, "Active Resident" pill, "Resident for <tenure>", "Allocation ends in N days" when ≤ 30 days.
   Facts: Room (+ floor), Bed (or "Not assigned yet"), Key No. (+ handed over / not collected, or
   "Not issued"), Allotted Since (+ allocation status), Allocation Until (or "Ongoing").
4. **Hall Leader card**: avatar initial, name, "Hall Leader · hostel", `tel:` and `mailto:` links; fallbacks.
5. **Warden card**: first Active `Hostel Warden` row; same layout; fallbacks.
6. **Remarks** info box (allocation remarks).
7. **Complaints** list (only when the student has any; last 20): type, description (160 chars), ID · date,
   severity pill, status pill, resolution text; header "N open".
- No forms, buttons, uploads or JS. **No way to raise a complaint or hostel leave from the page.**

### Data (`get_context`)
- `Student Hostel Profile` (student) → current_hostel/room/bed, status. `is_hosteller` = Student Master
  `is_hosteller` or profile status Active.
- Hostel/room/bed resolved from the profile, else Student Master `hostel`, `hostel_room`, `hostel_bed`.
- `Hostel` (name, code, type, total_rooms, total_capacity, hall_leader_name/contact/email); `Hostel Warden`
  child (first Active, no order); Student Master `hostel_block`, `key_number`.
- `Hostel Room` (room_number, floor, room_type, capacity, occupied) + two resident queries
  (`hostel.py:83-99`) to compute occupancy.
- `Hostel Bed` (bed_no).
- `Hostel Allocation` (student, is_active=1) → from/to date, agreement_signed, keys_handed_over, status,
  remarks; fallback to Student Master residence fields (allocation_date, allocation_end_date,
  residence_agreement_signed, keys_handed_over, hostel_status, hostel_remarks).
- Tenure, days_to_end, move-in checklist (4 steps), `Hostel Complaint` (20), `Hostel Leave Request` (20),
  `Hostel Fine` (20) + unpaid totals.
- Endpoints the page calls: **none**.
- Whitelisted in the file but not called: `submit_complaint` (`hostel.py:228-244`) and
  `submit_leave_request` (`:247-266`) — insert `Hostel Complaint` / `Hostel Leave Request` with
  `ignore_permissions=True` + `frappe.db.commit()`.

### Bugs and gaps
- **M** Two live whitelisted writes with no UI (`hostel.py:228-266`): any GET (no CSRF) creates complaints or
  hostel leave requests for the signed-in student and commits; no argument validation beyond the DocType,
  `from_date > to_date` compares strings, no past-date / overlap / length checks, untranslated messages.
  Hostel Complaint and Hostel Leave Request grant only System Manager, so no hostel staff sees what lands.
  Decide in the rebuild: remove, or rebuild as real features with hostel-role permissions.
- **m** Unescaped: complaint description (student-typed, via the dead endpoint), resolution_details,
  allocation remarks, hostel/warden/hall-leader names, room/bed/key (`hostel.html:210-354`).
- **m** Warden = first Active row without `order_by` (`hostel.py:62-67`): random warden when several.
- **m** "Active Resident" pill is shown whenever `is_hosteller` is true, even with no allocation and
  hostel_status e.g. "Vacated".
- **m** Fines are shown on the Fees page (`slcm/fee/portal_charges.py`); the hostel page computes them and
  throws them away.

### Dead code
- `submit_complaint`, `submit_leave_request` (no caller anywhere).
- Context never rendered: `checklist`, `checklist_done` (`_steps` set at `hostel.html:201`, unused),
  room `capacity`/`occupied` + both resident queries (`hostel.py:83-99`; `_cap`/`_occ` unused),
  `leave_requests`, `pending_leaves`, `fines`, `total_unpaid_fines`, `unpaid_fine_count`,
  `room_type`, `total_rooms`, `total_capacity`, `bed_info` beyond bed_no; matching CSS.

---

## 3. Placement — `placement.html` (460) / `placement.py` (183)

### Features (as designed; the page currently always errors — see S5)
1. Header "Placement Portal". Warning when no Student Master; raw `portal_error` banner.
2. **3 stat cards**: Open Opportunities (not past deadline), Applied, Shortlisted.
3. **Offer banner** (first `Placement Offer` of the student): role, compensation, offer_status.
4. **My Placement Profile**: CGPA, internships count, LinkedIn link, profile_status badge
   (Verified/Locked/other), "My Resume" link; empty state "Contact the Placement Cell".
5. **Open Opportunities** list (status Open, by deadline): type badge (Placement/Internship),
   "Deadline Passed" / "Applied" badges, company name, location, compensation, deadline, eligibility text
   (150 chars); button **Apply** (confirm dialog → `apply_for_opportunity`, then reload) / disabled Applied /
   Closed.
6. **My Applications** list: status badge, type, company, applied date, remarks (80 chars).
- No uploads; resume is not sent.

### Data
- `Student Placement Profile` (`get_doc` by student name; autoname = student).
- `Placement Opportunity` status Open (company, opportunity_type, compensation, location,
  application_start/end, eligibility_criteria); `SLCM Company.company_name` **per opportunity**.
- `Placement Application` (student) twice (applied set, my apps) + per app `Placement Opportunity` and
  `SLCM Company` lookups.
- `Placement Offer` (student) first row.
- Endpoint: `slcm.www.student-portal.placement.apply_for_opportunity(opportunity, resume_url="")`
  (`placement.py:120-150`), any HTTP method; checks student exists, not already applied, opportunity status
  Open; inserts `Placement Application` (`ignore_permissions=True`) + commit.
- `security/student_scope.py` scopes Student Placement Profile and Placement Application to the student's
  own rows for `/api/resource` and desk (has_permission + permission_query_conditions); the page itself does
  not rely on it (raw `get_all`).

### Bugs and gaps
- **S (broken)** `now()` is used but never imported (`placement.py:2` imports `nowdatetime`; calls at `:41`
  and `:144`). Every page load raises `NameError` → empty page with the raw message
  "name 'now' is not defined"; every Apply fails. Even with the import fixed, Apply fails: the insert never
  sets `resume_used`, which is mandatory (`placement_application.json`). Page is hidden from nav, so nobody
  noticed.
- **M** Students can edit their own `Student Placement Profile` through `/api/resource` (slcm_Student has
  read/write/create): `profile_status` → Verified, `cgpa`, `verified_by`, resume. Officer-only fields need
  permlevel or a controller guard. (S once placements go live.)
- **M** Business rules missing on the server: opportunity `applicable_batches` and eligibility are not
  checked, `application_start`/`application_end` are fetched but not enforced (only status Open), profile
  Verified/Locked not required, opportunities are not filtered to the student's batch.
- **M** `portal_error` shown raw (`placement.html:20-26`).
- **M** N+1: 1 query per opportunity, 2 per application (`placement.py:64-95`).
- **m** `href="{{ placement_profile.linkedin_url }}"` unescaped (`placement.html:174`): `javascript:` URL
  (student can set it via REST, see above). Other unescaped: company, location, eligibility, remarks, role.
- **m** `onclick="applyForOpp('{{ opp.name }}')"` (`placement.html:353`): opportunity name = company name
  (`format:{company}`); an apostrophe breaks the button.
- **m** Deadline check compares strings (`str(application_end) < now_str`); "already applied" check is racy
  (no unique index); `Placement Application.student` is Data, not a Link.

### Dead code
- `nowdatetime` import unused; `opp.status`, `application_start`, `placement_offer.opportunity`,
  `decision_date` fetched, unused.

---

## 4. Documents — `documents.html` (285) / `documents.py` (205)

### Features
1. Header "Document Downloads". Warning when no Student Master. **No error banner** (load error = blank).
2. **3 stat panels**: Documents Ready (`total_docs`), Transcripts (Interim + Final), ID Cards.
3. **Digital ID Card** card (latest `ID Card Generation`, card_type Student): status badge; three layouts:
   - Cancelled: greyed front image, cancellation reason, button "Contact Support" (→ support page).
   - Expired: image, name, reg no, expiry text, Issued / Expired On, "Request Renewal" (→ support page).
   - Other (Draft/Generated/Printed/Error): front image (else passport photo), name, reg no, Issued, Valid
     Until; buttons **Front** / **Back** (direct file URLs) and **Download PDF**
     (`download_student_record_pdf?doctype=ID Card Generation`).
   - None: "Your digital ID card has not been generated yet."
4. **Transcripts**: one row per Interim/Final `Student Transcript` ("Provisional Transcript" for Final):
   name, generated date, status badge, **Download** (`download_student_record_pdf?doctype=Student Transcript`).
5. *(commented out, `documents.html:207-232`)* Certificates: Registration Slip download, Enrolment Certificate
   (active enrolment PDF), Student Certificate rows.
6. **My Uploaded Documents** (when `show_uploaded_documents` and any exist): label + **Download**
   (`download_student_master_document?fieldname=…`) for 15 Student Master attach fields (Aadhaar, PAN,
   passport, PWD certificate, X/XII marksheets, UG certificate/transcripts, TC, entrance scoresheet, offer
   letter, PhD proposal, PoSH/anti-ragging, student/parent declarations).
- No uploads, no forms, no JS.

### Data
- Settings: `get_student_portal_settings()["show_uploaded_documents"]` (`documents.py:21-25`).
- `Student Transcript` (student) with fields filtered through `_existing_fields` (academic_year, pdf_file,
  template do not exist); split Interim / Final.
- `ID Card Generation` (student, card_type Student) by modified desc.
- `Student Certificate` — DocType does not exist → `[]`.
- Active `Student Enrollment` + `get_current_log`.
- Student Master attach fields from the meta.
- Endpoints (all GET links, `api/student_portal.py`):
  - `download_student_record_pdf(doctype, name)` `:1057-1092` — allow-list (Student Transcript,
    ID Card Generation, Student Enrollment), owner check `doc.student == own student`; PDF via
    `_generate_id_card_pdf` (blocks Cancelled/Expired) or `_generate_pdf` (runs as Administrator,
    `:1776`).
  - `download_student_master_document(fieldname)` `:1113-1157` — field allow-list, own Student Master;
    File lookup by URL + attached_to, **fallback by URL only**, else redirect to the stored URL.
  - `download_student_document(doc_type)` `:443-513` — only used in the commented-out section
    (registration_slip / application_form).
- Writes: none.

### Bugs and gaps
- **M** Revoked transcripts are listed and downloadable: neither the page nor `download_student_record_pdf`
  checks `Student Transcript.status` (Generated/Revoked). ID cards in Draft/Error also download (only
  Cancelled/Expired blocked). The PDF is rendered as Administrator, so the print format sees everything.
- **m** Transcript types Consolidated Marksheet / Duplicate / Digital are fetched and never shown.
- **m** `show_uploaded_documents` off only hides the list; the download endpoint still serves the files.
- **m** `download_student_master_document` falls back to any File with that URL and redirects to a raw stored
  URL (`api/student_portal.py:1140-1150`); fields are admin-set so low risk, but it can open-redirect.
- **m** Front/Back buttons link the raw image URL; if the files are private and the student lacks read on
  ID Card Generation (only System Manager has perms), the link 403s.
- **m** Load error shows an empty page (no `portal_error` banner).
- **m** `total_docs` counts the hidden enrolment record and certificates.
- **m** Unescaped: cancellation reason, image URLs in `src`/`href`, labels.

### Dead code
- Certificates section (commented, `documents.html:207-232`); `certificates`, `active_enrollment`,
  `get_current_log` call, `Student Certificate` branch (`documents.py:83-119`) feed only that section.
- `verification_url`, `modified` fetched, unused.

---

## 5. Grade Appeal — `grade-appeal.html` (459) / `grade_appeal.py` (258)

### Features
1. Header "Grade Appeal". Generic warning on load error.
2. **4 stat cards**: Total Appeals, In Progress (Submitted/Under Review), Resolved (+ "N rejected"),
   Open for Appeal (published results not fully blocked).
3. **How it works** 3-step strip (static text; "5–10 working days").
4. **Raise an Appeal** form (only when eligible results exist and at least one is open):
   - Radio list "Result to appeal": course code, name, current grade, exam name, marks (only when the exam's
     `Publish Result Setting.show_total_marks`), "Open: <types>" / "All appeal types in progress" (disabled).
   - Radio "Appeal type": Re-evaluation (hint includes the fee from Examination Settings), Marks Correction,
     Grade Change; types already open for the chosen course are disabled with "Already open for this course".
   - Textarea Reason (required, min 20 chars, maxlength 2000, live counter).
   - Textarea Supporting remarks (optional, maxlength 1000).
   - Inline message area; **Submit Appeal** → `submit_appeal`; success shows reference, reloads.
   - Empty states: "All your results are under appeal" / "No results open for appeal" (link to Grades).
5. **My Appeals** list (last 50) with filter chips All / In progress / Closed: course, code · exam · type ·
   grade (→ revised grade when Resolved), status pill, 3-step tracker (Submitted → Review → Resolved/Rejected),
   ID · submitted · closed dates, reason (180 chars), resolution box.
- No uploads.

### Data
- `Grade Appeal` (student, 50) + per-course `Course` and per-exam `Exam Plan.exam_name` (memoised).
- Eligible results: `Student Result Publish` (student, is_published=1) within `appeal_window_days` after
  `published_on`; `Student Course Marks` for those plans; skip rows with no grade or Absent.
- Settings: Examination Settings `revaluation_fee_per_paper`, `appeal_window_days`; Publish Result Setting
  `show_total_marks`.
- Endpoint: `slcm.www.student-portal.grade_appeal.submit_appeal(exam_plan, course, appeal_type, reason,
  supporting_remarks="")` (`grade_appeal.py:149-200`), any HTTP method. Checks: student exists, appeal type in
  list, reason ≥ 20 chars, result published for that plan, within window, marks row exists. Inserts
  `Grade Appeal` (`ignore_permissions=True`) + commit. Controller (`slcm/doctype/grade_appeal/grade_appeal.py`)
  rejects active duplicates, snapshots grade/marks, sets fee; `after_insert` raises a **Revaluation Fee
  Demand** for Re-evaluation.

### Bugs and gaps
- **S** Unpublished results leak, and the appeal rules can be skipped, through `/api/resource/Grade Appeal`.
  slcm_Student has **create** on Grade Appeal (`grade_appeal.json`), and `student_scope.has_permission` allows
  create for one's own student. A student POSTs `{student: <self>, exam_plan, course, appeal_type:
  "Grade Change", reason}` for an exam that is **not published**: the controller only checks that a Student
  Course Marks row exists (`grade_appeal.py:38-46`), then copies the grade and marks into `current_grade` /
  `current_marks` (`:48-61`), which the student reads back via REST or on this page. It also skips the appeal
  window, and the student can create it already `Resolved`/`Rejected` with their own resolution text
  (`resolved_by` = the student). Fix: move the publish/window/absent checks into the controller (or drop
  student create and keep the portal method), and block status/resolution fields for students.
- **S** (see S4) `submit_appeal` accepts GET and commits: a link can file a Re-evaluation appeal and raise a fee
  demand on the student.
- **m** Server does not skip Absent / no-grade rows (page does), and does not cap reason (2000) / remarks
  (1000) lengths.
- **m** Re-evaluation fee is raised immediately on submit; the only warning is the hint text.
- **m** Unescaped: student-typed reason (`grade-appeal.html:327`), resolution, course/exam names, grades.
- **m** Untranslated `frappe.throw` strings.

### Dead code
- Page unreachable from nav (`_base.html:790-794`, kept "for easy restore").

---

## 6. Leave Request — `leave-request.html` (363) / `leave_request.py` (129)

### Features
1. Header, raw `portal_error` banner, warning when no Student Master.
2. **4 stat cards**: Total, Pending, Approved, Rejected.
3. Success flash with reference and day count.
4. **Apply for Leave** form: info "reviewed by the Registrar's Office … at least 2 working days in advance";
   From Date*, To Date* (`type=date`, no min), live "N day(s) requested"; Reason* textarea; **Clear**,
   **Submit Request** → `submit_leave_request`, flash, reload after 2.5 s. Errors via `alert()`.
5. **My Leave History** (50) with tabs All / Pending / Approved / Rejected (client-side filter + counts): status
   badge, day count, from → to, Ref, submitted, reviewed date, reason (120 chars), status note, admin remarks.
- No uploads (no supporting document).

### Data
- `Student Leave Applications` (student, 50): from/to, total_leave_days, reason, status, submitted_on,
  admin_remarks, reviewed_on.
- Endpoint: `slcm.www.student-portal.leave_request.submit_leave_request(from_date, to_date, reason)`
  (`leave_request.py:59-88`), any HTTP method: student exists, dates present, to ≥ from; inserts
  (`ignore_permissions=True`) with status Pending + commit.
- Controller `slcm/doctype/student_leave_applications/student_leave_applications.py`: `before_insert` sets
  submitted_on/status only if empty; `on_update` for Approved/Rejected (when reviewed_on empty) sets
  reviewed_by/on and inserts a `Student Announcement` to the student (HTML with admin_remarks) + commit.

### Bugs and gaps
- **S** Students can approve their own leave. slcm_Student has **create** on Student Leave Applications and
  `student_scope` allows it for their own student. `POST /api/resource/Student Leave Applications`
  `{student: <self>, from_date, to_date, reason, status: "Approved"}` is stored as Approved, `on_update`
  stamps `reviewed_by` = the student and posts an "✅ Leave Request Approved" announcement. Fix: controller
  forces `Pending` on insert for non-reviewers and guards status/reviewed_* / admin_remarks.
- **M** `_get_student_name` writes `Student Master.user` when empty (`leave_request.py:96-103`); the write
  is committed by `submit_leave_request` (see M1).
- **M** `portal_error` shown raw (`leave-request.html:19-22`).
- **M** No server rules: past dates, overlapping/duplicate pending requests, max length; the "2 working days in
  advance" rule exists only as text. `total_leave_days` counts calendar days.
- **m** Approval announcement embeds `admin_remarks` raw in HTML (`student_leave_applications.py`).
- **m** Unescaped reason / admin remarks (`leave-request.html:192,231`).

### Dead code
- Page unreachable from nav (`_base.html:833-835`).

---

## 7. Venue Booking — `venue-booking.html` (1971) / `venue_booking.py` (169)

Template = ~450 lines of markup, ~535 lines of JS (`:453-988`), ~980 lines of CSS incl. dark mode.

### Features
1. Header "Venue Booking"; raw `portal_error` banner; warning when no Student Master.
2. *(commented out, `:34-86`)* 5 stat cards Total / Pending / Approved / Rejected / Cancelled.
3. Flash boxes: success with reference; error text (`textContent`, safe).
4. **New Venue Booking** form:
   - Venue Type* — hard-coded `<select>` of 10 types (`:114-126`), change → reload rooms.
   - Start* / End* — flatpickr (unpinned CDN, `:5`, `:463`), `minDate today`, default start = now, end =
     start + 30 min; changing start resets end; duration chip.
   - Expected Attendees* (number, min 1) — input → reload rooms.
   - Venue / Room* — loaded by `get_venue_query` (type, attendees, time); label "name (cap: N)", booked
     options disabled; capacity hint.
   - Event / Purpose* (text), Description (textarea, optional).
   - Attachment (optional; accept pdf/jpg/jpeg/png/doc/docx; text says max 10 MB but not checked here) —
     uploaded on submit to `/api/method/upload_file` with `is_private=0`.
   - **Clear Form**, **Submit Booking**: client checks → capacity modal (attendees > room capacity:
     Change Room / Proceed Anyway) → `check_room_availability` → conflict modal (Change / Proceed Anyway) →
     upload → `submit_venue_booking` → flash → reload to `#vb-history`.
5. **My Booking History** table (100 newest) with count badge and tabs All / Pending / Approved / Rejected /
   Cancelled (client-side filter, badge shows visible count): Ref, Event (+ description 80 chars, admin remark
   with icon), Venue Type, Room (+ capacity), Start/End (dd/MM/yyyy hh:mm a), Attendees, Status pill, Actions:
   view attachment (link), **upload/replace attachment** (shown for Pending Allotment and Allotted;
   hidden file input, 10 MB check, `upload_file` public → `update_venue_booking_attachment`), **Cancel**
   (Pending Allotment only; confirm modal → `cancel_venue_booking`). Empty / "no matching" states.
6. Three modals: capacity, conflict, cancel (backdrop click closes). Toast for attachment upload.

### Data
- `get_context`: raw SQL on `tabVenue Booking` LEFT JOIN Student Master (`venue_booking.py:50-70`): rows where
  `student` = own student OR `owner` = user OR the linked Student Master's user/email/official email = user;
  fields event, type, venue, capacity, start/end, status, reason, attachment, admin_remarks, attendees,
  swap fields. Then `Venue Swap Log` rows for those bookings (`:72-89`) → `swap_history`, `all_swap_logs`.
  Counts per status. `venue_types` = hard-coded `VENUE_TYPES`.
- Endpoints the JS calls:

| Call | Backend | Checks | Writes |
|---|---|---|---|
| `get_venue_query` | `slcm/doctype/venue_booking/venue_booking.py:263` | logged-in; active venues of the type, capacity ≥ attendees, **Venue Allowed Role** ∩ user roles (System Manager sees all), overlap with Pending Allotment/Allotted | none |
| `check_room_availability(room, start, end)` | `api/student_portal.py:1972-1990` | not Guest | none |
| `upload_file` (Frappe core) | `frappe.handler.upload_file` | Frappe's allowed extensions / max size | public `File`, not attached to a doc |
| `submit_venue_booking(...)` | `api/student_portal.py:2010-2046` | not Guest, own student, required fields | `Venue Booking` insert `ignore_permissions=True` + commit |
| `update_venue_booking_attachment(booking_name, attachment)` | `:2326-2346` | own (student or owner), status Pending Allotment | `db.set_value(attachment)` + commit |
| `cancel_venue_booking(booking_name)` | `:2349-2367` | own student, status Pending Allotment | `db.set_value(status=Cancelled)` + commit |

- Controller `VenueBooking.validate`: start not in past, end > start, recurrence fields, venue active +
  overlap with Pending Allotment/Allotted (row lock), `_protect_status_field` (new → Pending Allotment;
  non-admin cannot change status). `after_insert` emails admins.
- Perms: slcm_Student read/write/create on Venue Booking; `student_scope` limits to own rows;
  `slcm.permissions.venue_booking_query_conditions` for lists.
- Reference for the rebuild: Faculty Portal `slcm/faculty_portal/venue.py` (`my_bookings`, `cancel_booking`)
  and `create_venue_booking` in `api/faculty_portal.py:516-` (re-runs `get_venue_query` server-side so a direct
  call cannot book a venue the picker would not offer; attendees ≥ 1; description ≤ 500), UI in
  `frontend/src/faculty_portal/components/venue/` (BookingList, NewBookingDialog, BookingDialog).

### Bugs and gaps
- **S** Students can move an **Allotted** booking without re-approval through `/api/resource/Venue Booking`:
  write is granted, `student_scope` lets them edit their own row, and the controller only protects `status`
  (`venue_booking.py:34-52`). `PUT {venue: <another room>, start_datetime, end_datetime,
  expected_attendees}` keeps status Allotted. Fix: for non-admins, lock venue/time/attendees/type once not
  Pending Allotment (or drop student write and keep portal methods).
- **M** `submit_venue_booking` does not apply the picker's rules: any active venue can be requested
  (Venue Allowed Role ignored — Guest House, Staff Quarters, faculty-only rooms), venue_type need not match the
  venue, attendees optional/unchecked vs capacity, no length limits. Faculty Portal already fixed this.
- **M** `check_room_availability` filters `status IN ('Pending','Approved')` (`api/student_portal.py:1984`),
  which never match (`Pending Allotment` / `Allotted`), so the conflict modal never appears. It also returns
  other people's event names to any signed-in user, and the modal builds HTML from `event_name` with
  `innerHTML` (`venue-booking.html:691-704`): latent stored XSS across students once the status bug is fixed.
  The server already blocks overlaps on insert, so "Proceed anyway" can never succeed.
- **M** Attachments: uploaded **public** (`is_private=0`, `:651`, `:937`), never attached to the booking (orphan
  `File` rows), no server-side type/size check beyond Frappe defaults, new-booking form has no size check;
  `attachment` accepts any string (`submit_venue_booking`, `update_venue_booking_attachment`) and is rendered in
  `href="{{ bk.attachment }}"` unescaped (`:352`) — `javascript:` URL also reaches admins' desk view.
- **M** Whitelisted, no ownership: `get_swap_log(booking_name)` (`api/student_portal.py:2147-2159`, any
  booking's swap history to any user), `venue_booking.get_venue_bookings` (`venue_booking.py:673-698`, every
  booking with requester names, `ignore_permissions`). Not called by this page.
- **M** `portal_error` shown raw (`venue-booking.html:26-30`); `_get_student_name` writes
  `Student Master.user` (`venue_booking.py:139-145`, see M1).
- **m** Default start = now (`:473`) → "Start Date & Time cannot be in the past" on submit unless changed.
- **m** Upload button shown for Allotted (`:357`) but the server refuses (Pending Allotment only).
- **m** Capacity modal unreachable: the picker already hides rooms smaller than attendees.
- **m** Venue types hard-coded twice (`venue_booking.py:7-10`, template `:114-126`) instead of `Venue Type`.
- **m** flatpickr from jsDelivr without a version (`:5`, `:463`).
- **m** `datetime-local` values are browser-local time sent as server time.
- **m** Cancel uses `db.set_value` (skips controller/notifications; requester gets no email).
- **m** Unescaped: event name, description, admin remarks, venue, type (`:274-345`).
- **m** History limited to 100 rows; counts computed from those rows only.

### Dead code
- Stat cards (commented `:34-86`) — counts still feed the tabs.
- Swap feature: `all_swap_logs`, `swap_history`, swap SQL (`venue_booking.py:72-110`), swap CSS
  (`.vb-action-swap*`, `.vb-swap-*`, `:1886-1907`), endpoints `request_venue_swap`,
  `cancel_venue_swap_request`, `get_swap_log`, `_notify_admin_swap_request` (no caller).
- `get_rooms_for_type` (`api/student_portal.py:1993`), `get_venue_query_old` (queries `tabRoom`) — no caller.
- JS: `fpCheckAvailabilityMsg` (targets missing `#vb-room-availability`, never called), reads of missing
  `#vb-show-booked` / `#vb-sort-desc` (`:532-533`), `_vbSkipCapacity` path.
- `venue_types` context, `now_datetime` import.

---

## Cross-cutting findings

- **S4 Writes accept GET and commit themselves** (no CSRF on GET): `placement.apply_for_opportunity`,
  `grade_appeal.submit_appeal` (raises a fee demand), `leave_request.submit_leave_request`,
  `hostel.submit_complaint`, `hostel.submit_leave_request`, `api/student_portal.submit_venue_booking`,
  `update_venue_booking_attachment`, `cancel_venue_booking`, `request_venue_swap`,
  `cancel_venue_swap_request`. A link on another site (top-level navigation sends the Lax `sid` cookie)
  files appeals/bookings or cancels a booking for a signed-in student. Rebuild: `methods=["POST"]`, type
  hints, no manual commits.
- **M1 Student identity**: first Student Master whose `user`, `email` or `official_email_id` equals the login
  (none unique) → with shared/duplicate emails the wrong record is used; Leave Request and Venue Booking also
  bind `Student Master.user` to whoever matched by email (persisted by the next committing POST). Rebuild: one
  helper, `user` link only (or verified official email), no writes in lookups.
- **M** Unescaped record data on every page (autoescape off): staff-entered text (remarks, resolutions,
  names) reaches every student who sees it; student-typed text is self-XSS today and an admin-side risk where
  the same fields are rendered as HTML (leave announcement). **Fixed by the rebuild** (Vue text binding).
- **M** `portal_error = str(e)` shown to users on Placement, Leave Request, Venue Booking.
- **M** Settings toggles `menu_enrollment`, `menu_documents`, `menu_grade_appeal`, `menu_placement`,
  `menu_venue_booking` are never read; nav visibility is hand-commented in `_base.html`; hidden pages and their
  endpoints stay reachable. Rebuild: one feature map from settings, enforced in the router **and** the APIs.
- **m** 7 copies each of `_get_student_name`, `_set_student_nav`, `_set_nav_defaults`.
- **m** No `_()` on any user-facing `frappe.throw` in these files.

## Rebuild notes (API shape)

Suggested Vue-side endpoints (POST for writes, typed args, permission-aware or own-student filtered):
`enrollment.get()`, `hostel.get()`, `placement.get()` / `placement.apply(opportunity)` (only if the feature is
wanted), `documents.get()` + existing download links (add status checks), `grade_appeal.get()` /
`grade_appeal.submit(...)`, `leave.get()` / `leave.submit(...)`, `venue.get()` / `venue.rooms(filters)` /
`venue.create(...)` (re-run `get_venue_query` as Faculty does) / `venue.cancel(name)` /
`venue.set_attachment(name, file)` (private file attached to the booking, `save_file` with `df=`).
Fix the DocType-level holes (Grade Appeal create, Student Leave Applications status, Venue Booking edits,
Student Placement Profile fields) in the controllers — the Vue rebuild alone does not close them.

## Count

| Severity | Count | Items |
|---|---|---|
| S | 5 | Grade Appeal REST leak/bypass · Leave self-approval · Allotted booking edit via REST · GET+commit writes · Placement page/apply broken |
| M | 17 | Hostel dead write endpoints · Placement profile REST edit · Placement rules · Placement raw error · Placement N+1 · Enrolment N+1 · Revoked transcripts downloadable · Leave rules · Leave raw error/auto-link · Venue rules on submit · Venue conflict check broken + latent XSS · Venue attachments · Venue unscoped swap/booking reads · Venue raw error · Identity resolution (M1) · Unescaped data · Settings/menu toggles not enforced |
| m | ~35 | see per page |
