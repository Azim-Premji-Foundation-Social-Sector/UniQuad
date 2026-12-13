# Student Portal — audit before the Vue rebuild (2026-12-07)

A read-only audit of the server-rendered Student Portal (`slcm/www/student-portal/*`, its APIs and
Student Portal Settings), done before converting it to a Vue app the same way as the Parent and
Faculty portals. The detail for each page (features, data, endpoints, settings, bugs, dead code) is
in four parts:

| Part | Pages |
|---|---|
| [Shell and dashboard](student_portal_audit/shell_dashboard.md) | Shell (`_base.html`), Dashboard, Announcements, Notifications, Profile, Helpdesk; Student Portal Settings field map; how a user becomes a student |
| [Academic](student_portal_audit/academic.md) | Courses, Attendance, Timetable, Assessment Schedule, Exam Timetable, Grades |
| [Fees and exams](student_portal_audit/fees_exams.md) | Fees, Fee Certificate, Re-Exam / Improvement registration and payment, Transcript Request |
| [Services](student_portal_audit/services.md) | Enrolment, Hostel, Placement, Documents, Grade Appeal, Leave Request, Venue Booking |

Severity: **S** serious (security, money, wrong data) · **M** medium · **m** minor.

| Part | S | M | m |
|---|---|---|---|
| Shell and dashboard | 2 | 19 | 14 |
| Academic | 5 | 19 | 17 |
| Fees and exams | 4 | 10 | 15 |
| Services | 5 | 17 | ~35 |

## Serious findings

| # | Problem |
|---|---|
| 1 | No portal-role check in any student API: removing the Student Portal role blocks the pages, not the APIs |
| 2 | Write endpoints accept GET and commit (payments, registrations, transcript, certificate, applications, appeals, leave, hostel, venue): a link on another site can trigger them |
| 3 | `add_guardian`: a student can add any email as Parent/Guardian, which gives that person Parent Portal access and parent alerts, with no review |
| 4 | Reflected script injection on Timetable through `?course=` |
| 5 | `register_office_hours_attendance` (unused, still callable): any student can mark themselves Present for any office-hours session |
| 6 | Re-exam / improvement registration never checks the student took or failed the course, the opening date, the counter-payment switch or an exam-office block |
| 7 | "Do not publish to unpaid students / without feedback" (Publish Result Setting) is never applied: students see grades the office meant to withhold (Parent Portal too) |
| 8 | The marks dialog shows raw component marks, not moderated / revalued ones, and 0 for a missing mark (Parent Portal too) |
| 9 | "Pay Outstanding" takes the whole programme scholarship off every term invoice and charges only the newest invoice while showing the total (Parent Portal shares the helper) |
| 10 | The live Re-Exam controller (`re_exam.py`) never sends payment state: a paid course shows "Pay Online" again, so a student can pay twice; the newer `re-exam.py` is never loaded |
| 11 | Grade Appeal: students can create appeals through the REST API, which copy unpublished grades and marks into the appeal, skip the appeal window and can be created already Resolved |
| 12 | Student Leave Application: a student can create a request already "Approved" through the REST API (and an "Approved" announcement goes out) |
| 13 | Venue Booking: a student can change the venue / time of an Allotted booking through the REST API and it stays Allotted |
| 14 | Placement page fails on every load (`now` not imported); Apply would fail anyway (mandatory `resume_used` never sent) |

## Dead code found

`student_portal_base.html/.py`, `exam-schedule.py` (identical to `exam_schedule.py`, never loaded),
`re-exam.py` (never loaded), `fees_clean.html`, `fees_rebuild.html` (unreferenced but reachable as
URLs), ~260 lines of `timetable.py`, condonation leftovers in attendance, unused hostel complaint /
leave endpoints and venue swap feature, about 30 Student Portal Settings fields never read.
