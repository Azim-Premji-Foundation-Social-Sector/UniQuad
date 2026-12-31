# Student Portal: Academics (Courses, Attendance, Enrolment, Leave Requests)

Part of the Student Portal Vue app (`frontend/src/student_portal`). Builders in
`slcm/student_portal/{courses,attendance,enrollment,leave_request}.py`, endpoints in
`slcm/api/student_portal_academics.py`, service `services/academics.js`.

Every endpoint starts with `require_student(section=…)` (guest, no Student Portal role, no Student
Master, or the page switched off in Student Portal Settings → refused). No endpoint takes a student
name: the student is always the signed-in user's own.

| Endpoint | HTTP | Section key | Returns |
|---|---|---|---|
| `get_courses` | GET | `courses` | `{sections: [...]}` |
| `get_attendance` | GET | `attendance` | `{thresholds, stats, courses, oh, cp, calendar}` |
| `get_attendance_month(month)` | GET | `attendance` | one calendar month `{month, today, days}`; month validated (`YYYY-MM`, 2000–2100) |
| `get_enrollment` | GET | `enrollment` | `{active, courses, dropped, credits, history}` |
| `get_leave_requests` | GET | `leave_request` | `{requests, counts}` (newest 50) |
| `submit_leave_request(from_date, to_date, reason)` | POST | `leave_request` | `{name, days}` |

## Courses (`/student-portal/courses`)
- One section per (academic year, year of study) of the student's enrolments, newest first; years
  other than the current one show as Completed. Without an enrolment, one is synthesised from the
  Student Master (programme, academic year, current year). Without course rows, the Classes of the
  programme + year are listed (one per course).
- Course card: name, code, credits, type; next session (date, time), venue, faculty (the session's
  instructor, else the class faculty); the two sessions after it as chips with **View Timetable**
  (`/student-portal/timetable?course=<class>`). CTA to the full timetable.
- Sessions: Time Table entries from now on plus weekly series expanded 30 days ahead; cancelled
  (`is_cancelled` or session status Cancelled / Swapped) and already-started sessions are left out.
  Two queries for all courses (the old page ran two per course and read every Course and Faculty row).

## Attendance (`/student-portal/attendance`, `?tab=oh|cp`)
- KPIs: ongoing courses, average, below the admin's "good" threshold, exam eligible (plain counts,
  no zero padding, matching the dashboard); alert line when any course is below.
- Tabs (deep-linkable with `?tab=`): **Overview** — a box per Attendance Summary (term, course, code,
  credits, band label from Student Portal Settings, %, credited hours of class hours in hours and minutes (e.g. "18 h 15 min of 20 h 45 min"), bar with the
  minimum marker, minimum, shortfall, Office Hours and condoned hours, exam eligibility) and the month calendar
  (any month; day dialog with holiday, session count, total time in hours and minutes, present / absent, each session's
  status, time, venue, RFID in / out; upcoming OH sessions show as Scheduled). **Office Hours** (tab
  key `oh`; the label is spelled out everywhere the student sees it) and **Class
  Participation** — course / week filters, a collapsible card per group with attended / participated
  counts and a row per session (date, slot, time, venue, faculty, attendance, participation, View
  dialog). Marks are never shown.
- Settings: `att_good_threshold`, `att_warn_threshold`, `att_label_*`.
- Not on the page (as before): condonation and FA/MFA applications. Their endpoints in
  `slcm.api.student_portal` exist but no page has a form for them; notifications about their status
  link to this page.

## Enrolment (`/student-portal/enrollment`, not in the menu)
- Active enrolment: programme, year, academic year, enrolment ID, status, enrolled date,
  registration no., department, batch, faculty adviser, Core / Elective / Other credit split.
- KPIs: current courses (+ dropped count), total, core and elective credits.
- Enrolled courses (current academic year, Core first): code, name, type, credits, term, faculty,
  attendance % in the settings' bands with the course's minimum (else the good threshold) as marker,
  exam eligibility, link to Attendance. Dropped courses list.
- History (when more than one year): a collapsible entry per Academic Log year with its courses,
  grades and statuses.

## Leave Requests (`/student-portal/leave-request`, not in the menu)
- KPIs (total, pending, approved, rejected), apply form (from, to, live day count, reason; Clear),
  success line with the reference, history with All / Pending / Approved / Rejected filter (status,
  days, dates, reference, submitted / reviewed dates, reason, review note, admin remarks).
- Server rules on submit: both dates valid, to ≥ from, reason required (≤ 2000 characters), no
  overlap with the student's own Pending or Approved request. Days are calendar days, both ends
  included. Past dates are allowed (leave recorded after the fact). Inserted as Pending.

## Bugs fixed against the old pages
- Leave submit called `slcm.www.student-portal.leave_request.submit_leave_request`, which the
  api_guard blocks for website users: students could not apply. Now `submit_leave_request` here.
- Students could create an already-Approved leave through REST (audit S12): the
  Student Leave Applications controller now forces Pending and clears review fields on insert for
  anyone without write permission. Admin remarks are escaped in the approval announcement.
- `register_office_hours_attendance` let any student mark themselves Present for any OH session
  (audit S2); it now refuses (POST-only; OH attendance is recorded by faculty).
- `submit_condonation_application` accepted any class; now only the student's own classes, POST-only.
- "Below X%" counted `< 75` while showing the settings threshold.
- A course with no classes held showed 0 % Critical / Not eligible and counted as below.
- Course "next session" compared unpadded times as text (9 AM sorted after 10:30 and stayed
  upcoming after it started) and showed cancelled / swapped sessions.
- The calendar only had the previous, current and next month.
- Attendance hours were cut to whole numbers; the course code shown was the Course record name.
- N+1 queries on Courses, Attendance and Enrolment batched.
- Attendance failed with "Unknown column 'faculty'" (HTTP 500) for any summary linked to a class:
  `Classes.faculty` became a Table MultiSelect (Class Faculty) and the builder still selected it as a
  column. It now reads it through `class_faculty.with_class_faculty` (`test_attendance_with_class_linked`).

## Tests
`bench --site <site> run-tests --module slcm.tests.student_portal.test_academics` (17 tests: access,
page switches, GET/POST methods, builder shapes, threshold and no-classes regressions, month
validation, leave submit / validation / overlap / self-approval, OH self-registration, condonation
class ownership, upcoming-session rules).
