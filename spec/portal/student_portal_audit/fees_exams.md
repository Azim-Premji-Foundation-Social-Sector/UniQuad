# Student Portal — money & exam-registration pages: audit before the Vue rebuild (2026-12-07)

Read-only audit of the server-rendered Student Portal pages that take money or register for exams:
`slcm/www/student-portal/{fees, fee-certificate, re-exam, transcript-request}` and the APIs behind them
(`slcm/api/student_payment.py`, `slcm/api/student_portal.py`, `slcm/api/transcript_request.py`,
`slcm/api/fee_certificate.py`, `slcm/api/easebuzz_payment.py`, `slcm/api/razorpay_reconcile.py`,
`slcm/slcm/fee/{payment_gateway,checkout_guard,portal_charges}.py`). Nothing was run against a site and nothing was edited.
Severity: **S** serious · **M** medium · **m** minor. Paths are relative to `apps/slcm/slcm/` unless they start with `frontend/`.

Facts that matter for every page:

* **Jinja autoescape is off** in Frappe website templates (`frappe/utils/jinja.py` `get_jenv` builds a
  `SandboxedEnvironment` with no `autoescape`), so every `{{ … }}` below prints raw HTML.
* **`@frappe.whitelist()` with no `methods=`** accepts GET, and Frappe checks CSRF only on unsafe methods.
  Every write below that calls `frappe.db.commit()` itself therefore persists from a plain GET link.
  On a GET without an explicit commit, Frappe rolls the request back at the end (`frappe/app.py:444-448`).
* `www` controller resolution: `re-exam.html` loads **`re_exam.py`** (`frappe/website/page_renderers/template_page.py:129-145`
  replaces `-` with `_`). `re-exam.py` is never imported.
* `sp_settings` (Student Portal Settings) reaches every template through `hooks.py:991`
  `update_website_context = slcm.admission.utils.portal.update_website_context` (**Admission module**, `admission/utils/portal.py:797-808`).
  The SPA must load settings itself; do not change that admission hook.
* PDF generation `api/student_portal.py:1776 _generate_pdf` switches to Administrator after the ownership check
  and imports `slcm.admission.utils.jinja.embed_merriweather_for_pdf` (**Admission dependency**, read-only use; leave it).
* No Student Portal page here depends on PACE or admission-refund code. `fees.py` comments mention AFA scholarship
  data on invoices but only reads Fee Invoice.

---

## 1. Fees & Payments — `/student-portal/fees`

`www/student-portal/fees.html` (1606 lines) + `fees.py` (1108 lines). Gateway JS: `public/js/portal_payment_gateway.js`
(loaded by `_base.html:1359`, `SlcmGateway.handleReturn()` on every page load).

### 1.1 Features (parity checklist)

Header
- Title "Fees & Payments"; **Academic Year** select (only when >1 year; "All academic years" option) or static label.
  Filters every list client-side (`data-ay`); hint text "Summary figures and outstanding dues cover all academic years…".
- Print-only line "Fee summary for {name} ({id}) · printed {date}".

Student card
- Photo (fallback icon on broken image), name, status dot (Active / Graduated / Alumni / other), meta line
  (programme | own term | Batch), facts: Enrollment No., Academic Year, Programme; badge **Pending** / **No Dues** (`has_any_dues`).

Notices
- Load error ("Could not load fee data" + Retry).
- **Invoices pending** (SM fallback: no invoices yet, SM figures shown).
- **Scholarship applied** (SM scholarship > invoice scholarship): "Scholarship of ₹X applied… outstanding ₹Y after deduction (₹Z invoice balance)… use Pay Outstanding".
- **Payment record note** (overpaid: balance shown ₹0).
- Empty state "No fee details yet".

Summary card (`#sp-demand-ledger`)
- Meta: N pending | N overdue | X% settled (demands) | ₹ credit available (Student Credit Notes).
- Four drill-down mini cards (popup with Academic / Non Academic split): **Total Levied** (count of charges),
  **Settled**, **Scholarship** (Academic only), **Outstanding** (overdue/pending/all clear) with **Pay All · ₹total** button
  (every unpaid non-exam Fee Demand). Popup lists each charge (component, sub, due date, amount) and its own Pay All.
- Filter chips: Type (All / Academic / Non Academic), Status (All / Pending / Overdue / Paid), "Show" chips for
  sub-rows (payments / refunds / scholarships).
- Charges table (`charge_rows`, grouped by Academic / Non Academic): Component (+ expand toggle with count of detail rows),
  sub-label, Due Date (+ "Nd overdue"), Amount, Scholarship, Outstanding, **Invoice PDF** (Fee Demand invoice or
  Fee Invoice), Paid, Status badge, **Receipt** (Fee Receipt / Re-exam receipt / Transcript receipt / Improvement receipt;
  combined-receipt aria label). Detail sub-rows: payment / refund / scholarship lines with their own receipt links.
  "View All / Show Less" + fixed-height scroll box; "No fees match these filters".
- **Programme fees due** bar: "₹X programme fees due" + **Pay Outstanding · ₹X** (trust modal → `ensure_invoice_and_create_order`)
  when a gateway is ready; else **Pay at Counter** (info modal, `enable_counter_payment_fees`); else "Visit the Bursar's Office".
- Without an online gateway Pay All shows a toast "Online payment unavailable".

Support strip: **Print Summary** (`window.print`, expands every row first), **Help & Support** link.

Modals / overlays: Pay All "Payment Summary" bottom sheet (items + total, Cancel / Proceed); "Secure Payment" trust modal
(amount, badges — always says Razorpay); "Pay at Counter" modal (amount, Bursar's Office text); split-gateway chooser
(`SlcmGateway.chooseSplit`); blocking overlay; toasts; one-payment-at-a-time lock on every `[data-pay]` button.
Easebuzz return: `?payment_ref=` → `SlcmGateway.handleReturn` polls `get_payment_result` up to 5× and reports
success / duplicate (refund) / received / cancelled / failed / pending.

### 1.2 Data

`get_context` (fees.py:9-760) — all reads use `get_all(..., ignore_permissions=True)` scoped by the session's own Student Master
(`_get_student_name` fees.py:1023: `user`, then `email`, then `official_email_id`):
- Student Master fee fields (total_program_fee, discount_amount/scholarship_amount, total_paid_amount, net_program_fee,
  fee_payment_status) → derived status; Fee Structure + its components for the student's nationality (fees.py:107-131, **not rendered**).
- Fee Invoices (fees.py:135) → per invoice: Fee Payment Entry rows + Fee Payment.reference_number per row, Integration Requests
  not Pending/Queued (failed/cancelled attempts), submitted Fee Payments with receipts, invoice Fee Component Child rows.
- Hero figures: SM fallback when no invoices; else invoice aggregate minus unapplied scholarship (fees.py:333-409).
- Fee Receipts (Active), Fee Concessions (+ approver full name), Fee Demands minus unpaid exam demands
  (`portal_charges.is_unpaid_exam_demand`), demand analytics, Fee Refunds (+ approver name, masked account, demand paid amount),
  Student Credit Notes, Re Exam Registrations (Registered), Hostel Fines, `payment_enabled` (Razorpay or Easebuzz ready),
  payer name/email, current enrollment + academic log.
- `_build_view_model` (771-981): invoice display fields, summary rows, `portal_charges.charge_rows / charge_cards /
  demand_type_cards / has_outstanding_dues / re_exam_and_fine_rows`, payment history, academic years.

Endpoints called by the page (all `@frappe.whitelist()` with **no `methods`, no type hints**; all owner-checked through
`_require_student` student_payment.py:180 unless noted):

| Call | Backend | Ownership / checks |
|---|---|---|
| Pay Outstanding | `student_payment.ensure_invoice_and_create_order` :459 | latest unpaid own invoice, else **mints one** from SM (`_create_invoice_from_sm` :306); amount = `_effective_invoice_outstanding` :101; `checkout_guard` |
| Razorpay success | `confirm_fee_payment` :571 | owned invoice + FOR UPDATE, local HMAC, `verify_order` (intent student/flow/invoice), anti-replay, `lock_intent`, `record_invoice_payment` (capped at order amount) |
| Razorpay dismiss | `cancel_fee_payment` :2233 | owned invoice; **IR not checked** |
| Razorpay payment.failed | `mark_payment_failed` :2336 → fallback `sync_payment_status` :2455 | owned invoice; **IR and payment_id not checked** |
| Refresh card | `get_invoice_summary` :2704 | owned invoice |
| Pay All | `create_bulk_demand_payment_order` :904 | each demand owned, payable; total server-side; split per gateway; `_refuse_exam_fees`; `checkout_guard` |
| Pay All success | `confirm_bulk_demand_payment` :1066 | HMAC, `verify_order` (names ⊆ intent), `lock_intent`, idempotent on payment id, `cap_fee_payment` |
| Pay All dismiss | `cancel_bulk_demand_payment` :1213 | names **not owner-checked** (only logged), IR not checked |
| Pay All failed | `mark_demand_payment_failed` :2722 | demands owner-filtered; IR not checked |
| Easebuzz return | `easebuzz_payment.get_payment_result` :245 | intent.user == session user (or System Manager) |
| PDFs (GET links) | `student_portal.download_fee_invoice` :517, `download_fee_receipt` :550, `download_fee_demand_invoice` :600, `download_re_exam_receipt` :698, `download_improvement_exam_receipt` :778, `download_transcript_receipt` :851 | each checks owner (+ paid status for exam/transcript receipts) |

Present in JS but **no caller in the template** (dead, see §5): `create_payment_order` :405, `create_demand_payment_order` :665,
`confirm_demand_payment` :1254, `cancel_demand_payment` :780, `create_re_exam_payment_order`/`confirm_re_exam_payment` from this page.

Payment path (Razorpay): order via `payments` app `controller.create_order` → Integration Request (Queued) → `attach_intent`
stores {flow, order_id, student, amount, user, refs} on IR.data → Razorpay popup → browser `confirm_*` (HMAC + `verify_order`
+ row lock on IR) → Fee Payment (submitted) → Fee Receipt. **Reconciliation**: scheduler `razorpay_reconcile.reconcile_pending`
(every 15 min, IR not Completed, 10 min–3 days old) books captures whose confirm never arrived; hourly `record_unbooked_captures`
turns captured-but-unbooked payments (duplicates, cancelled charges) into unapplied SLCM Payment Requests for refund.
Easebuzz: `start_checkout` stores the intent on an IR named by txnid → hosted page → POST `complete` (surl/furl, guest, hash-verified)
and `webhook` → `_settle` (row lock, idempotent) → redirect to the stored return path with `?payment_ref=` → page polls
`get_payment_result`; `reconcile_pending` (scheduler) asks Easebuzz about open checkouts. Gateway per charge is configured,
never chosen by the payer (`payment_gateway.py`): Fee Demand → Fee Component; invoice → Fee Structure else components;
re-exam/improvement → Course Setting (default Easebuzz); transcript → Transcript Fee Settings. Charges on different gateways
come back as `{"status":"split"}` and are paid one gateway at a time. **Counter payment** on this page is information only
(no server call). Return paths accepted by Easebuzz: `easebuzz_payment._RETURN_PATHS` (`/student-portal/fees`, `/re-exam`,
`/results`, `/transcript-request`, `/support`, `/parent-portal/fees`) — **the SPA must keep these URLs or update that list.**

### 1.3 Settings used
`enable_counter_payment_fees` (fees.html:536, UI only). `menu_fees` and `show_fee_summary` are **not** read by the page.
Gateway readiness: Razorpay Settings.api_key, Easebuzz Settings.enabled + merchant_key. Receipt print formats are hard-coded
(see §6). Fee-reminder fields are used only by `slcm/fee/scheduler.py` (§6).

---

## 2. Fee Certificate — `/student-portal/fee-certificate`

`fee-certificate.html` (190 lines) + `fee_certificate.py` (68 lines), API `api/fee_certificate.py` (128 lines).

### 2.1 Features
- Title; error banner (prints `portal_error`); empty states "no purposes configured" / "no academic years".
- **Academic Year** select (years from the student's batch start, newest first; default = current year).
- One card per purpose (Fee Certificate Settings `get_purpose_options`): icon by certificate type (Single Year Fee Receipt /
  Multi Year Fee Structure / other), purpose title, description; if `require_full_payment` and outstanding > 0 →
  locked notice "Available once your fees are fully paid. Outstanding ₹X"; else **Download PDF**.

### 2.2 Data
- `get_context`: `get_purpose_options()`, `outstanding_fee(student)` (sum of non-cancelled Fee Demand outstanding),
  `student_academic_years`, `default_academic_year`.
- Download PDF → `fee_certificate.generate_certificate(purpose, academic_year)` :10 (validates year ∈ student's years,
  purpose ∈ options, full-payment rule; creates or reuses Fee Certificate Request, `db_set status=Generated`, commit)
  → browser navigates to `download_certificate?name=` :58 (owner + not Cancelled + full-payment rule; staff-uploaded PDF
  wins over the generated one via `fee_certificate_request.certificate_file`). Both: no `methods`, no type hints.

### 2.3 Settings
Fee Certificate Settings (purposes, certificate type, require_full_payment). No Student Portal Settings field.

---

## 3. Re-Exam — `/student-portal/re-exam`

`re-exam.html` (1103 lines). **Live controller `re_exam.py`** (203 lines, 2026-11-04). `re-exam.py` (314 lines, 2026-11-12) is
**never loaded** but holds the newer logic the template expects.

### 3.1 Features (as the template is written)
- Redirect to `/student-portal` when `enable_re_exam_menu` = 0 (live controller only).
- Error banner (prints `portal_error` = `str(exc)`); "No student record".
- **Congratulations** card when no eligible course.
- Summary strip "Courses eligible for Re-Exam - N".
- One card per eligible course: term eyebrow, course name, exam name, icon; Grade Received; Total Marks;
  **Re-Exam Fee** (₹ / "No fee required" / "Not announced"); **Registration Deadline** (from–to, countdown pill
  "Closing Today! / Closes Tomorrow / N days left", status pill Deadline Passed / Registration Open / Upcoming, or "Due: …").
- Footer states: **Registered & Paid + Download Receipt**; **Payment Processing… + Refresh** (Payment Initiated);
  **Payment Cancelled + Retry – Pay ₹X**; **Pay at Counter** (Pending: "Visit admin office with ₹X cash");
  registered-other + **Pay ₹X**; "not allowed" (override); "Registration not open yet"; **Deadline Passed** (disabled);
  **Pay Online ₹X** + **Pay at Counter (Cash)** (`enable_counter_payment_re_exam`); **Register (Free)** (confirm dialog).
- Modals: Pay-at-Counter confirm (course, amount, "slot reserved only after cash is received"); processing overlay; toasts.
- `localStorage['rx_paid_courses']` re-applies "Registered & Paid" after reload until the server renders a receipt link.
- Easebuzz redirect + return handling (base `handleReturn`).

### 3.2 Data
Live `re_exam.py:get_context`: Student Course Marks with a grade → per row: Course Schema Assignment grade schema (fallback any
plan), failed grades (`Grading Schema Component.failed`), `reexam_attempts.latest()` (re-exam until pass), Re Exam Student
Override, Re Exam Course Setting (fee, deadline_from/to), Exam Plan, Course name. Builds `failed_courses` with
exam_plan, exam_name, term, course, course_name, grade, total_marks, re_exam_fee (setting), deadlines, deadline_passed/active,
has_setting, is_allowed. **Does not set** `registration_name`, `registration_status`, `payment_status`, `is_paid`,
`is_registered`, `days_remaining` — all used by the template (re-exam.html:428, 484-546).
Dead `re-exam.py` additionally: loads all the student's registrations once (paid > non-cancelled), uses
`Grading Schema Reexam Criteria` before failed grades, date-safe deadlines, `days_remaining`, fee from the registration
(what checkout charges), sorts by deadline, and logs access; it lacks the `enable_re_exam_menu` redirect.

Endpoints:

| Call | Backend | Checks |
|---|---|---|
| Pay Online / Retry | `student_payment.create_re_exam_payment_order(exam_plan, course)` :1544 | setting exists, `deadline_to` not passed, fee > 0, override not false, not Paid/Refunded/Cancelled; creates registration (Registered/Pending), sets Payment Initiated, commits; Easebuzz or Razorpay (`attach_intent` flow `re_exam`) |
| Razorpay success | `confirm_re_exam_payment` :1654 | owner, HMAC, `verify_order`, amount ≥ fee; fetches Razorpay payment details; creates Re Exam Payment Log; sets Paid; **no `lock_intent`** |
| Razorpay dismiss | `cancel_re_exam_payment` :1824 | owner; Payment Initiated → Payment Cancelled |
| Razorpay failed | `mark_exam_payment_failed(kind=re_exam)` :1795 | owner; only from Payment Initiated; records failure on SLCM Payment Request when `pay_…` id |
| Register (Free) | `student_portal.initiate_re_exam_registration` :1824 | setting exists, `deadline_to`; **no fee, override or eligibility check** |
| Pay at Counter | `student_payment.register_re_exam_for_cash` :2640 | setting, `deadline_to`, override; **no counter-setting or eligibility check** |
| Receipt | `student_portal.download_re_exam_receipt` (GET) :698 | owner + Paid/Captured |
| Easebuzz return | `easebuzz_payment.get_payment_result` | payer only |

Receipt print format: `Student Portal Settings.re_exam_receipt_print_format`, else "Re Exam Receipt" (`_send_re_exam_receipt` :756).
Counter payments are marked Paid by the exam office on the desk ("Re Exam admin page"); the portal only creates the Pending registration.
Re-exam fees are also listed (paid ones, with receipt) on the Fees page; their unpaid Fee Demands are hidden there and refused
by fee checkouts (`_refuse_exam_fees`), so exam fees are paid only here / on Results.

Improvement exam (UI on the **Results** page, `results.html:1273-1354`; backend shared, audited here):
`create_improvement_exam_payment_order` :1919 (CGPA rule `check_improvement_cgpa_eligibility`, setting, deadline_to,
registration_limit, creates registration, Payment Initiated, commit), `confirm_improvement_exam_payment` :2026,
`cancel_improvement_exam_payment` :2158, `mark_exam_payment_failed(kind=improvement)`,
`student_portal.initiate_improvement_exam_registration` :1904 (free/counter), `download_improvement_exam_receipt` :778
(print format `improvement_exam_receipt_print_format`, else "Improvement Exam Receipt").

### 3.3 Settings
`enable_re_exam_menu` (live controller redirect), `enable_counter_payment_re_exam` (template only), `re_exam_receipt_print_format`.
`enable_improvement_exam_menu`, `enable_counter_payment_improvement` are **read nowhere** (Results page ignores them).
Per-course: Re Exam Course Setting (fee, deadline_from/to, payment_gateway), Re Exam Student Override.

---

## 4. Transcript Request — `/student-portal/transcript-request`

`transcript-request.html` (1285 lines) + `transcript_request.py` (144 lines), API `api/transcript_request.py` (951 lines).
Sidebar `active_page = "documents"`.

### 4.1 Features
- Hero: title, "Official Academic Records" badge, KPIs **Total Requests / Pending / Ready to Download**.
- Warning "No published results found" (submit buttons disabled).
- **New request form**: Transcript Type (only allowed types; "Final Transcript" shown as "Provisional Transcript",
  "— Graduation only" when restricted; Consolidated Marksheet; Duplicate; Digital (PDF)), Delivery Mode
  (Soft Copy / Hard Copy / Both), Purpose (required, maxlength 300). Copies fixed at 1, urgency fixed Normal.
- Sidebar: **Fee Summary** (transcript fee, urgent surcharge, tax %, total; "Secured by Razorpay", "Receipt emailed") +
  **Review & Pay Securely** — or "No Payment Required" + **Submit Request**. Mobile CTA duplicate.
- **My Transcript Requests**: per request type chip, ID, status badge, **Download** (Generated/Delivered),
  **Pay ₹X** (Payment Pending), **Cancel** (Draft/Payment Pending), timeline (Draft → Payment → Submitted → Under Review →
  Approved → Generated → Delivered), meta (date, delivery, fee + payment status badge, gateway status, Txn id, purpose),
  rejection reason. Empty state.
- Help & Support (processing days, payment text, download text).
- Payment modal states: Order Summary → Creating → Verifying → Success (payment id) / Failed (Try Again).

### 4.2 Data
`get_context`: Transcript Fee Settings (with hard-coded defaults), own Transcript Requests (`get_all ignore_permissions`),
pending/ready counts, published-results count, `current_cgpa` (**not rendered**).

| Call | Backend :line | Checks |
|---|---|---|
| Submit | `transcript_request.create_request` :250 → `_create_request` :308 | valid + allowed type, graduates-only rule, one open request per type; fee computed by controller `_apply_fee_settings` (`transcript_request.py` doctype :110); **no published-results check**; commit; submission email |
| Proceed to Pay | `initiate_payment(request_name, gateway_aware=1)` :411 | owner, payment_required, not Paid/Cancelled; Easebuzz (`start_checkout` flow `transcript`) or Razorpay order (receipt = request) + `attach_intent`; commit |
| Razorpay success | `confirm_payment` :538 | owner, HMAC (`controller.verify_signature`), `_order_belongs_to` (current order or an earlier intent of this request), payment id not used elsewhere → `mark_request_paid` :612 (row lock, cancelled/duplicate → unapplied for refund, email, **auto-approve generates the transcript**) |
| Dismiss | `cancel_payment_attempt` :519 | owner |
| Failed | `record_payment_failure` :696 | owner; records failure on SLCM Payment Request when `pay_…` id |
| Cancel | `cancel_request` :840 | owner, Draft/Payment Pending |
| Download | `download_my_transcript` (GET) :852 | owner, Generated/Delivered, Student Transcript exists |
| Receipt (Fees page) | `student_portal.download_transcript_receipt` :851 | owner, paid; print format "Transcript Fee Receipt" |

Reconciler recorder `razorpay_reconcile.record_transcript_payment` (checks captured ≥ fee; the browser confirm does not).

### 4.3 Settings
Transcript Fee Settings: enable_payment, allow_* per type, *_fee, urgent_fee, tax_percentage (UI only), currency,
free_requests_per_student (**unused**), auto_approve_interim/final, restrict_final_to_graduates, notify_on_*,
max_processing_days, payment_gateway. `menu_transcript_request` is not read by the page.

---

## 5. Bugs and gaps

### Serious

| # | Problem | Where | Failure scenario |
|---|---|---|---|
| S1 | **Exam registration endpoints do not check that the student may sit the exam, the opening date, the block override or the counter switch.** Any student can create a "Registered" re-exam / improvement registration (Pending payment) for any exam plan + course that has a Course Setting and a schema. The "free" endpoint accepts paid courses, so it is a counter registration even when counter payment is switched off, and it skips the override, so an exam-office block is bypassed. `deadline_from` is never enforced, so registration works before the window opens. | `api/student_portal.py:1824 initiate_re_exam_registration`, `:1904 initiate_improvement_exam_registration`; `api/student_payment.py:2640 register_re_exam_for_cash`, `:1544 create_re_exam_payment_order`, `:1919 create_improvement_exam_payment_order`; `ReExamRegistration.validate` only rejects a course already passed (`reexam_attempts.has_passed` is False for a course never taken) | POST `initiate_re_exam_registration` with `exam_plan=EP-X&course=C-Y` for a course the student never took or was blocked from → a Registered, unpaid re-exam on the exam-office lists / hall ticket. |
| S2 | **"Pay Outstanding" can charge far less than is owed.** `_effective_invoice_outstanding` subtracts the programme-level `Student Master.discount_amount` minus *this* invoice's scholarship from *each* invoice. Term invoices from Student Fee Assignment carry `scholarship_amount = 0`, so every term invoice is reduced by the whole programme scholarship. The button label also shows the total across all invoices while the order charges only the newest unpaid invoice. Parent payments share the helper. | `api/student_payment.py:101-107`, `:459-567` (`ensure_invoice_and_create_order`, picks one invoice at :471-482), `:2965` (parent); `fees.html:884-901` | Programme scholarship ₹60,000, three ₹1,00,000 term invoices → each term is charged ₹40,000; ₹1,20,000 under-collected, and each invoice then shows ₹60,000 still outstanding. |
| S3 | **The live Re-Exam page never shows registration or payment state.** `re_exam.py` (loaded) does not build `is_paid`, `registration_name`, `payment_status`, `is_registered`, `days_remaining`; the newer `re-exam.py` that does is never imported. Paid, counter-pending and in-flight courses all show "Pay Online" again; no receipt link from the server; the countdown never shows; the fee shown is the Course Setting fee, not the registration fee checkout charges; `Grading Schema Reexam Criteria` is ignored, so the list of eligible courses can be wrong. A student whose UPI/Easebuzz payment is still pending clicks Pay again: `checkout_guard` never blocks the payer's own retry → a second capture, later refunded by Finance. | `www/student-portal/re_exam.py` vs `re-exam.py:59-236`; `re-exam.html:484-560`; `fee/checkout_guard.py:77` | Student pays online, page reloads still showing "Pay Online ₹X"; only the `localStorage` overlay (same browser only) hides it. |
| S4 | **Every write accepts GET, so it can be triggered cross-site without CSRF.** None of the 35 `student_payment` endpoints, the 11 transcript endpoints, `initiate_*_registration` or `generate_certificate` set `methods=["POST"]`; most commit themselves. | `api/student_payment.py` (all), `api/transcript_request.py:228-851`, `api/student_portal.py:1823,1903`, `api/fee_certificate.py:10` | A link on another site opens `/api/method/slcm.api.student_payment.register_re_exam_for_cash?exam_plan=…&course=…` or `transcript_request.cancel_request?request_name=TR-…` in the signed-in student's browser (SameSite=Lax sends the cookie on top-level GET). |

### Medium

| # | Problem | Where | Failure scenario |
|---|---|---|---|
| M1 | **Integration Request is taken from the client and never tied to the caller.** Six endpoints set any IR to Cancelled / Failed (and its `payment_id`); `sync_payment_status` takes a client `payment_id`, asks Razorpay about it and writes that status to the student's invoice, Student Master and the IR (captured → IR **Completed**, which removes it from `reconcile_pending`; refunded → SM "Refunded"). | `student_payment.py:796-803, 1230-1237, 2291-2304, 2367-2381, 2473-2544, 2606-2615, 2759-2769` | Student passes an old captured `pay_…` id: own invoice shows "Captured", the open order's IR becomes Completed and a later real capture is only caught by the hourly unbooked-capture job as a refund. IR names are random hashes, so cross-student abuse needs a leaked name. |
| M2 | **The Fees page writes on GET.** It rewrites `Student Master.fee_payment_status` ("auto-heal") and back-fills `fee_structure / total_program_fee / discount_amount / net_program_fee / outstanding_balance` from the current Fee Structure. On a normal GET these are rolled back (silent no-op every load); if anything in the request commits they stick — a display page changing financial fields. | `fees.py:36, 88-97, 1043-1096` | Fee Structure edited after admission → the next fees page load re-prices a student whose `total_program_fee` was 0, if the request commits. |
| M3 | **A student click mints financial records.** With no unpaid invoice, `ensure_invoice_and_create_order` creates a Fee Invoice from SM fields, a *submitted* Fee Payment "Bank Transfer" for `total_paid_amount`, and a "Program Fee" Fee Component if missing, all `ignore_permissions` + commit, before `checkout_guard` runs (no lock) — two quick clicks / two tabs mint two invoices. A stale SM `total_paid_amount` after all invoices are paid mints a new bill. | `student_payment.py:281-303, 306-399, 484-497` | Two tabs → two "Program Fee" invoices for the same programme fee. |
| M4 | **Exam payment confirms are not serialised with the reconciler and ignore cancellation.** `confirm_re_exam_payment` / `confirm_improvement_exam_payment` do not call `lock_intent` and do not check `status == Cancelled`; payment logs have no unique key on `razorpay_payment_id`. | `student_payment.py:1654-1791, 2026-2154`; `razorpay_reconcile.py:312-353` | Browser confirm and the 15-minute reconciler run together → two Re Exam Payment Logs for one payment; a registration cancelled by the office is set back to Paid. |
| M5 | **Fee Certificate "fully paid" rule counts only Fee Demands.** Unpaid programme Fee Invoices and hostel fines without a demand are ignored. | `api/fee_certificate.py:76-96` | Student with an unpaid term invoice downloads a "fees fully paid" certificate. |
| M6 | **Transcript fee and eligibility rules are only in the browser.** No published-results check on `create_request` (button disabled only), yet payment auto-generates the transcript (interim auto-approve on by default); tax % is added in the UI but never charged; fees default to ₹300/1000/500/150 in the UI when the setting is 0 while the server charges 0 → `payment_required=1, fee_amount=0` and the order fails (request stuck in Payment Pending); `free_requests_per_student` is never applied; the browser confirm does not check captured ≥ fee (the reconciler does). | `api/transcript_request.py:308-402, 538-586`; doctype `transcript_request.py:110-131`; `transcript-request.html:1001-1023` | Student without published results POSTs `create_request`, pays → transcript generated. |
| M7 | **Settings that are only cosmetic.** `enable_re_exam_menu` only redirects the page (APIs keep working); `menu_fees` / `menu_transcript_request` are not checked by the pages; `enable_counter_payment_re_exam` only hides a button (see S1); `enable_improvement_exam_menu` and `enable_counter_payment_improvement` are read nowhere. | `re_exam.py:11-14`, `student_portal_settings.py:210-222` | Admin switches Re Exam off; `create_re_exam_payment_order` still registers and charges. |
| M8 | **Student resolution by email.** `_require_student` / `_get_student_name` match the session user against `Student Master.user`, then `.email`, then `.official_email_id`, with no Student role check. If a Student Master's `email` is a parent's or staff member's login email, that user acts as the student on every page and payment API. | `student_payment.py:180-193`, `fees.py:1023`, `re_exam.py:173`, `transcript_request.py:66`, `fee_certificate.py:122` | Parent whose email was entered as the student's email logs in → can register exams / cancel requests as the student. |
| M9 | **N+1 queries.** Fees: per invoice 5 queries + one per payment row (`fees.py:230-326`), one per concession/refund approver and demand (`:459-463, 607-619`), per re-exam course name (`:671`), plus `portal_charges`. Re-Exam: per marks row schema, grades, `latest()` → `course_attempts` (per attempt: term, schema, marks entries, registration), override, setting, plan, course (`re_exam.py:58-158`). | as listed | Student with many courses / attempts → slow page. |
| M10 | **Pay All does not mark demands in flight**, and `checkout_guard` never blocks the same user, so two tabs (or Pay All then Back) create two orders for the same demands; the second capture becomes a refund. | `student_payment.py:904-1062`, `checkout_guard.py:77` | Student pays twice; Finance refunds. |

### Minor

- Unescaped output (autoescape off): fee component / description / hostel-fine reason / course names in `fees.html` (e.g. :701, :822-823);
  transcript `purpose` (student-entered, self only) and `rejection_reason` (`transcript-request.html:770, 777`);
  re-exam `onclick="rxPay('{{ fc.exam_plan }}', '{{ fc.course }}', '{{ fc.course_name | replace("'", "\\'") }}' …)"` (`re-exam.html:538-561`). Fixed by Vue if no `v-html`.
- `str(exc)` shown to users: `re-exam.html:339`, `fee-certificate.html:21`. Transcript page sets `portal_error` but never shows it (blank page on error).
- Trust modal and transcript help text always say "Razorpay" even for Easebuzz charges (`fees.html:957-981`, `transcript-request.html:595-602, 820`).
- `cancel_bulk_demand_payment` logs "Payment Cancelled" for any demand names sent (not owner-checked); all cancel/fail endpoints append Student Fee Payment Log rows on every call (unbounded log spam) (`student_payment.py:1239-1248, 805-816, 2310-2320`).
- `create_payment_order` charges the raw invoice outstanding while `ensure_invoice_and_create_order` / parent path charge the scholarship-adjusted amount (`:405-455` vs `:509`).
- `confirm_fee_payment` takes `FOR UPDATE` on the invoice, then `lock_intent` commits and releases it (`:584`, `razorpay_reconcile.py:76`).
- `download_fee_invoice` serves Cancelled invoices (`student_portal.py:517-546`).
- `download_certificate` loads the document before the owner check (existence oracle via DoesNotExist vs Permission) (`fee_certificate.py:62`); `generate_certificate` hard-codes `has_scholarship: 1` and re-stamps `Generated` on every click (`:47, :53`).
- Improvement `registration_limit` count-then-insert race (`student_payment.py:1974-1981`, `student_portal.py` initiate).
- `create_re_exam_payment_order` passes `registration=None` to `checkout_guard` for a first registration, so the guard checks nothing (`:1579-1580`).
- Transcript `num_copies` / `purpose` length not bounded server-side; `initiate_payment` has no checkout guard (two tabs → duplicate capture → refund).
- Re-Exam `localStorage['rx_paid_courses']` overlay is never cleared on the live controller (no server receipt link) and can show "Registered & Paid" for a payment later refunded (`re-exam.html:666-712`).
- `_portal_return_path` relies on the `Referer` path to pick the Easebuzz return page (`student_payment.py:126-135`); keep SPA URLs identical.
- No type hints on any whitelisted method here (Frappe argument validation off).

---

## 6. Settings reference

| Field (Student Portal Settings) | Used by | Note |
|---|---|---|
| `enable_counter_payment_fees` (default 1) | `fees.html:536` | info modal only; shown only when no gateway is ready |
| `enable_counter_payment_re_exam` (1) | `re-exam.html:551, 575` | UI only (S1) |
| `enable_counter_payment_improvement` (1) | nothing | dead setting |
| `enable_re_exam_menu` (1) | `re_exam.py:11` | page redirect only |
| `enable_improvement_exam_menu` (1) | nothing | dead setting |
| `re_exam_receipt_print_format` | `student_portal.py:756` | fallback "Re Exam Receipt" |
| `improvement_exam_receipt_print_format` | `student_portal.py:830` | fallback "Improvement Exam Receipt" |
| `menu_fees`, `menu_transcript_request`, `show_fee_summary` | sidebar / parent portal | not enforced by the student pages |
| `enable_fee_reminders`, `reminder_sender_name`, `reminder_from_email`, `enable_7day_reminder` + `reminder_7day_template`, `enable_1day_reminder` + `reminder_1day_template`, `enable_overdue_notice` + `overdue_notice_offset` + `overdue_notice_template` | `slcm/fee/scheduler.py:26-66` | email reminders only; nothing for the SPA |

Hard-coded print formats: Fee Payment receipt "Fee Payment Receipt - Student Copy"; orphan Fee Receipt via `_generate_demand_receipt_pdf`;
Fee Invoice → Fee Structure `receipt_print_format` else "Fee Invoice Receipt"; Fee Demand "Fee Demand Invoice"; Transcript "Transcript Fee Receipt".

---

## 7. Dead code

- **`www/student-portal/re-exam.py`** — never imported (hyphen). Contains the logic the template needs (S3); merge into the rebuild API, then delete.
- **`www/student-portal/fees_clean.html`** (8384 lines, five copies of an old fees page, student payment JS) and
  **`fees_rebuild.html`** (2003 lines, old parent-portal fees page calling `parent_*` payment methods). No references anywhere,
  but both are **still routable** as `/student-portal/fees_clean` and `/student-portal/fees_rebuild` (no controller, empty data).
- `fees.html` JS with no caller: `spInitiatePayment` (trust type `invoice`), `spPayDemand` (trust type `demand`),
  `spInitiateReExamPayment`, `spRefreshInvoices`, `spfToggle`, `spfShowTab`, `spfToggleDetails`, `spfTab` + tab keyboard handler,
  `data-reexams` reads, references to `#spf-inv-table / #spf-ph-table / #spf-dm-table / #sp-sm-pay-btn-empty / #sp-refresh-inv-btn`.
  Endpoints then unused by the student UI: `create_payment_order`, `create_demand_payment_order`, `confirm_demand_payment`,
  `cancel_demand_payment` (check the parent/helpdesk callers before removing).
- `fees.py` context built but never rendered: fee structure + `fs_components`, `current_enrollment`, `payable_invoices`,
  `programme_overdue*`, `demand_outstanding / reexam_due_total / fines_due_total / other_outstanding`, `paid_pct`,
  `demand_type_cards`, `overdue_demands`, all `da_*` except `da_pct`, `sm_total_fee`, `sm_fee_status`, `invoice_count`,
  `primary_concession_type`, `all_transactions` (only feeds `payment_history`, itself only used as a flag).
  `transcript_request.py` builds `cgpa` (unused). `fee-certificate` none.
- Settings never read: `enable_counter_payment_improvement`, `enable_improvement_exam_menu`; Transcript Fee Settings `free_requests_per_student`.

---

## 8. Reuse for the Vue rebuild

- **`public/js/portal_payment_gateway.js` (`window.SlcmGateway`)** as-is: `isRedirect / redirect` (Easebuzz hosted page),
  `isSplit / chooseSplit` (per-gateway split), `handleReturn` (or the Vue `reportReturn`).
- **`frontend/src/parent_portal/composables/usePayment.js`**: generalise to take a payment-API adapter instead of `student()`.
  Reusable as-is: busy/overlay state (one payment at a time), `loadRazorpay`, `checkoutOptions` (themed, prefilled),
  `viaHostedCheckout`, split handling, confirm/duplicate messages, failed/dismiss handling, `reportReturn` polling.
  Add flows the parent never had: Pay Outstanding (`ensure_invoice_and_create_order`, after S2 is fixed), re-exam,
  improvement exam (with cancel → `cancel_*_exam_payment`, failed → `mark_exam_payment_failed`), transcript
  (`initiate_payment` / `confirm_payment`, `razorpay_key` / `razorpay_order_id` field names differ), counter registration.
- **`api/parent_portal.get_fees`** (`methods=["GET"]`, JSON shaping via `_charge_row`, `pay_all`, notices, counts, cards)
  is the model for a student `get_fees`. **`parent_portal/fees.py`** is a near copy of student `fees.py` without the GET writes —
  build one shared fee view-model (e.g. `slcm/fee/portal_fees.py`) for both portals and drop the unused fields above.
- `slcm/fee/portal_charges.py` (`charge_rows`, `charge_cards`, `re_exam_and_fine_rows`, `transcript_and_improvement_rows`,
  `has_outstanding_dues`) is already shared.
- Student-side download endpoints (`download_fee_invoice/receipt/demand_invoice/re_exam/improvement/transcript_receipt`) already exist and are owner-checked.
- Server work the rebuild needs regardless of UI: S1, S2, S4 (add `methods=["POST"]` + type hints; reads `methods=["GET"]`),
  M1 (bind IR to the caller's intent), M2/M3 (no writes on read, no invoice minting from the portal), M4 (`lock_intent`),
  and keep the SPA URLs in `easebuzz_payment._RETURN_PATHS` and `_TRANSCRIPT_RETURN_PATHS`.

Counts: **S 4 · M 10 · m 15.**
