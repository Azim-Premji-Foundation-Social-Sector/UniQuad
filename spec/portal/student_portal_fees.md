# Student Portal (Vue) — Fees area: Fees & Payments, Fee Certificate, Transcript Requests

Converted 2026-12-07 from the Jinja pages `www/student-portal/{fees, fee-certificate, transcript-request}`.
Every payment flow uses the same server methods and arguments as before. Audit of the old pages:
[student_portal_audit/fees_exams.md](student_portal_audit/fees_exams.md).

| Page | Route | Vue | Builder | Read API (GET) | Page key |
|---|---|---|---|---|---|
| Fees & Payments | `/student-portal/fees` | `pages/Fees.vue`, `components/fees/*` | `slcm/student_portal/fees.py` | `slcm.api.student_portal_fees.get_fees` | `fees` (`menu_fees`) |
| Fee Certificate | `/student-portal/fee-certificate` | `pages/FeeCertificate.vue` | `slcm/student_portal/fee_certificate.py` | `…get_fee_certificate` | `fee_certificate` (`menu_fees`) |
| Transcript Requests | `/student-portal/transcript-request` (not in the menu) | `pages/TranscriptRequest.vue`, `components/transcript/*` | `slcm/student_portal/transcript_request.py` | `…get_transcript_requests` | `transcript_request` (`menu_transcript_request`) |

Every read starts with `require_student(section=…)`: guests, users without the Student Portal role or a
Student Master, and pages switched off in Student Portal Settings are refused. The student is never taken
from the request. Frontend: `services/fees.js` names every endpoint; `composables/useFeePayments.js`
drives fee payments on top of the shared `composables/useCheckout.js`; `utils/fees.js` holds pure helpers.

## Fees & Payments

Shows (same figures and rules as the old page; the Summary rows and cards come from
`slcm/slcm/fee/portal_charges.py`, shared with the Parent Portal):

- Academic Year select (when the student's fee records span more than one year) filtering the charge list;
  print-only "Fee summary for … · printed …" line.
- Student card: photo, name, status, programme | term | batch, Enrollment No., Academic Year, Programme,
  **Pending / No Dues** (`has_outstanding_dues`).
- Notices: invoices pending (Student Master figures), scholarship not yet on the invoice, overpayment.
- Summary: N pending | N overdue | X% settled | ₹ credit available; Total Levied / Settled / Scholarship /
  Outstanding tiles, each opening its Academic / Non Academic split; **Pay All** (every unpaid non-exam
  Fee Demand); Type / Status filters; every charge (demands, programme invoices, paid re-exam,
  improvement and transcript fees, hostel fines) with due date, amount, scholarship, outstanding,
  invoice PDF, paid, status, receipt, and its payments / refunds / scholarships underneath; an "Other" row
  for payments, refunds and credit not tied to one fee.
- Programme fees due: **Pay Outstanding · ₹X** (Secure Payment notice first), **Pay at Counter**
  (information only, `enable_counter_payment_fees`, when no gateway is ready) or "Visit the Bursar's Office".
- Print Summary, Help & Support.

Payments (`slcm.api.student_payment`, unchanged arguments):

| Action | Calls |
|---|---|
| Pay Outstanding | `ensure_invoice_and_create_order` → Razorpay → `confirm_fee_payment` (invoice from the order) / dismiss `cancel_fee_payment` / failure `mark_payment_failed`, falling back to `sync_payment_status` |
| Pay an invoice (only when several invoices are unpaid) | `create_payment_order` → the same confirm / cancel / fail calls |
| Pay All | `create_bulk_demand_payment_order` (split by gateway → `SlcmGateway.chooseSplit`, then one part at a time with `payment_gateway`) → `confirm_bulk_demand_payment` / `cancel_bulk_demand_payment` / `mark_demand_payment_failed` |
| Easebuzz | the order is a hosted checkout: redirect; the gateway returns to `/student-portal/fees?payment_ref=`, the page reports the result once (`reportPaymentReturn`) and drops `payment_ref` |

PDFs (new tab, `slcm.api.student_portal`): `download_fee_invoice`, `download_fee_demand_invoice`,
`download_fee_receipt`, `download_re_exam_receipt`, `download_improvement_exam_receipt`,
`download_transcript_receipt`.

`fees.outstanding_summary(student) -> (amount | None, count)`: the overall Outstanding card and its
overdue + pending charge count, for the dashboard; `(None, 0)` (logged) on any failure.

Not carried over: the old page's JavaScript for single Fee Demand payment (`create_demand_payment_order` …)
and re-exam payment had no button on the page (re-exam fees are paid on Re-Exam / Results; unpaid exam
demands are hidden here), and `get_invoice_summary` only refreshed a badge that a reload now covers.

## Fee Certificate

Academic Year select (the student's years from their batch start, current year preselected) and one card
per enabled purpose (Fee Certificate Settings) with its description; purposes that need full payment are
locked while Fee Demands are outstanding. **Download PDF** → `slcm.api.fee_certificate.generate_certificate`
(POST) → `download_certificate?name=`. The server repeats the full-payment check.

## Transcript Requests

Total / Pending / Ready counts; "No published results" notice (submit disabled); form (type — only the
types switched on in Transcript Fee Settings, "Provisional Transcript" for Final, "— Graduation only"
when restricted —, delivery mode, purpose, required); Fee Summary (fee of the chosen type) or "No Payment
Required"; request history with status, progress steps, date, delivery, fee + payment status, gateway
status, transaction id, purpose, rejection reason, **Download** (`download_my_transcript`), **Pay**,
**Cancel** (confirm dialog); help.

Calls (`slcm.api.transcript_request`): `create_request` (copies 1, urgency Normal) → when payment is
needed the Order Summary → `initiate_payment(gateway_aware=1)` → Razorpay → `confirm_payment` (success
dialog with payment id) / dismiss `cancel_payment_attempt` (back to the summary) / failure
`record_payment_failure` (failed dialog, Try Again); `cancel_request`. Easebuzz returns to
`/student-portal/transcript-request?payment_ref=`.

## Bugs fixed

| Old problem | Fix | Test |
|---|---|---|
| Several unpaid invoices: "Pay Outstanding · ₹total" charged only the newest invoice (less the whole unapplied scholarship) — audit S2 | each invoice gets its own Pay (`create_payment_order`, charges exactly its outstanding); with an unapplied scholarship no online payment is offered, the student is asked to contact Finance | `test_several_invoices_paid_per_row`, `test_several_invoices_with_unapplied_scholarship_wait_for_finance` |
| The page wrote Student Master (`fee_payment_status`, fee back-fill) on every GET — audit M2 | builder only reads; the back-fill still fills the figures in memory | `test_page_load_does_not_write_student_master` |
| Payment, transcript and certificate writes accepted GET (cross-site links) — audit S4 | `methods=["POST"]` on every write in `student_payment.py` (32), `transcript_request.py` (6), `fee_certificate.generate_certificate` | `test_payment_writes_are_post_only` |
| Transcript fee shown as ₹300/1000/500/150 when 0 in settings, plus a tax line never charged — audit M6 | the fee shown is the server's `_get_fee_for_type` | `test_transcript_fee_is_the_charged_fee` |
| N+1 queries per invoice / payment / course — audit M9 | batched | parity check below |
| Trust modal and transcript text always said "Razorpay" | gateway-neutral wording | — |
| Transcript-request and fee-certificate actions (create, pay, download) ran their own student lookup and skipped the Student Portal role check — audit S1 (fixed 2026-12-30) | both use the Portal viewer (`slcm/student_portal/access.py`) like every other student API | `slcm.tests.test_portal_viewer` |

## Settings honoured
`menu_fees` (Fees, Fee Certificate), `menu_transcript_request`, `enable_counter_payment_fees`, Student
Portal colours; Transcript Fee Settings (`enable_payment`, `allow_*`, fees, `restrict_final_to_graduates`,
`max_processing_days`); Fee Certificate Settings purposes.

## Tests
`bench --site <site> run-tests --module slcm.tests.student_portal.test_fees` (17 tests: access, shapes,
figures, own-records-only, regressions). The payment gateway routing suite
`slcm.tests.payment.test_portal_gateway_routing` still passes. Figures were compared with the old
`get_context` for every local student with fee records (identical cards, rows, counts, flags).
