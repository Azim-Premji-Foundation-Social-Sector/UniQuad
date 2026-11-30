# Faculty Portal — audit before the Vue rebuild (2026-11-30)

Read-only audit of the server-rendered Faculty Portal (`slcm/www/faculty-portal/*`, `slcm/api/faculty_portal.py`,
`slcm/api/faculty_grades.py`, `slcm/api/faculty_assessment_marks.py`, Faculty Portal Settings) done before
converting it to Vue (see [faculty_portal.md](faculty_portal.md)). Severity: **S** serious · **M** medium · **m** minor.
"Fixed by the rebuild" means the Vue version does not have the problem without a separate decision.

## Serious

| # | Area | Problem | Where |
|---|---|---|---|
| S1 | Security | **"Forgot Password?" on the Settings page hands any signed-in session a password-reset link and opens it**, without the current password. Anyone at an unlocked or shared computer can take over the account. Works for any user type. | `api/faculty_portal.py get_reset_password_url`, `settings.html` |
| S2 | Security | **Write APIs accept GET and commit themselves**, so a link on another site can save attendance, marks, grade status, profile edits, venue bookings and preferences for a signed-in faculty member (no CSRF check on GET). Combined with unescaped profile output this is a stored-XSS chain. | `save_attendance`, `save_condonation_recommendation`, `update_profile`, `change_password`, `save_preferences`, `create_venue_booking`, every write in `faculty_grades.py` and `faculty_assessment_marks.py` |
| S3 | Security | **No portal-role check in any faculty API.** Removing the Faculty Portal role (Roles & Permissions > Portals) blocks the pages but not the APIs (student lists, marks, attendance, bookings). | all `slcm.api.faculty_*` methods |
| S4 | Security | **Admin preview acts as a real faculty member.** A System Manager without a Faculty record is resolved to the first Active faculty; every save (attendance, marks, profile, bookings, calendar sync) then runs as that person. | `utils/faculty_portal.py` strategy 7 |
| S5 | Security | **Faculty can edit any Student Course Marks through `/api/resource`** (role has write/create, no own-classes rule), bypassing Access Result Settings locks, deadlines and status. | `student_course_marks.json` DocPerm |
| S6 | Security | **Faculty and students can read/edit other people's Venue Bookings** through `/api/resource` (no `has_permission` hook, no if_owner). Venue allowed-roles, capacity and venue type are only checked in the room list, not on save. | `venue_booking.json`, `venue_booking.py` |
| S7 | Security | **Attendance ownership check is skipped when a session has no class** — any faculty can read the roster and save attendance for it. Same for attendance history. | `_assert_session_owned_by_faculty`, `get_attendance_history` |
| S8 | Data | **Saving attendance rewrites the whole roster**: Late / On Leave / OD / Excused become Present, and RFID taps are relabelled "Manual". | `attendance.html` mark modal + `save_attendance` |
| S9 | Data | **Submitted grades are not locked**: faculty can move their own rows back to Draft at any time; the settings "Allow Marks Edit After Submission" / "Marks Edit Requires Approval" are never read. | `faculty_grades.set_status` |
| S10 | Data | **Improvement-exam marks have no upper limit** (999 becomes the final mark and grade). | `save_improvement_mark` → `write_improvement_marks` |
| S11 | Broken | **Condonation recommendation is never saved** (`faculty_recommendation` is not a field; save reports success). On a site without the leftover DB column the whole Attendance page renders empty. The condonation screen is also unreachable. | `save_condonation_recommendation`, `attendance.py` |
| S12 | Broken | **The notification bell never shows faculty announcements**: it queries the admission `Portal Announcement` DocType with fields it doesn't have and swallows the error. | `get_faculty_notifications` |
| S13 | Security | Two whitelisted, unused endpoints with weaker checks: `save_student_marks` (ignores edit access off, max marks, Submitted/Locked, section) and `get_student_marks_detail`. | `api/faculty_portal.py` |

## Medium

- Unescaped record data in every page (Jinja autoescape is off): course, venue, programme, announcement and profile fields, booking remarks (broken "View" button on bookings with a newline). **Fixed by the rebuild.**
- Reflected XSS on Grades through `?exam_plan=` in the error banner. **Fixed by the rebuild.**
- Attendance: the server accepts saves for future, not-yet-started, Cancelled and Postponed sessions (read-only is browser-only); status values are not validated; OH sessions with no participants list can be saved as all-present.
- Assessment Marks ignores Access Result Settings view/edit access and deadlines (only the lock).
- Student masking on Grades is cosmetic (real IDs still sent and in the template).
- A grade override is silently replaced the next time marks are saved or Calculate Grades runs.
- Marks upload can be partly saved when it fails half-way.
- No Access Result Settings record = editable forever (every past term).
- Three different "pending attendance" counts (dashboard tile, its drill-down, sidebar pill).
- Dashboard "Marked/Pending" for today's sessions uses the present count (everyone-absent shows Pending).
- Students tile counts distinct students; its drill-down lists one row per class.
- Announcements: priority sorted alphabetically (Important below Normal); 50-row limit applied before expiry/targeting.
- Settings page: every preference section is commented out; `fp-font-size` / `fp-density` left in a browser override the server for ever.
- Preferences DocType grants `slcm_faculty` (wrong case) with no "own only".
- Change password skips the System Settings password policy and has no rate limit.
- My Courses: a load error looks like "No courses assigned"; every class ever taught and every class's student list is embedded in the page; cancelled sessions count as pending and as "next session".
- Venue Booking: a user without a Faculty record gets the booking page; default start time "now" fails on submit; faculty cannot cancel a pending booking; stats count only the latest 40.
- N+1 queries on the dashboard, My Courses, attendance roster load/save (several per student) and grades (one request per cell, ~300 for a 60×5 sheet).

## Minor (selection)

Today's slots sorted as text ("10:00 AM" before "9:00 AM"); Cancelled sessions shown with "Mark"; RFID countdown uses the device time zone; unpinned flatpickr from a CDN; no unsaved-changes guard in the attendance dialog; per-student attendance history, session picker and Course Offerings page are unreachable/dead; CSV export doesn't guard against spreadsheet formulas; profile crest hard-codes the institution name; expiry date shown as raw ISO; dark mode replaces the admin's primary colour with a fixed one.

## Faculty Portal Settings that did nothing

51 of ~95 fields were never read. The Vue rebuild wires the ones that have a feature to act on:

| Settings | In the Vue portal |
|---|---|
| Grading colours + labels | Grade colours on Grades (as the Parent Portal) |
| Attendance thresholds + labels | Attendance % colours/labels (drill-downs, My Courses) |
| Show Faculty ID / Department in Sidebar | Sidebar profile block |
| Dashboard panels (`show_today_schedule`, `show_pending_evaluations`, `show_class_statistics`, `show_quick_actions`, `show_announcements_ticker`, `show_upcoming_exams`) and the faculty's own "hide" preferences | Show/hide the matching dashboard cards |
| `enable_attendance_marking`, `enable_bulk_attendance`, `show_student_photos_attendance` | Attendance menu + Save, Check all, photos |
| `enable_marks_entry`, `enable_grade_remarks`, `show_class_grade_statistics` | Grades menu, Remarks column, statistics |
| Self-service gates (`allow_theme_override`, `allow_font_size_override`, `allow_density_override`, `allow_dashboard_customization`) | Settings page preferences |

No feature exists behind: assignments (4 fields), office hours (2), student query system, leave request, workload (3), proxy alert, auto-close minutes, attendance edit window (the real lock is Attendance Settings), internal marks, language preference. They stay as they are (no effect) unless removed by a patch.

## Review after the rebuild (2026-11-30)

A second review of the Vue portal found these; all are fixed unless marked open.

| Problem | Fix |
|---|---|
| Server saved attendance for Cancelled / Postponed / later-day sessions (S8-adjacent, "Medium" item above), and opened RFID for them | `save_attendance` / `activate_session_rfid` refuse them |
| Attendance status not validated ("Late" stored but counted absent) | Only Present / Absent accepted |
| RFID refused the class's faculty member when the session names another instructor; that instructor couldn't open the session | Session instructor allowed; portal opens RFID after its own ownership check (`open_rfid_window`) |
| Venue type / capacity / allowed roles checked only in the room picker (S6, booking side) | `create_venue_booking` re-runs `get_venue_query` for the chosen venue |
| `drilldown_venue_bookings` matched bookings by requester name | Removed (unused) |
| Unused single-cell grade saves committed inside the request | Removed (unused; `save_changes` covers them) |
| Mark dialog editable for Cancelled / Postponed sessions | Read-only with a note |
| Attendance tab ignored address changes while open (bell condonation link did nothing) | Tab follows `?tab=` |
| Dark mode: white text on lightened badge colours | `text-fp-on-accent` (dark text in dark mode) |
| Dark-mode pre-paint ignored "Allow Theme Override" off | Gate checked |
| "Install app" in the account menu did nothing in an admin preview | Hidden in preview |
| LMS link missing in My Courses list view | Added |
| Manifest (publicly cached) used the signed-in faculty member's accent preference | Reads the admin's settings only |
| Two attendance-band helpers disagreed (threshold 0 became 75) | One helper |
| **Open:** Assessment Marks ignores Access Result Settings view access / edit deadline (only the lock and the assessment window apply) | Needs a decision from the examination office |
| **Open:** Google Calendar sync shows the raw error text of a failed sync | Kept: it is the useful reason (e.g. calendar not authorised) |
| **Open:** the navbar moon button (per device) wins over the saved Theme preference on that device | Design choice, unchanged |

