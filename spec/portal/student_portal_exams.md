# Student Portal — Examinations area (Vue)

Exam Timetable, Assessment Schedule, Grades (results + improvement exam), Re-Exam and Grade Appeal,
converted from the Jinja pages (`www/student-portal/exam-timetable|exam-schedule|results|re-exam|grade-appeal`)
to the Student Portal Vue app (2026-12-07).

## Files

| Layer | Files |
|---|---|
| API | `slcm/api/student_portal_exams.py` |
| Builders | `slcm/student_portal/exam_timetable.py`, `exam_schedule.py`, `results.py`, `re_exam.py`, `grade_appeal.py` |
| Registration gate | `slcm/student_portal/exam_registration.py` (`assert_can_register`) |
| Pages | `frontend/src/student_portal/pages/ExamTimetable.vue`, `ExamSchedule.vue`, `Results.vue`, `ReExam.vue`, `GradeAppeal.vue` |
| Components | `frontend/src/student_portal/components/exams/*` |
| Composables | `useImprovementExam.js`, `useReExam.js`, `useExamPaymentReturn.js` (+ shared `useCheckout.js`) |
| Service / utils | `services/exams.js`, `utils/exams.js` |
| Tests | `slcm/tests/student_portal/test_exams.py` |

## Endpoints

All reads are `GET`, writes `POST`; each starts with `require_student(section=…)` (Student Portal role,
linked Student Master, page switched on in Student Portal Settings).

| Endpoint | Section | Returns / does |
|---|---|---|
| `get_exam_timetable` | `exam_timetable` | plans with papers (date, session, time, room, invigilator, status), upcoming count, next exam |
| `get_exam_schedule` | `exam_schedule` | plans with courses, attendance status and Exam Assessment Schedule items |
| `get_results` | `results` | published results, trend, current term, improvement switches |
| `get_re_exam` | `re_exam` | failed courses with fee, window, block, registration / payment state; counter switch |
| `get_grade_appeals` | `grade_appeal` | appeal types, appeals (last 50), results open for appeal, counts |
| `submit_grade_appeal` (POST) | `grade_appeal` | raises a Grade Appeal (was `slcm.www.student-portal.grade_appeal.submit_appeal`, blocked by api_guard) |

Reused unchanged in behaviour (now POST-only, gated by `assert_can_register`):
`slcm.api.student_payment.create_re_exam_payment_order / confirm_re_exam_payment / cancel_re_exam_payment /
register_re_exam_for_cash / create_improvement_exam_payment_order / confirm_improvement_exam_payment /
cancel_improvement_exam_payment / mark_exam_payment_failed`,
`slcm.api.student_portal.initiate_re_exam_registration / initiate_improvement_exam_registration /
download_re_exam_receipt / download_improvement_exam_receipt`. Easebuzz returns to
`/student-portal/results?payment_ref=` and `/student-portal/re-exam?payment_ref=`; the page reports the outcome
once (`reportPaymentReturn`) and drops `payment_ref`.

## Pages

- **Exam Timetable** — tiles Upcoming exams / Next exam; one card per visible plan (published first); unpublished
  plans show "Timetable not published yet" (no dates leak); papers as a table (cards on phones): date, session &
  time, course / paper, room, invigilator (when the plan shows it), status Detained / Re-exam / Done / Scheduled;
  "Not in the timetable yet" note. Re-exam papers when `reexam_timetable_published` and a Registered re-exam.
- **Assessment Schedule** — tiles Upcoming assessments / Next assessment date; card per plan (status, course
  count, "Grades published", View grades); search; each course shows next assessment and attendance status and
  expands to its assessments (date as written, 1st / 2nd deadline, status Due Soon / Upcoming / Open / 2nd
  Submission Open / Closed / Completed / To be announced). Assessment-only terms get an "Assessments" card.
- **Grades** — student strip; tiles; assessment rail (SGPA when the plan shows SGPA, Term %, Cumul. % or course
  count; click filters); trend (SGPA when ≥2 points, else Term %); search, assessment and status filters,
  card / list view (remembered, `spr-view`); marks dialog (component groups, total when allowed, grade with
  Mfa / R / RR / I marker, enrollment, MFA, re-exam components and grade, improvement, updated final); improvement
  exam dialog (open → Register & pay / Register now / Pay at counter; counter → pay at counter or online;
  retry; registered; paid → receipt; registration-closed notice).
- **Re-Exam** — congratulations when nothing to rewrite; one card per course: grade, total, fee, window with
  countdown; actions by state: paid → receipt; Payment Initiated → Refresh; cancelled / failed → Retry;
  Pending → pay at counter (and pay online); blocked; not open yet; deadline passed; Pay online + Pay at
  counter (cash, when the switch is on); Register (free) with confirmation.
- **Grade Appeal** — tiles; how-it-works steps; form (published result, appeal type with open types disabled,
  reason ≥ 20 chars with counter, remarks); My appeals with All / In progress / Closed filter and progress track.

## Visibility rules (kept from the old pages)

- Grades: only `Student Result Publish.is_published = 1`; Publish Result Setting `show_total_marks`, `show_sgpa`,
  `hide_sgpa_for_failed`, `publish_components`; grade = updated > moderated > raw; Pass/Fail from the grading
  schema (heuristic without one); Absent shows "—".
- Exam Timetable: dates only once `timetable_published` / `reexam_timetable_published`; invigilator only with
  `*_show_invigilator`.
- Re-Exam: graded course in a failed grade, latest attempt still failed (or already registered).
- Grade Appeal: published, inside `Examination Settings.appeal_window_days`, graded, not Absent.

## Settings honoured

Student Portal Settings `menu_exam_schedule` (both exam pages), `menu_results`, `menu_grade_appeal`,
`enable_re_exam_menu`, `enable_counter_payment_re_exam`, `enable_improvement_exam_menu` (improvement button and
server gate), `enable_counter_payment_improvement` (Pay at counter for a fee-bearing improvement exam), grade
colour bands (each band's label lists the grades it colours, e.g. "O / A+ / A / S"; a grade in no
label is drawn grey, so the NLSIU scale needs **O** in the excellent label); Examination Settings `max_cgpa_for_improvement`, `appeal_window_days`, `revaluation_fee_per_paper`.

## Bugs fixed

| Bug | Fix | Test |
|---|---|---|
| Re-Exam page never showed registration / payment state (paid course offered "Pay Online" again; no receipt; no countdown; fee from the setting, not the registration) | builder sends registration, payment status, `is_paid`, `days_remaining`, registration fee | `TestReExam.test_failed_course_listed_with_registration_state` |
| Re-exam / improvement registration accepted any course with a setting (never taken, office block skipped by the free path, before the window opened, counter with the switch off) | `exam_registration.assert_can_register` called by every registration endpoint | `test_registration_for_a_course_never_taken_refused`, `test_gate_rules`, `test_passed_course_refused` |
| Registration endpoints accepted GET and resolved the student by email without the portal role | `methods=["POST"]`, `require_student()` | — |
| Marks dialog showed raw entered marks (not moderated / revalued) and 0 for a missing mark | effective marks, "—" when none | `TestResults.test_effective_marks_shown` |
| Improvement: a Pending (free / counter) registration was offered "Register" again; a seat holder saw "Seats full" | `results.improvement_state` | `TestResults.test_improvement_state` |
| Grade Appeal submit called `slcm.www…` (blocked); a student's REST insert could appeal an unpublished result, skip the window, or be created Resolved | API endpoint; `GradeAppeal._apply_student_rules` for users without write | `TestGradeAppeal.*` |
| Exam Timetable and Assessment Schedule disagreed on "Detained" | both use `exam_schedule.attendance_status` | — |
| Improvement settings were read nowhere | honoured (see above) | `test_improvement_switch_hides_the_button` |

Dropped dead code: the Grades page's enrollment / attendance fallbacks (they read non-existent fields and always
returned ""), unused per-course hall-ticket / venue fields on Assessment Schedule, the fake pagination footer.

## Open points

- `Publish Result Setting.no_publish_unpaid / no_publish_no_feedback / show_egradesheet` are still not applied
  (needs the business rule for "unpaid" / "feedback"; the Parent Portal has the same gap).
- Exam Timetable lists re-exam papers for any Registered registration, paid or not (old rule kept).
- Re-Exam lists failed grades without checking the result is published (old rule kept); `Grading Schema Reexam
  Criteria` is not used (the re-exam engine `reexam_attempts` uses failed grades too).
- Parent Portal marks dialog still shows raw marks (`slcm/parent_portal/results.py`).
