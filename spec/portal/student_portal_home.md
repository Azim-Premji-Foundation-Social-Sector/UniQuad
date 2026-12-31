# Student Portal: Home area (Dashboard, Announcements, Timetable, Profile, Documents)

Part of the Student Portal Vue app (`frontend/src/student_portal`, served at `/student-portal`).
These five pages replaced `www/student-portal/index`, `announcements`, `timetable`, `profile` and
`documents` (Jinja) on 2026-12-07, at the same URLs.

## Files

| Layer | Files |
|---|---|
| API | `slcm/api/student_portal_home.py` |
| Builders | `slcm/student_portal/dashboard.py`, `announcements.py`, `timetable.py`, `profile.py`, `documents.py` |
| Pages | `frontend/src/student_portal/pages/Dashboard.vue`, `Announcements.vue`, `Timetable.vue`, `Profile.vue`, `Documents.vue` |
| Components | `components/calendar/` (shared calendar), `components/dashboard/`, `components/announcements/`, `components/profile/`, `components/timetable/`, `components/documents/` |
| Data | `services/home.js` (only place naming endpoints), `composables/useHome.js`, `composables/useStudentCalendar.js`, `utils/home.js` |
| Tests | `slcm/tests/student_portal/test_home.py` |

## Endpoints

Every new endpoint starts with `require_student(section=…)` (signed in, Student Portal role, own
Student Master, page switched on). No endpoint takes a student name.

| Endpoint | HTTP | Section | Returns / does |
|---|---|---|---|
| `slcm.api.student_portal_home.get_dashboard` | GET | dashboard | hero facts, KPIs, enabled panels |
| `…get_announcements` | GET | announcements | active + past announcements, counts, categories |
| `…get_timetable` | GET | timetable | course filter list, sync e-mails |
| `…get_profile` | GET | profile | profile, masked bank details (+ prefill while editable), guardians, relations, UG degrees |
| `…add_guardian` | **POST** | profile | adds a Student Parent row (validated), returns the guardian list |
| `…get_documents` | GET | documents | ID card, transcripts, uploaded documents, counts |

Reused unchanged (each checks the signed-in student itself):
`slcm.api.student_portal.get_student_calendar` (calendar, Dashboard + Timetable),
`submit_bank_details`, `upload_bank_passbook` (+ Frappe `upload_file`, private),
`download_student_record_pdf` (ID card PDF, transcripts), `download_student_master_document`
(uploaded documents), `slcm.slcm.doctype.time_table.google_calendar_sync.sync_student_calendar`
(not under an `api_guard` staff prefix, so students may call it; it only accepts the student's own
e-mail addresses).

## Pages

### Dashboard `/student-portal`
- Hero: photo, name, status (Active green, Graduated/Alumni grey, else amber), programme | term |
  batch, Student ID, Academic Year, year of study.
- Announcements ticker (`show_announcements_ticker`): active announcements for the student, read
  straight from Student Announcement (audit M3: the old ticker read the bell feed and lost new
  ones); links to Announcements when that page is on.
- KPI tiles (each links to its page only when on): Current Courses; Fee Outstanding
  (`show_fee_summary`) — **the Fees page's Outstanding** via `slcm.student_portal.fees.outstanding_summary`,
  falling back to the sum of Fee Invoice balances; CGPA (`show_cgpa`); Attendance average and
  exam eligibility (`show_course_insights`, bands from the attendance thresholds).
- Quick Actions (`show_quick_actions`): Attendance, Grades, Course Materials, Fees — only pages
  that are on.
- Today's Classes (`show_today_classes`): today's classes only. The header shows the count and how many are
  left; up to 3 rows, starting at the class running now (badge **Now**, highlighted) or the next one
  (**Next**); finished ones show **Done** and are dimmed (re-checked every minute). More than 3 →
  "View all N classes in Timetable" (or "Show N more" in place when the Timetable page is off). The
  week list and upcoming attendance sessions were removed from the panel (the calendar beside it and
  the Timetable cover them); `week_classes` / `upcoming_sessions` stay in the API response.
- Layout (wide screens, `xl`): Quick Actions + Today's Classes on the left (5/12), My Calendar on the
  right (7/12). The row is as tall as the left column (at least 38rem); the calendar fills it
  (`StudentCalendar fill`: the hour grid takes the remaining height) and Today's Classes stretches
  to it, so both columns end level. Below `xl` the cards stack and the hour grid is 26rem.
  Course Insights is a full-width row under it; Enrolment and Fee Summary are equal-height.
- Course Insights (`show_course_insights`): up to 6 current courses with faculty, credits, attendance,
  one tile each (1 / 2 / 3 across). Hidden when the student has no current courses (the Current
  Courses tile already says so).
- My Calendar (shared component; Day on phones, remembered view/layers in `spd-cal-prefs-fill`).
- Enrollment (`show_enrollment_info`) and Fee Summary (`show_fee_summary`, last 3 invoices).
- Important Links (Academic Calendar, Student Handbook, Assessment Guidelines): only the ones set
  (addresses sanitised in boot); unset ones are hidden instead of opening `#`.
- A panel that is switched off is not computed on the server.

### Announcements `/student-portal/announcements`
Active list (Urgent → Important → Normal, newest first) with search, category chips (when more
than one category), "N / M shown", New / priority / type tags, published date + "N days ago",
expiry line (red within 2 days), audience ("For you"). Long notices show a 240-character preview
with Read more / Show less. Past announcements (expired in the last 180 days, max 100) grouped by
month, 5 at a time with "Show N more" / "Show less" and their own search. The body is sent as
text blocks (paragraphs, list items, headings, safe links): no record HTML reaches the page.

### Timetable `/student-portal/timetable`
Course filter (`?course=<Classes>`; only the student's own classes are accepted, anything else
means all), the shared calendar titled "Schedule" (Week by default, Day on phones;
`?view=day|week|month` and `?from_date=YYYY-MM-DD` deep links; prefs in `spd-cal-prefs-page`), and
"Sync to My Calendar" (official / personal e-mail). `?n=` (notification) is marked read and
removed by the layout. In the Week grid a block shorter than about an hour (`short`, under 50 px) shows
the time and title only; the venue is in the hover tooltip / tap dialog. Day view and longer blocks
also show the venue.

### Profile `/student-portal/profile`
Hero; Personal, Contact (login e-mail, official, personal, phone, addresses), Academic; Bank
Details (masked; one-time form with confirm step, IFSC check, optional private passbook uploads
≤ 5 MB PDF/JPG/PNG; after submission a missing passbook can still be uploaded); Parent / Guardian
list + Add Guardian; Hostel (only for hostellers: hostel, room, bed, mess); Prior Qualifications;
Quick Actions (Fees, Hostel, Raise a Ticket → Helpdesk, Timetable; only pages that are on).

### Documents `/student-portal/documents`
Counts (Documents Ready, Transcripts, ID Cards); Digital ID card (active: issued / valid until,
Front / Back images when the student may open them, PDF; Expired: renewal note + Request Renewal;
Cancelled: reason + Contact Support); Transcripts (Interim, Final shown as "Provisional
Transcript") with PDF download; My Uploaded Documents when `show_uploaded_documents` is on.

## Bugs fixed against the old pages

| Bug | Fix | Test |
|---|---|---|
| Upcoming attendance sessions read site-wide (limit 10) and asked for fields Attendance Session doesn't have → always empty | query by the student's classes, real fields, not Cancelled/Conducted | `test_upcoming_sessions_only_own_classes` |
| Today's classes capped at 6, so "View all N" under-counted busy days | every class today returned (the week query is still capped at 40) | `test_todays_classes_not_capped`, e2e `dashboard Today's Classes` |
| Guardians never listed (query asked Student Parent for `middle_name`/`last_name`) and Add Guardian dropped the last name | query real fields; full name stored in `first_name` | `test_add_guardian_and_list` |
| `add_guardian` (audit S1) accepted GET, no validation, re-saved the whole Student Master | POST only; relation from the field's options; e-mail/phone format; not the student's own e-mail; no duplicate e-mail; max 6; row inserted alone; a comment on the Student Master records each addition | `test_add_guardian_validation`, `test_http_methods` |
| Announcement preview turned `&lt;…&gt;` into live HTML (audit M2) | text blocks, no `v-html` | `test_announcement_body_is_text` |
| Ticker missed announcements that had a stored notification (audit M3) | read Student Announcement directly | `test_announcement_audience` |
| `?course=` reflected script injection on Timetable (audit S4) | Vue escapes; value accepted only from the student's own classes | browser check |
| Current Courses counted Withdrawn / Dropped rows (audit M9, partly) | those statuses excluded | — |
| Current term fell back to the site's term (m9); Department "AAD" / Batch "N/A" defaults | show "—" | — |
| Hostel card said "Resident" for everyone and read a non-existent `hostel_name` (M11) | follows `is_hosteller`; Hostel / room / bed / mess | — |
| Hostel card showed the room / bed record names ("NLS Boys Hostel-RM-001") instead of the numbers the Hostel page shows ("RM-001") | `room_number` / `bed_no` looked up | `test_profile_hostel_room_number` |
| Week view: in blocks under an hour the venue line was squeezed on top of the course title (flex children shrank) | lines don't shrink; venue left out of short blocks | browser check (Timetable, Week) |
| Profile "Raise a Ticket" → 404 (M12) | opens the Helpdesk page | — |
| Important Links opened `#` when unset (m8) | hidden | — |
| N+1 Classes / audience queries | batched | — |

## Open points (not changed)

- **Add Guardian still lets a student name a parent e-mail**, which is how Parent Portal access is
  granted. It is now validated and logged, but a review step ("request the office approves") is a
  business decision.
- `get_student_calendar` still pulls every Office Hours row in the range and all Public Events
  (audit M16) and has no Student Portal role check (it is under `slcm.api.student_portal`).
- `StudentParent.validate` reads fields the DocType doesn't have (`aadhar`, `pan`); the guardian
  write avoids the controller.
- Bank details: passbooks are uploaded before submit, so a failed submit can leave orphan private
  files (audit m10).
- Opening Announcements does not mark the matching stored notifications read (m14).

## Tests

`bench --site <site> run-tests --module slcm.tests.student_portal.test_home` — guest / non-student /
switched-off pages refused, GET/POST methods, each builder's shape, panels off not built, fee
figure equal to the Fees page, audience rules, body sanitising, guardian validation and ownership.
