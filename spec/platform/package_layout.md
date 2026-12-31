# Package layout: where code goes in `slcm/`

The rule every new file follows, and what the 2026-12-30 clean-up moved. Domain terms are in
[GLOSSARY.md](../GLOSSARY.md).

## The rule

| Folder | Holds | Does not hold |
|---|---|---|
| `slcm/` (package root) | `hooks.py`, `install.py`, `__init__.py`, `modules.txt`, `patches.txt` | Feature code, scripts, logs |
| Frappe module folders (`slcm/slcm/`, `admission/`, `pace/`, `erpnext_bridge/`, the area modules `attendance/`, `examinations/`, ...) | DocTypes, pages, reports, workspaces, sidebars, and code owned by one DocType (next to it) | Code shared by several features |
| Portal packages (`student_portal/`, `parent_portal/`, `faculty_portal/`) | Everything one portal needs: its **Portal viewer** (`access.py`), boot, page builders, view-as, PWA | Lookups of "who is the student / parent / faculty" anywhere else |
| `api/` | Whitelisted methods the frontends and desk JS call | One-off scripts, test scripts, data fixes |
| `security/` | Permission hooks and request gates (`student_scope`, `api_guard`, `applicant_access`) | |
| `notifications/` | Portal notifications and Web Push | |
| `utils/` | Web and request plumbing: routing, login page, Vite assets, fonts, phone numbers | Academic rules (those go in `slcm/slcm/utils/`) |
| `slcm/slcm/utils/` | Academic rules shared by DocTypes: attendance, exams, results, ID cards, RFID | Portal code |
| `setup/` | Install, sample/demo data, one-time maintenance methods | |
| `migrations/` | Data migration tools run by hand with `bench execute` | |
| `patches/` | Patches listed in `patches.txt` | |

Tests live in `slcm/tests/` (cross-feature) or next to the DocType (`test_<doctype>.py`), never in `api/`.

## What moved on 2026-12-30

| Before | After | Callers updated |
|---|---|---|
| `slcm/lms_automation.py` | `slcm/slcm/doctype/foundations_for_a_legal_education/lms_automation.py` | `hooks.py` doc_events |
| `slcm/uniquad_demo_data.py` | `slcm/setup/uniquad_demo_data.py` | run with `bench execute slcm.setup.uniquad_demo_data.create` |
| `slcm/api/fix_reports.py` | `slcm/setup/fix_reports.py` (now POST only) | `bench execute slcm.setup.fix_reports.reset_prepared_report_flags` |
| `slcm/scratch/admissions_mapping.py`, `hostel_mapping.py` | `slcm/migrations/` | run with `bench execute slcm.migrations.admissions_mapping.run` |
| `slcm/slcm/utils/parent_portal.py` | `slcm/parent_portal/access.py` | 9 imports, `tests/test_login_page.py` patch target |
| `slcm/utils/faculty_portal.py` | `slcm/faculty_portal/identity.py` | 10 imports |

## What was deleted

| File | Why |
|---|---|
| `slcm/slcm.com/logs/database.log` | A site log committed by mistake |
| `slcm/slcm/{test_csv,test_recalc,bulk_recalc}.py`, `slcm/api/test_mfa.py` | One-off dev scripts with hard-coded records; no callers |
| `slcm/slcm/slcm/pace/api/service/pace_to_student.py`, `slcm/slcm/pace/` | Stale copy of `slcm/pace/api/service/pace_to_student.py`, never imported |
| `slcm/www/student-portal/*.py`, `www/faculty-portal/*.py`, `www/parent-portal/*.py` | Old Jinja page scripts without templates; `website_route_rules` send every portal path to the Vue apps |
| `slcm/api/parent_payment.py` | Third copy of the parent checkout; no frontend caller. Parent payments use `slcm.api.student_payment.parent_*` |

## The Portal viewer (one lookup per portal)

Before, about 20 places resolved "which student / ward is this request for", with different
fields and different role checks. Now:

- **Students:** `slcm/student_portal/access.py`: `require_student(section)`, `current_student()`,
  `student_for_user(user)`. `api/student_portal._get_student`, `api/student_payment._require_student`,
  `api/transcript_request._require_student`, `api/fee_certificate.get_student_name`,
  `api/helpdesk_assignment`, `venue_booking` and `google_calendar_sync` use it.
- **Parents:** `slcm/parent_portal/access.py`: `get_parent_wards(email)`, `require_parent_of(student)`,
  `get_parent_context(context, ward)`. `api/student_payment._require_parent_for_student` and
  `api/student_portal` use it.
- **Faculty:** `slcm/faculty_portal/identity.py` (`get_faculty_name`, `is_admin_preview`) behind
  `slcm/faculty_portal/access.py` (`require_faculty`).

**Behaviour change (security fix):** the transcript-request and fee-certificate APIs now refuse
accounts without the Student Portal role, like every other student API (audit S1). Before, they
ran their own lookup and skipped the role check. Test: `slcm.tests.test_portal_viewer`.

**Kept separate on purpose:**
- `security/student_scope.own_students`: returns *every* Student Master linked to a login, for
  permission hooks. A different question from "the one student this request acts as".
- `utils/login_page.get_student_for`: matches official email first for Google sign-in.
- `permissions._get_faculty_name` and `faculty_portal/marks_permissions._faculty_of`: no admin preview, so a
  System Manager is never treated as a faculty member in a `has_permission` hook.

## Not moved (admission / PACE owned)

These stay at the package root until the admission and PACE owners agree to move them. Their
dotted paths are registered outside the code (Razorpay webhook URL, `api_guard`, hooks):
`slcm/payment.py` (CLAT seat lock and SLCM Payment Request), `slcm/admission_cancel_api.py`,
`slcm/permissions.py` (mixed admission and attendance query conditions),
`slcm/api/Entarnce_Test_API/`, `slcm/api/test_admission_emails.py`.
