# CLAT Counselling Admission

The University's side of the CLAT Consortium counselling, from the allotment list to the
Student Master. It replaces the office's Google Form, the master sheet and the hand-written
mails. It follows *CLAT 2027 Counselling, First Round: Admission Process Flow for the BA LLB
(Hons)* and works the same way for LLM and for the second and later lists.

Desk: **Admission → CLAT Admission** (Dashboard, Rounds, Candidates, Payment Requests,
Mail Templates, Settings). Candidate portal: `/clat-admission?token=…`

## The flow

| Stage (process flow) | Who | In SLCM | Candidate status after |
|---|---|---|---|
| 0. Preparation | AAD / Finance | Create a **CLAT Admission Round**: D-dates, fee table, Teams slots, notification PDF. Check **CLAT Admission Settings** | — |
| 1. Form released (D) | AAD | **Import Allotment List** (Consortium CSV / XLSX), then **Send Admission Forms** | Allotted → Form Sent |
| 2. Form and upload (by D+1 14:00) | Candidate | Portal link from the mail: form, Karnataka schooling, documents, declarations, **Submit** | Form Submitted |
| 3. Online verification (D+1 to D+3) | AAD | **Assign Interview Slots** (rank order, slot capacity) sends the Teams mail. The verifier works through the checklist on the Verification tab, then **Record Verification** | Interview Scheduled |
| Decision: documents in order? | Verifier | Yes → acceptance mail. No → deficiency mail; the portal reopens for corrections. Reject → cancellation mail | Provisionally Accepted / Documents Deficient / Rejected |
| 4. Provisional acceptance (by D+8) | AAD | The acceptance mail goes out with the Record Verification step | Provisionally Accepted |
| 5. Confirmation Fee (Consortium) | Candidate | Not collected here. Record it with **Confirmation Fee paid to the Consortium** and **Consortium Status** (Freeze / Float / Exit), or re-import the Consortium list | — |
| 6. University Fee (D+9 to fee deadline) | Candidate / Finance | **Send Fee Payment Links**. The candidate pays by Razorpay on the portal. Finance can **Record Offline Payment** | Fee Pending → Fee Paid |
| 6A. Financial aid | Candidate / FA committee | The portal asks about PM Vidyalaxmi and University aid. The office records the decision on the Fees tab | — |
| 7. Reporting Day | AAD | **Send Reporting Day Mails**, then **Mark Reported on Campus** (originals verified, parent present) | Admission Confirmed |
| Student record | AAD | **Create Student** (or automatically, see Settings) | Enrolled |
| 9. Class XII compliance (by 30 Sept) | AAD | Annexure-I candidates upload the marksheet on the portal. Reminders are automatic. **Class XII Received / Not Met** | — |

Withdrawn (Exit / Float away), Cancelled (fee default, discrepancy) and Rejected close a candidate.
**Withdraw / Cancel** asks for a reason. The cancellation mail is optional.

## DocTypes (module Admission)

| DocType | What it is |
|---|---|
| CLAT Admission Settings (single) | University details, links used in mails, upload limits, verification rules, verifier checklist, **document requirements**, automation, one **Email Template per mail** |
| CLAT Admission Round | One Consortium list for one programme: CLAT year, list (First, Second, …), UG/PG, Programme, Academic Year, all D-dates, fee table, Teams slots |
| CLAT Admission Candidate | One allotted candidate (one row of the old master sheet): allotment, form, documents, verification, fees, reporting, mail log |
| CLAT Document Requirement | Settings rows: document, UG/PG/Both, *required when* (Always, Category SC/ST/OBC, EWS, PwD, Karnataka Student, Class XII Appearing, LLB Awaiting Result, …), mandatory, guidance |
| CLAT Round Fee | Fee table rows per category group (SC/ST, OBC/BC/EWS/PwD, General) |
| CLAT Interview Slot | Date, time, capacity, Teams link, meeting ID, passcode, verifier |
| CLAT Candidate Document / Schooling | Candidate child tables |

Page: **clat-admission-dashboard**. Sidebar and desktop icon: **CLAT Admission** (under Admission).

## Rules built in

- **Documents per candidate** are rebuilt from the settings whenever the category, PwD,
  Karnataka, Class XII or LLB answers change. Uploaded files are never dropped.
- **PwD / Karnataka** are taken from the Consortium's horizontal category (`PWD*`, `GC-KA*`, …)
  and from the allotted category `KA-Students`. Staff can tick them by hand.
- **Karnataka Students**: submission needs at least *Karnataka min years* (default 7) of schooling.
- **Fee**: the category group is SC/ST if the candidate's category or allotted category is
  SC/ST. It is OBC/BC/EWS/PwD for OBC, EWS or PwD, and General otherwise.
  **Net = Total − Counselling Registration Fee − Confirmation Fee.** The candidate's own *Counselling Fee
  Paid* from the Consortium list is used when present, otherwise the round's figure.
  Fees follow the round's fee table until paid (a background job recalculates on change).
- **Accommodation**: not eligible when the Admit Card address is in Bengaluru.
- **Payment window**: only between *University Fee opens* and the *fee deadline*, and only while
  Fee Pending.
- **Fee default** (daily job, 10:00): unpaid candidates become **Overdue** after the deadline.
  If *Cancel automatically* is on, they are **Cancelled** with a mail instead.
- **Stage guard**: every action checks the candidate's current status, for example no fee link before
  provisional acceptance, and no confirmation without verified originals.

## Mails

Thirteen Email Templates are created on migrate. Their text comes from the office's drafts
(Welcome BA LLB / LLM, Teams interview, provisional verification UG / LLM, payment gateway
UG / LLM), plus deficiency, fee reminder, fee received, cancellation, reporting day and
Class XII reminder. Edit them under **Mail Templates**. Jinja context: `doc` (candidate),
`round`, `settings`, `portal_link`, `programme_name`, `fee_details_url`, `fmt_date()`,
`fmt_datetime()` ("1400 hours, January 08, 2026"), `fmt_money()`, and `days_left` for reminders.

- *Send automatically* (Settings) sends each stage mail with its action. Every dialog also has
  a *Send mail* tick.
- The admission form mail attaches the round's **Admission Notification** PDF.
- **Mails → Preview / Resend a Mail** on the candidate shows the rendered mail.
- Each mail stamps its *sent on* field (Mails tab). The mail also appears on the candidate's timeline.
- Daily at 10:00: fee reminders (days before the deadline, default `7, 3, 1`) and Class XII reminders.

## Payments

The flow uses the existing Razorpay setup (`SLCM Payment Request`, reference = the candidate):

- Portal **Pay** → `create_order` → Razorpay checkout → `verify_fee_payment`. The signature
  is checked, an authorized payment is captured, the amount is checked, and the payment
  is booked once (idempotent, no replay).
- The Razorpay webhook (`slcm.payment.razorpay_webhook`) and the 15-minute reconciler also
  complete CLAT payments, because `CLAT Admission Candidate` is now one of the admission
  reference doctypes in `slcm/api/service/razorpay_utils.py`.
- Offline receipts: **Record Offline Payment** (amount, UTR / receipt number).

## Access

| Role | Rounds | Candidates | Settings |
|---|---|---|---|
| System Manager, Admission Admin, Admission Manager | full | full | edit |
| AAD | create / edit | create / edit | read |
| Admission Officer | read | create / edit | read |
| AAD Staff (verifiers) | read | edit | — |
| slcm_FINO Officer (Finance) | read | edit (offline payments) | — |

Every form action and bulk action checks **write** permission on the candidate on the server.
Create Student also needs Student Master create permission. The dashboard and the round summary
use `frappe.get_list`, so they respect User Permissions.

**Candidate portal security.** Candidates don't log in, as with the old Google Form. The mail
carries a personal link with a random 256-bit token.
- All portal methods are Guest, resolve the candidate only from the token, and are rate-limited per IP.
- Only the candidate's own form fields can change. Allotment data and the University's decisions,
  such as financial aid approval, cannot.
- Uploads are limited by type and size and checked by content (PDF / JPEG / PNG signatures,
  plus Frappe's own PDF check), and stored as private files.
- The page sets `<meta name="referrer" content="no-referrer">`, so the token is not sent to
  Teams or other linked sites, and `noindex`.
- If a link is forwarded, **Portal → New Portal Link** invalidates the old one.

## Deployment

1. `bench --site <site> migrate` creates the DocTypes, page, sidebar and icon. The patch
   `slcm.patches.v2_0.clat_admission_defaults` creates the mail templates and the default
   document checklist. It only fills what is empty, so it is safe to run again.
2. No `bench build` is needed (no bundled assets). Restart bench / workers after deploy so the
   new scheduler job is picked up.
3. In **CLAT Admission Settings**, set *Send Mails From*, *Portal Base URL* (the public site URL),
   and the FAQ / fee / financial aid links. Review the templates and the document list.
4. Razorpay Settings must already be configured, as they are for the existing admission payments.
   Add the site's webhook if it is not set up yet.

## Open points for the office

- Housing fee for Bengaluru residents: the notification gives one fee table for everyone, and
  the system charges it as published. Change the fee table if residents should not pay housing.
- The deficiency mail is new. The 2026 notification has no route back after a failed verification.
- Confirmation Fee status comes from the Consortium, either by re-importing its list (column
  *Confirmation Fee*) or by ticking it on the candidate.
