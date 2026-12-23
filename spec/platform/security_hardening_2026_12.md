# Security hardening, December 2026

These fixes follow the team's security scan of the UniQuad repo (slcm app, branch `TFSS`). Each scanner finding was checked against the code. Real issues were fixed and false positives recorded.

## Rules every new endpoint must follow

- **Writes are POST-only.** Any `@frappe.whitelist()` method that inserts, saves, sets values, deletes, commits, enqueues or sends mail uses `methods=["POST"]`. GET is open to CSRF: a link or image on another site runs the call as the logged-in user.
  - `frappe.call`, `frappe.xcall`, `frm.call` and frappe-ui resources already send POST.
  - Links (`window.open`, `<a href>`) send GET. Keep those for read-only downloads, or use `open_url_post`.
- **Check permission on the server.**
  - Use `frappe.has_permission(...)` or `doc.check_permission(...)`.
  - Hardcode a role only when the permission table can't express the rule, and add a comment saying why.
  - `run_doc_method` only checks *read*, so whitelisted document methods that write call `self.check_permission("write")`.
- **Guest endpoints** validate their inputs, use `@rate_limit`, are POST-only when they change data, and never reveal whether an account exists.
- **List rules and record rules go together.** A DocType with `permission_query_conditions` also needs a `has_permission` hook, or users can open any record by name through `/api/resource`.
- **SQL**: values go in as `%(name)s` parameters. Report filters count as user input.
- **Jinja from stored text**: text that any user can write is filled with `slcm.security.templating.fill_placeholders`. Email Templates and the Bulk Email body (written only by admin roles, and usually copied from an Email Template) keep Frappe's sandboxed `frappe.render_template`: the shipped templates use `{% if %}`, `{{ x or '…' }}` and `frappe.*` calls, which a bare sandbox or placeholder fill breaks.
- **Record hooks scope only the roles their list rule names.** Roles the list rule does not mention fall back to Role Permissions, so a role with DocPerm access is not locked out by a `"1=0"` list default.

## What changed

### Write endpoints are now POST-only (234 methods)

They cover pages, `api/`, fees, the ERPNext bridge, the RFID agent, admission, PACE and CLAT. The full lists are in the regression tests (see Tests below). Every HTTP caller was checked, and all of them already send POST, so no JS changed.

These stay GET on purpose:
- Read-only downloads opened by link: Exam Planner `download_*`, promotion lists, `term_result.download_consolidated_report`, transcript PDFs, admit and result cards.
- `get_application_fee_details`: it recomputes only the caller's own fee, after an ownership check.
- `verify_email`: it is opened from an email.

### Permission checks added

| Area | Endpoint | Check now |
|---|---|---|
| Transcripts | `transcript_management_page.*` (approve, reject, assign, bulk, generate, readers) | Student Transcript / Transcript Request read, write or create; per-document for approve, reject and assign. The request list, stats and payment details use the page's own roles (System Manager, NLSIU Admin, Academics User, AAD; editable under Role Permission for Page and Report), because students hold an own-records read on Transcript Request. |
| Transcripts | `transcript_template_page.*` | Transcript Template read, write or create |
| Results | `publish_result` readers | The page's `_check_access()` |
| Fees | `fee_reminder_tool` | The Page's own roles |
| Fees | `sync_settlements.*` (8) | System Manager, Accounts Manager or Accounts User (an admin-only sync tool). `sync_single_payment_settlement`: write on the request, or one of those roles plus read on it. The form button follows the same rule. |
| Fees | `refund_dashboard` | Refund Request read |
| Fees | Integration Request cancel, fail and sync (student and parent) | The IR must belong to the caller's student. A Completed IR cannot be cancelled. |
| Attendance | `bulk_attendance.mark_attendance` | Student Attendance create. Faculty may only mark their own class or office-hours session. |
| Attendance | `attendance.create_attendance_log` | A device with no `api_user` only accepts users who can create Attendance Log |
| Attendance | Student Attendance, Attendance Session, Attendance Log, Time Table | New `has_permission` hooks apply the list rule to single records for faculty and student roles (`attendance_session/row_permission.py`). Other roles (NLSIU Admin, Academics User, …) follow Role Permissions. `mark_attendance` re-marks an existing record without the hook, after its own session check, so a dropped or office-hours student can be re-marked. |
| Attendance | Student Attendance Condonation | `has_permission` matches the list rule. Faculty see only their students; students are matched by user, email or official email. |
| Exams | `exam_plan_api` writes (components, schemas, course mappings, log purge) | The Examination pages' `_check_access()` |
| Exams | CGPA scale, Exam Plan create, marks import (`parse_import_file`, `start_validation`, `start_bulk_import`, `retry_failed_rows`) | DocType write or create |
| Exams | Marks import log readers (preview, errors, summary, missing-row downloads), `delete_import_log`, `discard_import_draft` | Read or write on the Marks Import Log; delete and discard are POST-only. The **Bulk Import Marks** button shows only to users who can create a Marks Import Log (AAD, slcm_Registrar by default). |
| Admission | Merit list publish/unpublish, seat allocation reschedule, publish and confirm, reminders, bulk ZIP downloads, scholarship fixes, setup wizard | DocType or document write/read (in place of "any desk user") |
| Admission | Entrance-test centre choice (`www/nlsat/eligibility/entrance_test_seat_allocation.save_provider`) | POST-only. Checks that the allocation is the applicant's own, then calls `_confirm_*_preference` directly. The desk `confirm_*_preference` still needs write on the allocation. |
| Bulk Email | `create_and_queue`, stop, resume | Bulk Email create or write, plus read on the target DocType. The Applicant **Bulk Email** and PACE **Send Email** buttons show only to users who can create Bulk Email. |
| RFID | Import of a mapping file | `File.check_permission("read")` |

### Guest endpoints and login

- `login_fle_user` and `login_pace_user` used to skip 2FA, `disable_user_pass_login` and the `before_login` hooks. They now run those checks. When 2FA applies, they refuse and point to `/login`. Unknown user and wrong password get the same message. Both are POST-only and rate-limited.
- `register_fle_user`, `fle_sign_up`, `submit_pace_enquiry`, `verify_offer_payment` and `api_increment_view_count` are now POST-only, rate-limited and input-validated. `fle_sign_up` no longer reveals whether an account exists.
- The three Razorpay webhook endpoints all check the HMAC signature. They are kept because the URL set in the Razorpay dashboard isn't known.

### Other fixes

- **SQL injection in report filters:** Daily Absentees (date) and Consecutive Absents (programme) now use bound parameters. Consecutive Absents also used the wrong column (`programme_of_study`).
- **Path traversal:** fixed with `slcm/admission/utils/safe_paths.py`, which blocks `..` and checks the path stays inside the site. Used in `applicant.prepare_html_for_pdf`, `jinja.get_file_b64`, `user._photo_as_data_uri` and the offer letter PDF.
- **Templates from stored text:** the Fee Certificate texts are rendered in a bare sandbox. Bulk Email and the condonation mails were moved off `frappe.render_template` too, but that broke them (see Recheck below), so they use it again.
- **Student Result Publish:** `after_save`, which Frappe never calls, became `on_update`, so publishing now updates `Student Master.current_cgpa`.
- **DocType permissions:**
  - State: All can no longer create.
  - SLCM Payment Request: read moved from All to Desk User.
  - PACE Reminder Email Log: the All read row is removed.
- **Removed:**
  - `api/test_admission_emails.py`, a dev tool that let any desk user send mail and overwrite Email Templates.
  - `api/service/get_offer_details_patch.py`, an unused copy of a guest endpoint.
- **Secrets:** the Razorpay test key and secret in `tests/payment/payment_test_base.py` were replaced with placeholders. **Rotate that test key in Razorpay**, because it is still in git history.
- **Frontend:** a yarn `resolutions` entry pins `postcss-selector-parser` to `^6.1.5` (CPU-exhaustion advisory, build tools only).

## Checked and not changed (false positives)

- **SQL f-strings:** about 100 were reviewed. They interpolate only constants, meta table names, allowlisted sort keys or generated placeholders. Patches and `scratch/` aren't reachable over HTTP.
- **Templates:** Email Templates and Print Formats are edited only by System Manager, NLSIU Admin and CLAT Admin, and are rendered in Frappe's sandbox. App-file templates are not user input.
- **`frappe.set_user`:** every call is in a background worker or restores the user in `finally`.
- **Broad DocType permissions:** All/Guest *read* on master lists (Academic Year, Building, City, District, Gender, Programme …) is needed by the public forms.

## Known gaps (not fixed here)

- `VenueBooking.override_booking` is indented inside `_notify_requester`, so it has never been a callable endpoint. The override feature does nothing.
- slcm_Registrar has no DocPerm on Student Attendance Condonation. The hook now allows the role, but a DocPerm row is still needed before they can open records.
- The condonation `has_permission` hook refuses roles it does not name, such as NLSIU Admin, which holds a Custom DocPerm on Student Attendance Condonation. The old hook refused them too.
- The student branches of `slcm/permissions.py` (attendance, summary, condonation and FA MFA lists) match `Student Master.email` only. Students whose login differs see empty desk lists.
- `api/user.py` patches `User.set_new_password` at class level while a password is being changed. Under threaded workers, a concurrent change could skip its "password changed" mail.
- `admission_flow_dashboard.get_dashboard_data` has no permission check (it returns counts only).
- 172 whitelisted methods have no argument type hints. Hints were added only where safe: desk `frappe.call` sends every argument as a string, and pydantic rejects int→str and str→dict.
- The live NLSIU Admin and CLAT Admin roles can edit Email Templates. That gives them Jinja (sandboxed) power.

## Recheck, 2026-12-23

A second review found that some of these fixes broke features. All are fixed and covered by `test_sec_regressions` and one Programme Management test:

| Broke | Cause | Fix |
|---|---|---|
| Condonation submit, approve, reject and auto-reject | The mails were rendered in a bare Jinja sandbox; all 6 shipped templates call `frappe.*` | Back to `frappe.render_template` |
| Applicants choosing their entrance-test centre | The new write check refused the Applicant role (read only) | The portal path calls `_confirm_*_preference` after its ownership check |
| Bulk Email from Email Templates | `fill_placeholders` showed `{% if %}` and `{{ x or '…' }}` as text | Back to `frappe.render_template` (`bulk_email._render_message`) |
| NLSIU Admin and Academics User on attendance and Time Table records | The record hook applied the list rule's `"1=0"` default | The hook scopes only faculty and student roles |
| Accounts Manager on **Sync Settlement** | The write check on SLCM Payment Request | Sync roles with read are allowed |
| Academics User on the transcript Requests tab | Transcript Request DocPerm | Page roles; this also stops students listing every request |
| Faculty re-marking a dropped student | The record hook on the update save | Re-marks skip the hook after the session check |

The recheck also found that the marks-import log endpoints, including two deletes over GET, had no permission check. They now do. Bulk marks import was only ever usable by AAD and slcm_Registrar, because the dialog reads the Marks Import Log, so the button is now hidden from everyone else.

## Deployment

1. Check every app's branch, then run `bench --site <site> migrate`. This applies the DocPerm changes to State, SLCM Payment Request and PACE Reminder Email Log.
2. Run `bench build --app slcm`. The frontend lockfile changed; no Vue code changed. The DocType list and form JS edited in the recheck is served as is, so it needs no build.
3. Restart bench so the new `has_permission` hooks load.
4. **RFID readers:** a reader whose RFID Device has no `api_user` must log in as a user who can create Attendance Log (System Manager, AAD or AAD Staff), or have `api_user` set. Readers must send POST.
5. **Settlement sync buttons** (FLE and Journal Upload reports) now need System Manager, Accounts Manager or Accounts User.
6. Rotate the Razorpay test key that was in the test file.

## Tests

Run each module with `bench --site <site> run-tests --module <module>`:

| Module | Tests |
|---|---|
| `slcm.tests.security.test_sec_admission` | 23 |
| `slcm.tests.security.test_sec_api` | 9 |
| `slcm.tests.security.test_sec_doctype` | 11 |
| `slcm.tests.security.test_sec_pages` | 9 |
| `slcm.tests.security.test_sec_followups` | 5 |
| `slcm.tests.security.test_sec_regressions` | 9 |
| `slcm.slcm.tests.test_programme_management` (`test_faculty_can_remark_student_dropped_from_roster`) | 1 |

The `POST_ONLY` / `SWEEP_POST_ONLY` lists in these files are the full record of what was switched.
