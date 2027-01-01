# CLAT Counselling Admission

The University's side of the CLAT Consortium counselling, from the allotment list to the
Student Master. It replaces the office's Google Form, the master sheet and the hand-written
mails. It follows *CLAT 2027 Counselling, First Round: Admission Process Flow for the BA LLB
(Hons)* and works the same way for LLM and for the second and later lists.

Desk: **Admission → CLAT Admission** (Dashboard, Rounds, Candidates, Payment Requests,
Mail Templates, Settings). Candidate portal: `/clat-admission` (login: Admit Card Number + password)

## The flow

| Stage (process flow) | Who | In SLCM | Candidate status after |
|---|---|---|---|
| 0. Preparation | AAD / Finance | Create a **CLAT Admission Round**: D-dates, Teams slots, notification PDF. Check **CLAT Admission Settings** and the round's **CLAT Programme** (fee structure, programme mails) | — |
| 1. Form released (D) | AAD | **Import Allotment List** (Consortium CSV / XLSX), then **Send Admission Forms** | Allotted → Form Sent |
| 2. Form and upload (by D+1 14:00) | Candidate | Portal link from the mail: form, Karnataka schooling, documents, declarations, **Submit**. The office can chase late candidates with **Send Form Reminder** (candidate form, list) or **Send Reminders** on the round's *Waiting for the form* step / the dashboard | Form Submitted |
| 3. Online verification (D+1 to D+3) | AAD | **Assign Interview Slots** (rank order, slot capacity) sends the Teams mail. The verifier works through the checklist on the Verification tab, then **Record Verification** | Interview Scheduled |
| Decision: documents in order? | Verifier | Each document **Verified** or **Not Verified** (with a comment). Yes → "Provisional Verification of Documents" mail (asks for the Consortium Confirmation Fee). Corrections needed → the request goes to the second check, nothing to the candidate yet. Reject → cancellation mail | Provisionally Verified / Correction Review / Rejected |
| 3A. Correction review (second check) | CLAT Correction Reviewer | Another person (never the one who asked) approves or rejects each document. Approved → Returned for Correction, the portal reopens and the correction mail goes out. Rejected → back to the verifier as To verify, with the reviewer's note. Every decision is kept in **Review Decisions** (add-only audit trail) | Returned for Correction (or back to the verifier) |
| 4. Provisional acceptance (by D+8) | AAD | The team checks on the Consortium portal that the Confirmation Fee is paid, then **Mark Provisionally Accepted** (form, or list bulk action with the paid-on date); records the Consortium fee as paid. No mail. Only from Provisionally Verified; the fee link needs Provisionally Accepted | Provisionally Accepted |
| 5. Confirmation Fee (Consortium) | Candidate | Not collected here. Record it with **Confirmation Fee paid to the Consortium** and **Consortium Status** (Freeze / Float / Exit), or re-import the Consortium list | — |
| 6. University Fee (D+9 to fee deadline) | Candidate / Finance | **Send Fee Payment Links**. The candidate pays online on the portal (Razorpay or Easebuzz, per Settings). Finance can **Record Offline Payment** | Fee Pending → Fee Paid |
| 6A. Financial aid | FA committee | Handled by the office: the portal shows no financial aid question, status or application form (2026-12-11). Since 2026-12-22 the Helpdesk's Useful links include the public **Financial Aid for students** page (Settings: Financial Aid for Students URL). The office records the status and decision on the Fees tab. The portal still asks about the PM Vidyalaxmi loan | — |
| 7. Reporting Day | AAD | **Send Reporting Day Mails**, then **Mark Reported on Campus** (originals verified, parent present) | Admission Confirmed |
| Student record | AAD | **Create Student** (or automatically, see Settings) | Enrolled |
| 9. Class XII compliance (by 30 Sept) | AAD | Annexure-I candidates upload the marksheet on the portal. Reminders are automatic. **Class XII Received / Not Met** | — |

Withdrawn (Exit / Float away), Cancelled (fee default, discrepancy) and Rejected close a candidate.
**Withdraw / Cancel** asks for a reason. The cancellation mail is optional.

## DocTypes (module Admission)

| DocType | What it is |
|---|---|
| CLAT Admission Settings (single) | University details, links used in mails, upload limits, verification rules, verifier checklist, **document requirements**, automation, **payment gateway**, one **Email Template per mail** shared by every programme |
| CLAT Programme (2026-12-14) | One programme admitted through CLAT (BA LLB, LLM, …): short name, name in mails, level UG / PG, SLCM Programme, enabled, **fee structure**, its Admission Form / Provisional Acceptance / University Fee mails, fee details and financial aid form links. See *Programmes as records* below |
| CLAT Admission Round | One Consortium list for one programme: CLAT year, list (First, Second, …), **CLAT Programme** (level and SLCM Programme follow it), Academic Year, all D-dates, Teams slots (fees come from the programme) |
| CLAT Admission Candidate | One allotted candidate (one row of the old master sheet): allotment, form, documents, verification, fees, reporting, mail log |
| CLAT Document Requirement | Settings rows: document, UG/PG/Both, *required when* (Always, Category SC/ST/OBC, EWS, PwD, Karnataka Student, Class XII Appearing, LLB Awaiting Result, …), mandatory, guidance |
| CLAT Round Fee | Fee structure rows per own category group on each allotted seat (see *Fee structure by allotted seat*); the *Fee Structure* table of each CLAT Programme |
| CLAT Interview Slot | Date, time, capacity, Teams link, meeting ID, passcode, verifier |
| CLAT Candidate Document / Schooling | Candidate child tables |
| CLAT Document Version | Candidate child table *Earlier Uploads (Audit Trail)*: every file a newer upload replaced |

Page: **clat-admission-dashboard**. Sidebar: **CLAT Admission**. Desktop icon **CLAT Admission**
(Admission folder) is an External link to the Vue staff app **`/clat-office`** (2026-12-21); Frappe
opens External icons in a new tab. It shows to the icon's roles, and only to users who can also
see the Admission folder and the CLAT Admission sidebar.

## Rules built in

- **Interview slots by Excel** (2026-12-13), for a whole round (~450 candidates): Round → Interview
  Slots tab, three steps. (1) **Slot Sheet** (`clat/interview_slots.py`): the round's slots plus
  enough new rows (Mon–Sat, 10:00–17:00 hourly, inside the verification window) for everyone
  waiting, at most *Candidates per Interview Slot (max)* (Settings, default 8) per slot. (2) The
  office creates a Zoom meeting **with the Waiting Room on** for each row (slots may share one
  link, e.g. a recurring meeting), pastes link / Meeting ID /
  Passcode, enters Yes under Waiting Room and uploads. Every row is checked (date DD-MM-YYYY,
  HH:MM times, capacity 1–8, full https link, Waiting Room Yes, verifier in the team, no repeated
  date + start time); one bad row and nothing is saved. Slots are added or updated on date + start
  time, never removed; a slot whose candidates already got its link cannot change link or time.
  Rows without a link are skipped. (3) **Assign & Email** fills the slots in rank order and mails
  each candidate their own slot's date, time, link, Meeting ID and Passcode. Above 40 candidates
  it runs as a background job (commits as it goes) and notifies the user; a 450-candidate local
  run took about 18 s with mails queued. Slots without the Waiting Room ticked are not used.
  The same three steps are on the **Candidates list → CLAT Bulk Actions → Interview Slots
  (Excel)…** (round taken from the list's Round filter; `assign_round_slots` runs the round's
  Assign & Email with the same permission checks). Rows ticked on the list limit Assign & Email
  to those candidates (only the ones waiting for a slot; the rest are reported and left alone).
  **Report CLAT Interview Schedule** (dialog "View uploaded slots", round form "Interview
  Schedule"): one row per slot (date · time, candidates / seats, mails sent, link, Meeting ID,
  passcode, waiting room) with its candidates under it; "Slot Details Updated" shows whether each
  candidate carries the slot's link. Candidates come from `frappe.get_list`, so a verifier sees
  only their own.

- **Document audit trail** (2026-12-13): an uploaded document is never replaced or deleted. A
  re-upload (after *Returned for Correction*, or a change on the desk) is a new file of its own
  (`<admit card>_<document>_v2.pdf`, …); the earlier file moves to *Earlier Uploads* with its
  version, upload date, the status it had and the verifier's remarks. The Documents tab is one table, the
  verifier's worklist: "x of y verified" with a progress bar, filter chips (All / To verify /
  Returned / Verified / Missing), and per document its status (green verified, amber to verify,
  red returned / missing), the **Original** file (every earlier version) and the **Re-uploaded**
  file, and Verify / Return. A file chip opens a preview; *Compare* shows before and after side by
  side, with Verify / Return for Correction in the dialog. **Verify selected** (2026-12-14, office app):
  tick the documents still To verify (or the header box for all of them) and verify them in one
  confirmed step (`action_verify_documents`, one save, write permission). Rows with no file, already
  decided, or with the correction reviewer have no box; the server refuses any ticked row that is no
  longer To verify (a stale page), so nothing changes unseen. *Earlier Uploads* is stored but hidden
  on the form (the table shows its versions). Rows of Earlier Uploads are only ever added
  (a changed or removed row is restored on save). A File hook
  (`slcm.admission.clat.documents.protect_candidate_files`) refuses to delete any current or
  earlier document file while the candidate exists; deleting the candidate removes them.
  Every portal upload gets its own File, even when the same bytes were uploaded before (another
  candidate's identical blank form no longer blocks the upload).

- **Interviews** (2026-12-08): meetings are created in **Zoom** by the office (Settings → *Interview
  Meeting Platform*, default Zoom); Uniquad only stores the pasted link, Meeting ID and Passcode
  (link must start with `https://`). *Schedule Interview* (form and bulk) takes **Date**, **Start
  time** and **End time** from dropdowns (dates of the round's verification window, 15-minute
  times); a date + start time matching a round slot fills in that slot's meeting details. Scheduling
  always sends the interview mail with the meeting details; the candidate sees them on the portal's
  **Interview** tab (date, time, Meeting ID / Passcode with Copy, Join button, instructions).
  *Time Slot* is now derived from the start and end time.
- **Verifier teams** (2026-12-08): CLAT Admission Settings → *Verifier teams* has a multi-select team
  for BA LLB and for LLM (child DocType *CLAT Verifier*). Schedule Interview offers only the team of
  the candidate's programme; the round's interview slots and the bulk dialog search only the teams.
  The server refuses a verifier outside the programme's team (no team set = any user).
  An interview can have **several verifiers** (*Interview Verifiers*, multi-select in Schedule
  Interview and the bulk dialog); the first is the *Lead Verifier* (field `verifier`, kept for
  exports and the round's schedule). A round slot has one verifier; more are added per candidate.
- **Verifier assignment** (2026-12-08): each candidate gets one or more verifiers (*Interview
  Verifiers*; the first is the *Lead Verifier*) from the programme's verifier team. Ways to assign:
  candidate → *Verification → Assign Verifiers*; Candidates list → *CLAT Bulk Actions → Assign
  Verifiers…*; Round → *Verifiers* tab → *Auto-assign* (rank order, each to the verifier with the
  least still to verify); or the verifiers picked in Schedule Interview. Every assignment is also a
  Frappe assignment (ToDo: notification + "Assigned to me"); unassigning closes it.
  **Scoping:** a user whose only CLAT role is *CLAT Document Verifier* sees and edits only the candidates
  assigned to them (list, form, reports, dashboard, API: `slcm/admission/clat/permissions.py`,
  `permission_query_conditions` + `has_permission` hooks) and cannot assign. Office roles see all.
- **LL.M.** (2026-12-07; declaration path since 2026-12-21): the portal asks **LL.B. result**
  (`llb_status`): *Completed* (default) or *Awaiting Result (Undertaking)*. Completed: mandatory on
  submit are law degree (LL.B. 3-year / integrated 5-year), college, university, year of completion
  (not in the future), LLB % / CGPA and *Which degree certificate will you upload?*. Awaiting Result:
  the candidate is admitted provisionally on the **Annexure-I** declaration, as BA LLB candidates are
  on Class XII. LLB % and the certificate choice are not asked (the choice is hidden and cleared), the
  year may be next year, and **LLB Declaration and Signed Undertaking (Annexure-I)** (Required When:
  *LLB Awaiting Result*, after the transcript; patch `clat_llm_annexure_declaration`) replaces the
  transcript and degree certificate. Its **Download Annexure-I** gives the University's "LLM -
  Undertaking for LLB Certificate/Marksheet", filled with name and admit card number. The field hint
  is the admission notification's text, with the round's **Marksheet deadline (declaration cases)**
  (`class_xii_deadline`, used for both programmes). The retired "LLB Undertaking" and combined "LLB
  Degree Certificate and Marksheet" rows stay switched off. Not built yet for LL.M.: the
  after-admission marksheet tracking that BA LLB has (*Class XII Marksheet* compliance, upload page,
  reminders). Documents: **LLB Transcript / Consolidated
  Marksheets** always; **LLB Degree Certificate**, or **LLB Provisional Degree Certificate** when the
  degree certificate is not issued yet (conditions *LLB Degree Certificate* / *LLB Provisional Degree
  Certificate*). Final-year students (LL.B. in 2027) and graduates without the degree or
  provisional certificate yet use *Awaiting Result (Undertaking)* and upload the signed Annexure-I
  undertaking (the LL.B. section note on the portal says so). **Class XII Marksheet** (2026-12-21) is
  one row per programme: BA LLB keeps "Candidates who took Class XII in the previous year or earlier
  must upload the marksheet. DigiLocker copy accepted."; the LL.M. row has no guidance. Patch
  `clat_class_xii_marksheet_per_programme` splits a "Both" row still on the default text and clears
  LL.M. candidates' copies.
- **LL.M. concentration preferences** (2026-12-14): PG candidates rank four concentrations on the
  portal form (section *LLM concentration preferences*, Preference 1-4, all mandatory on submit).
  Options: Public Law, Law and Technology, Commercial Law, Criminal Law, General Stream. Each
  concentration can be chosen once (checked on the page and in the candidate's `validate`). Fields
  `concentration_preference_1` … `_4` on CLAT Admission Candidate (desk section shown for PG only);
  a BA LLB candidate's portal save ignores them. Under the section the portal shows, in purple:
  "Note: The allotment of concentrations will be made on the basis of a combination of your
  expressed preferences and your CLAT 2027 (PG) rank. The allotment is also subject to the
  completion of the admission process, including payment of fees, within the timelines that will
  be communicated to you separately."
- **Documents follow the allotted seat** (2026-12-07), not the candidate's own category. The seat is
  the vertical category (Allotted Category: General / EWS / OBC / SC / ST; `KA-Students` = General)
  plus the horizontal reservations read from the Consortium's Horizontal Category, in any
  combination: `…-KA` = Karnataka Student (e.g. `SC-KA`, `OBC-KA*`, `GC-KA`), `PWD` = PwD, `W` =
  Women. The `*` in codes does not change the reservation. The candidate shows it as **Allotted
  Seat**, e.g. "PWD-General-Karnataka", "PWD-SC-Karnataka", "SC-Karnataka", "PWD-General-Women", "ST-Women" (PwD first, then the vertical, then Karnataka / Women; changed 2026-12-10 from "SC · Karnataka Student").
- **Combined codes in either column** (2026-12-10). The import reads every code in the Alloted
  Category and Horizontal Category cells, wherever it stands, so the Consortium may put a combined
  seat in either column: `PWD-SC-KA` in Alloted Category gives Allotted Category SC and adds
  `PWD-KA` to the Horizontal Category; `OBC-KA`, `GC-W`, `PWD-GC` + `KA`, `OBC (NCL)` work the same.
  A code given in both columns counts once, and re-importing the same list changes nothing. Before
  this, only the start of the Alloted Category cell was read: `OBC-KA` lost the Karnataka quota and
  `PWD-SC-KA` fell back to the candidate's own category. When the two columns name different
  verticals (Alloted `General`, Horizontal `SC-KA`), the Alloted Category decides the seat and the
  import result lists the row under "Imported, but check against the Consortium list". The master
  sheet export has an **Allotted Seat** column next to Horizontal Category to cross-check.
  | Seat | Certificates asked |
  |---|---|
  | SC / ST / OBC seat | Caste Certificate (SC / ST / OBC-NCL) |
  | EWS seat | EWS Certificate |
  | Karnataka Student (horizontal) | Karnataka Study Certificate (7 years of study in Karnataka) + Karnataka schooling table |
  | PwD (horizontal) | Disability Certificate / UDID Card |
  | Women (horizontal) | none |
  Requirement conditions in Settings: *Allotted SC/ST/OBC*, *Allotted SC/ST*, *Allotted OBC*,
  *Allotted EWS*, *Horizontal: Karnataka Student*, *Horizontal: PwD*, *Horizontal: Women*.
- **Documents per candidate** are rebuilt from the settings whenever the category, PwD,
  Karnataka, Class XII or LLB answers change. Uploaded files are never dropped.
- **PwD / Karnataka** are taken from the Consortium's horizontal category (`PWD*`, `GC-KA*`, …)
  and from the allotted category `KA-Students`. Staff can tick them by hand.
- **Karnataka Students**: submission needs at least *Karnataka min years* (default 7) of schooling.
  The **Karnataka Study Certificate** is one file (2026-12-21): the candidate combines all the study
  certificates into one PDF. The portal's Upload for that row picks only a PDF and `upload_document`
  refuses anything else ("Combine all your study certificates into one PDF and upload that one
  file."); other documents still take images (`portal.PDF_ONLY`). Patch
  `clat_karnataka_study_one_pdf` puts the new guidance in Settings and on candidates' rows where the
  old default text ("one file may combine several certificates") is still there. Browser test:
  `slcm/tests/clat/ui/clat_karnataka_study_one_pdf.spec.js`.
- **Fee**: the category group is SC/ST if the candidate's category or allotted category is
  SC/ST. It is OBC/BC/EWS/PwD for OBC, EWS or PwD, and General otherwise.
  **Net = Total − Counselling Registration Fee − Confirmation Fee.** The Counselling Registration Fee
  is the fee structure row's figure for the candidate's group and seat (since 2026-12-29; before, the
  Consortium list's *Counselling Fee Paid* won when present). *Counselling Fee Paid* is kept for reference.
  Fees follow the CLAT Programme's fee structure until paid (a background job recalculates
  unpaid candidates of rounds that are not Closed when it changes).
- **Accommodation**: not eligible when the Admit Card address is in Bengaluru.
- **Parents and guardian** (2026-12-11, replaces the 2026-12-07 "any one of father, mother or local
  guardian" rule): the father's and mother's name, mobile and email are required to submit. The
  candidate answers *Are the details of both your parents unavailable?* (`parents_unavailable`,
  No / Yes, blank counts as No). With Yes, the guardian's name, mobile and email are required instead
  and the parents' fields become optional; the guardian fields are shown on the portal only then.
  **Both programmes** (LL.M. 2026-12-21; BA LLB 2026-12-28, at the Admissions Office's request):
  *Is your father deceased?* / *Is your mother deceased?*
  (`father_deceased` / `mother_deceased`, No / Yes, shown as No until answered). Each is on a line of
  its own above that parent's details (`WIDE_FIELDS` in the portal schema). Yes makes that parent's
  mobile and email optional; the name is still required. Until 2026-12-28 BA LLB candidates were not
  asked and the controller cleared the fields; now the form, the section note, the submit check
  (`portal._validate_submission`) and the controller treat both programmes the same. Browser test (with the LL.B. *Awaiting Result* path, the Class XII hint and the
  accommodation disclaimer): `slcm/tests/clat/ui/clat_form_declarations.spec.js`.
  The "local guardian" fields are now just **Guardian** (`guardian_name`, `guardian_mobile`,
  `guardian_email`; Student Master relation "Guardian" as before). The local guardian's address
  (`guardian_address`) is collected later by the office: it is no longer on the portal form and
  `save_form` ignores it. Checked in the browser and again in `_validate_submission`.
- **Admit card not signed by the invigilator** (2026-12-11; download since 2026-12-21): the candidate
  uploads the signed undertaking under the optional row **Undertaking: CLAT Admit Card not signed by
  the invigilator**, placed right after the admit card. That row has a **Download undertaking** button
  (`download_admit_card_undertaking`, the candidate's own session only), and the note under the *CLAT
  Admit Card* row ("…kindly download this undertaking, sign it and upload it") links the same PDF. It
  follows the University's "Admit Card Undertaking" and is filled with the candidate's name, admit
  card number and the round's **CLAT Year**; the exam centre, signature and date stay blank. Staff get
  the same PDF from the office app (see *Office: filled forms* below). The old
  **Admit Card Undertaking Template URL** setting is hidden and no longer used. Browser test:
  `slcm/tests/clat/ui/clat_admit_card_undertaking.spec.js`. Patch `clat_admit_card_undertaking` adds that row
  to existing settings (once) and to candidates still filling the form (Allotted / Form Sent).
- **Birth Certificate** (2026-12-21): some state boards leave the date of birth off the Class X marks
  card. Every candidate (BA LLB and LL.M.) answers **"Is your date of birth mentioned on your Class X
  marks card?"** (field `dob_on_class_x_marksheet`, Yes / No, under Personal details after the date of
  birth; required to submit). **No** makes the **Birth Certificate** mandatory (Required When:
  *DOB not on Class X Marksheet*, listed right after the Class X Marksheet); Yes or no answer leaves it
  out. The answer is saved at once so the Documents tab follows. In the office app the answer is on
  **Application Form → Personal details**, and the Birth Certificate row on the Documents tab says
  why it is asked for. Patch `clat_birth_certificate` adds
  the row to existing settings (once); existing candidates are not re-saved, since none has answered
  yet. Browser test: `slcm/tests/clat/ui/clat_birth_certificate.spec.js`.
- **Class XII** defaults to *Passed*, which makes the **Class XII Marksheet** mandatory. *Appearing
  (Declaration)* (BA LLB only) makes the **Class XII Declaration and Signed Undertaking
  (Annexure-I)** mandatory instead. The Class XII question's hint (2026-12-21) is the admission
  notification's text: the declaration, the marksheet by the round's deadline, and "Candidates who have
  written their Class XII examination in <CLAT year − 1> or earlier must submit their Class XII
  Marksheet". That row has a **Download Annexure-I** button (`download_annexure`):
  a PDF to sign and upload. For BA LLB (2026-12-21) it follows the University's "BA LLB - Undertaking
  for 12th Marksheet/ Transfer/ Migration": *Undertaking for Class XII Marksheet / Certificate /
  Migration / Transfer Certificate*, filled with the candidate's name, admit card number, the round's
  **CLAT Year** ("CLAT 2027 Admit Card No") and **Class XII marksheet deadline** (set it to 30 Sept;
  if it is blank the PDF says "the date notified by the University"). Signature and date stay blank.
  LL.M. keeps its LL.B. undertaking text.
- **Office: filled forms** (2026-12-21): on the office app's candidate → Documents tab, the
  Annexure-I and admit card undertaking rows have **Download form**: the same filled PDF the
  candidate gets (`slcm.admission.clat.annexure.download_for_candidate`, read permission on the
  candidate), e.g. to mail it to a candidate who cannot open the portal. Browser test:
  `slcm/tests/clat/ui/clat_office_candidate_forms.spec.js`.
- **University accommodation** ("Do you want to opt for University arranged accommodation?", field
  `hostel_required`): the round's Total Fee includes the Housing Fee; it is charged only when the
  candidate opts in and is eligible. Bengaluru residents cannot opt in (forced to No). The
  candidate's *Housing Fee (included in Total)* shows the amount; a paid fee is never recalculated.
  The portal shows the disclaimer "The applicable accommodation fee must be paid along with the
  university fee. This amount will be refunded if the University is unable to allot accommodation."
  under the question (form and submitted view; 2026-12-21, replacing "Housing fee once paid is
  non-refundable." from 2026-12-11). Since 2026-12-28 that wording is for **LL.M.** only; **BA LLB** candidates see "The applicable
  accommodation fee must be paid along with the university fee. Please note that as the housing fees
  go to a third-party vendor, it will not be refunded in case of withdrawal." (the Admissions Office's
  wording; `FIELD_HINTS.hostel_required` in `frontend/src/clat_portal/config/schema.js`).

- **Payment window**: only between *University Fee opens* and the *fee deadline*, and only while
  Fee Pending.
- **Fee default** (daily job, 10:00): unpaid candidates become **Overdue** after the deadline.
  If *Cancel automatically* is on, they are **Cancelled** with a mail instead.
- **Stage guard**: every action checks the candidate's current status, for example no fee link before
  provisional acceptance, and no confirmation without verified originals.

## Mails

Sixteen Email Templates are created on migrate, one per stage. The office edits them any time under
**CLAT Admission Settings → Mail Templates** (each field links an Email Template; open it, change the
text, save). Saved edits are never overwritten by later releases: a patch only replaces a template
that is still on the previous default, and lists the ones it skipped in the migrate log.

Wording follows the Admissions Office's 2027 drafts (*Draft Email Templates for CLAT Admissions*,
one tab per stage):

| Draft tab | Template | Sent when |
|---|---|---|
| BA LLB Welcome email | CLAT - Admission Form (BA LLB), set on CLAT Programme *BA LLB* | Send Admission Form |
| LLM Welcome Email | CLAT - Admission Form (LLM), set on CLAT Programme *LLM* | Send Admission Form |
| Reminder to fill the details | CLAT - Form Reminder | Send Form Reminder / Send Reminders (Form Sent only) |
| Docs submission acknowledgement | CLAT - Form Received | Candidate submits the form |
| Document Returned for correction | CLAT - Returned for Correction | Return for Correction / Record Verification → No |
| Receipt of Corrected Documents | CLAT - Corrections Received | Candidate submits corrections |
| Online Interview | CLAT - Interview Schedule | Schedule Interview / Assign Interview Slots |
| Provisional Verification of documents (BA LLB / LLM) | CLAT - Provisional Acceptance (BA LLB) / (LLM), set on each CLAT Programme | Record Verification → Yes |
| University fees email (BA LLB / LLM) | CLAT - University Fee Payment (BA LLB) / (LLM), set on each CLAT Programme | Send Fee Payment Link |

The fee reminder, fee received, cancellation, reporting day and Class XII reminder have no 2027
draft and keep the earlier wording. Deliberate differences from the drafts:

- Portal buttons and the login hint (Admit Card Number + password) are added wherever a draft
  says "log in" / "admissions portal"; the payment "gateway: ____" is the Pay button.
- Correction mail: the step says "Documents section" (the portal tab's name), not "Document
  Verification section".
- Corrections Received: a candidate already interviewed is told the outcome follows by email
  instead of being promised an interview slot.
- "Microsoft Teams" in the drafts is *Interview Meeting Platform* in Settings (set it to Microsoft
  Teams).
- The interview mail links "Admission Notification" only when the round's PDF is a public file.
- "dated December 22, 2025" in the acceptance mail is the round's *Admission Notification date*.
- LLM University fees mail: the draft's last condition says "[Class XII or equivalent
  examination]" (copied from the BA LLB mail); the template says "[LLB or equivalent
  examination]", as the LLM acceptance draft does. The draft's stray "]" after the deadline is left out.

Jinja context: `doc` (candidate), `round`, `settings`, `portal_link`, `programme_name`,
`fee_details_url`, `financial_aid_form_url`, `notification_url`, `fmt_date()`, `fmt_datetime()`
("1400 hours, January 08, 2026"), `fmt_on()` ("1300 hours on January 15, 2027"), `fmt_time()`,
`fmt_datetime_ampm()` ("1700 hours (5 pm), March 15, 2027"), `fmt_date_time_ampm()`
("March 15, 2027, 1700 hours (5 pm)"), `fmt_money()`, and `days_left` for reminders.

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
- **Easebuzz** (2026-12-14): CLAT Admission Settings → Fee Structure → *Payment Gateway* is a
  choice of Razorpay or Easebuzz. With Easebuzz, **Pay** creates the same SLCM Payment Request
  (gateway Easebuzz) and an Easebuzz hosted checkout through `slcm.api.easebuzz_payment`
  (flow `clat_fee`, intent = candidate + request, Integration Request name = txnid). The candidate
  goes to Easebuzz's page and comes back to `/clat-admission/fee`; the return (surl/furl), the
  webhook and the 15-minute `reconcile_pending` settle it after the hash check, and the amount must
  match the intent. `easebuzz_success` marks the request Paid (gateway ids, mode, bank reference) and
  books the fee once; `easebuzz_failure` marks it Failed, but only for the request's latest checkout
  (a second tab's abandoned checkout leaves the live one alone). An amount mismatch or a second
  payment after the fee is paid is logged for refund. *Check payment status* asks the gateway of the
  latest attempt (`refresh_latest`). Switching the gateway starts a fresh request on the next Pay.
  Saving Settings with a gateway that is not set up (Easebuzz Settings disabled or without keys) is
  refused. The student fee ledger is not used for CLAT (`SELF_LEDGER_FLOWS`).
- Offline receipts: **Record Offline Payment** (amount, UTR / receipt number).

## Fee documents, stage reminders, undertakings (2026-12-13)

From the Admissions Office meeting notes and the Finance requirements sheet.

- **Fee by category**: the programme's fee structure (General / OBC-BC-EWS-PwD / SC-ST, Housing only when
  accommodation is opted) now also stores the components on the candidate: Admission Fee, Tuition and
  Facilities Fee, Housing Fee, Refundable Deposit (Finance: one Zoho ledger each). SC/ST pay the
  lower Refundable Deposit (18,800 vs 23,700 in the 2027-28 certificates).
- **Receipt No.**: one per payment (each approved bank transfer, the online payment), series `receipt_series` in Settings
  (default `NLS-RPT-.#####`, the same counter as SLCM's Fee Receipt, so numbers never repeat).
- **Print formats** (Finance's drafts): *CLAT Electronic Fee Receipt* (at payment, mailed with the
  Fee received mail; the fees paid to CLAT are adjusted against Tuition), *CLAT Fee Receipt*
  (gross, with the Confirmation and Counselling fees paid to CLAT), *CLAT Fee Certificate* (shown as **Fee Structure** since 2026-12-14; fee per
  academic year, 5 years BA LLB / 1 year LLM, with the University bank account from Settings; any
  candidate whose fee is worked out). All three on the candidate (Fee menu); the portal Fee tab offers the Fee Receipt, the Fee Structure and (since 2026-12-20) the Electronic Fee Receipt of each payment.
- **Report CLAT Outstanding Fee**: Finance's student-wise format (components + total), unpaid only.
- **Stage reminders**: Settings > Automation > Reminder Rules (CLAT Reminder Rule): stage, *days
  before a deadline* (form, correction, interview, Consortium fee, University Fee, reporting, Class
  XII) or *days after reaching the stage* (`stage_since`, set when the status changes), days list,
  Email Template, programme. Daily job (10:00) sends each once; CLAT Reminder Log keeps what went.
  Five starter rules and four starter templates ship **switched off** until the office gives the gaps
  and wording. The University Fee and Class XII reminders keep their own settings.
- **Undertakings**: CLAT Undertaking (form to download, text, response: upload signed copy / accept
  online / both, mandatory, programme, which candidates: Fee Paid onward by default). Candidates see
  one only when **Show to candidates** is on and the optional **Show from** date has come. Answers go
  to the candidate's Undertakings tab (CLAT Undertaking Response: Submitted / Accepted / Returned with
  a remark); signed copies are protected like documents. Five undertakings from the notes ship hidden,
  without forms (to be attached).
- Offline payment details, fee collection / Zoho reports and the financial-aid fee waiver were done
  later (2026-12-13 to 2026-12-15): see *Finance fee items* below. Still waiting on Finance: the final
  Fee Structure intro sentence and bank-transfer sentence (Settings → Fee Structure Intro / Bank
  Transfer Note; the current wording is used until they are filled).

## Interview verifiers and document verifiers (2026-12-13, programme teams 2026-12-21)

Three team lists, kept on the **CLAT Programme → Verifier teams** (office app: Programmes → the
programme). Every round of the programme uses them. A round's **Verifiers tab → Teams for this round
only (optional)** holds the same three lists: fill one only when that allotment list needs other
people; it then replaces the programme's list **of that kind** for that round (the other kinds still
come from the programme). The team in force for a round is: its own list, else its programme's, else
none (any user). `clat.resolve_team(round, kind)` decides it (`verifier_team` returns the list); the
assignment checks, Auto-assign, the verifier dropdowns, interview slot verifiers and the correction
review all use it. The round's Verifiers tab says where each team comes from (`team_source` from
`verifiers.get_verifier_board`) and links to the programme. A new round no longer copies the teams from
the previous round. Saving a programme or round gives its Correction Reviewers the CLAT Correction
Reviewer role (`permissions.grant_reviewer_role`). Editing a programme's teams needs write on CLAT
Programme (System Manager, Admission Admin / Manager, CLAT Admin); a round's own lists need write on the round.
Patch `clat_programme_verifier_teams`: a programme without a list of a kind gets its latest round's list
of that kind; rounds whose list is exactly the programme's are emptied so they follow the programme
(their team in force is unchanged); rounds with a different list keep it; a round that had no list
now uses the programme's. Tests: `test_clat_programme_verifier_teams`, Playwright
`slcm/tests/clat/ui/clat_programme_verifier_teams.spec.js`.

History: the lists were per programme in CLAT Admission Settings, moved to each round on 2026-12-13
(patch `clat_round_verifier_teams`), and back to the programme (as the default) on 2026-12-21.

The three lists:
- **Interview Verifiers**: they take the online interview. A candidate can have several, and the first
  is the Lead Verifier. An interview slot's **Verifiers** field also takes several (comma-separated,
  first = lead); everyone booked into the slot gets them.
- **Document Verifiers**: they check the uploads (Verified / Not Verified). Each candidate has one
  **Document Verifier** (Verification tab).
- **Correction Reviewers**: the second check of a Return for correction (below).

Each person must be in the matching list in force; no list means any user. Assigning someone, on the form,
in bulk (Edit field) or with **Auto-assign** on the round's Verifiers tab, opens a Frappe assignment
(ToDo). A verifier with only the **CLAT Document Verifier** role sees the candidates where they are an
interview verifier or the document verifier. Give that role to every interview and document verifier.

## Correction review (second check, 2026-12-13)

- **Verifier:** marks each document **Verified** or **Not Verified** (a comment is required). A verifier
  can no longer set *Returned for Correction* themselves; the server refuses it (form, grid or API).
- **Return for correction** (the row button on the Documents tab, Record Verification → Returned for Correction, or
  Ask for documents) covers the
  documents marked Not Verified plus required documents still missing. The candidate goes to
  **Correction Review**. No mail goes out, and the portal stays closed. The documents cannot change
  while the request is with the reviewer.
- **After verification** (Provisionally Verified up to Admission Confirmed) a document, verified or not, can
  still be returned. The stage stays (fee and reporting go on); only `document_verification_status` goes to
  Correction Review, then Returned for Correction. The portal takes the corrected copies, and re-submitting
  puts the documents back to To verify without changing the stage.
- **Reviewer:** the round's **Correction Reviewers** (round → Verifiers tab). When the list is set, only
  those people (and System Manager) review; an empty list = anyone with the role **CLAT Correction
  Reviewer**. Saving the round gives listed people that role. The request opens a to-do for each
  reviewer, closed by the review. Never the person who asked (`correction_requested_by`). They decide every document in the CLAT Office app
  (candidate → Documents → Correction review; the desk's **Review Corrections** button opens it).
  - **Approved:** the document becomes Returned for Correction. If anything is approved, the
    candidate becomes Returned for Correction, the portal reopens and the correction mail is sent.
    The mail text is the reviewer's edit; otherwise the verifier's text if all documents are
    approved, otherwise the approved documents with their comments.
  - **Rejected:** a note is required. The document goes back to To verify with "Reviewer: <note>".
    If everything is rejected, the candidate returns to the stage before the request and nothing is mailed.
- **Audit trail:** every decision is a row in **Review Decisions** (`CLAT Correction Review`): document,
  decision, the verifier's comment, the reviewer's note, who asked and when, who reviewed and when. Rows
  can only be added; an edit or removal is undone on save.
- **Portal:** the candidate never sees Correction Review or a Not Verified mark. They see the stage before
  the request, and the document as Pending without the comment.
- Role names are used on purpose here: the role is the approval step (`clat/permissions.py`).

## Access

| Role | Rounds | Candidates | Settings |
|---|---|---|---|
| System Manager, Admission Admin, Admission Manager | full | full | edit |
| **CLAT Admin** (2026-12-17) | full | full (all candidates) | edit |
| AAD | create / edit | create / edit | read |
| Admission Officer | read | create / edit | read |
| **CLAT Document Verifier** (interview and document verifiers, 2026-12-21) | read | edit (assigned candidates only); allotment fields read only | — |
| CLAT Correction Reviewer | read | edit (approve / reject correction requests); allotment fields read only | — |
| slcm_FINO Officer (Finance) | read | edit (offline payments) | — |
| **CLAT Finance** (2026-12-22) | read | edit (offline payments) | — |

**Sign-in (2026-12-21, Role Home Page 2026-12-22):** staff whose roles are all *CLAT office roles*
land on the CLAT office app (`/clat-office`) after signing in on `/login`, not on the desk's app tiles
(`slcm.utils.login_page.staff_home`). The CLAT office roles are:

- CLAT Admin, CLAT Document Verifier and CLAT Correction Reviewer (fixed in code), and
- any role whose **Role → Home Page** is `/clat-office`. CLAT Finance ships with it. A new CLAT-only
  role needs no code change: set its Home Page to `/clat-office`.

Desk User and the Helpdesk roles Agent / HD Customer are not counted, and the user must be able to
read CLAT Admission Candidate. Staff with any other role (Admission Admin, AAD, AAD Staff,
slcm_FINO Officer, CLAT Finance *and* slcm_FINO Officer, …) keep landing on the desk. A `redirect-to`
link they signed in from still wins.

| Roles | After sign-in |
|---|---|
| CLAT Finance only, or with another CLAT office role | `/clat-office` |
| CLAT Finance + slcm_FINO Officer (all fees) | `/desk` (office: SLCM → CLAT Admission → Open CLAT Office) |
| slcm_FINO Officer only | `/desk` |
| CLAT Finance with its Home Page cleared, or no read on candidates | `/desk` |

Frappe also uses a Role's Home Page for `/` and in its own sign-in response. So when a user with
such a role opens `/`, the office page sends them where sign-in would: `/clat-office`, or `/desk` for
mixed roles (`www/clat_office.py`). The office app only runs under `/clat-office`.

**From the desk to the office (2027-01-01):** the **CLAT Admission** sidebar inside SLCM has an
**Open CLAT Office** link, second in the list, which opens `/clat-office` in a new tab. It shows to
every user who may read CLAT Admission Candidate (`clat/desk_tile.py`, `boot_session` hook). It is
added to the boot, not to the sidebar JSON, because Frappe shows a URL row to everyone who can see the
sidebar.

The separate **CLAT Office** tile on the apps screen (`/desk`, 2026-12-22) is gone for these users.
It stays only for office users who cannot reach the sidebar from there: those without the SLCM tile
(Admission Manager only, CLAT Document Verifier only, …) or without the CLAT Admission sidebar.

**CLAT Finance (2026-12-22):** the CLAT part of slcm_FINO Officer's job, for finance staff who work
only on CLAT. It has the same DocPerms as slcm_FINO Officer on CLAT Admission Candidate (read / write,
permlevel 1 read), CLAT Offline Payment (read / write, permlevel 1 read), CLAT Admission Round and
CLAT Programme (read). It also has the same CLAT reports (Fee Collection, Fee Components, Offline
Payments, Outstanding Fee, Interview Schedule) and the CLAT dashboard page. It is an office role in
`clat/permissions.py`, so with CLAT Document Verifier as well it still sees every candidate. It has
no settings, rounds editing or candidate creation. Shipped in `fixtures/role.json` with Home Page
`/clat-office`; migrate resets the Home Page to that value.

Every form action and bulk action checks **write** permission on the candidate on the server.
Create Student also needs Student Master create permission. The dashboard and the round summary
use `frappe.get_list`, so they respect User Permissions.

**CLAT Admin (2026-12-17).** One role for everything CLAT: the same rights as System Manager on
every CLAT DocType (Candidate and Offline Payment permlevel 1 too; Round, Settings, Programme,
Undertaking, Field Change Request, Reminder Log), the five CLAT reports, read on SLCM Payment Request
(the office app's Payments page), and read / write / create on Email Template (Mail Templates). It is
in `permissions.OFFICE_ROLES`, so it is never verifier-scoped; it counts as a Correction Reviewer
(a round's Correction Reviewers list still applies, and the second check is still another person) and
may decide portal change requests like System Manager. Not included: Student Master (Create Student).
**Helpdesk:** a CLAT Admin is made a Helpdesk agent in the *CLAT Admission Team* (User `on_update` →
background job `helpdesk.ensure_clat_admin_agent`; patch `clat_admin_helpdesk_agents` for existing
holders), so they see every CLAT ticket and its attachments and can assign tickets to agents. They are
kept out of the team's auto-assignment (`keep_clat_admins_out_of_rotation`, Assignment Rule validate):
new tickets go only to the agents added on the HD Team form; with none, the rule stays off. They don't
see other teams' tickets while HD Settings → *Restrict tickets by agent group* is on. Only adds:
removing the role leaves the agent and membership (remove them on the HD Team form). Shipped in the DocType / Report JSON and
`fixtures/role.json`; patches `clat_admin_role` (pre-sync) and `clat_admin_access` (copies the rules
onto sites with Custom DocPerms on a CLAT DocType, adds Email Template). Opens every CLAT file:
candidate documents and earlier uploads, bank transfer proofs, round notifications, Settings and portal
documents, and the three fee PDFs (Electronic Fee Receipt, Fee Receipt, Fee Structure). Tests:
`test_clat_admin_full_access`, `test_clat_admin_opens_payment_proof_and_fee_pdfs`,
`test_clat_admin_sees_every_clat_ticket`.

**CLAT Document Verifier (2026-12-21).** The verifier role, for interview and document verifiers
alike. It replaces AAD Staff, the Academics staff role (Timetable, Attendance, Course, ...), which gives
no CLAT access any more. A user whose only CLAT role is CLAT Document Verifier is verifier-scoped
(`permissions.VERIFIER_ROLE`): they see and edit only the candidates assigned to them, read rounds,
programmes and undertakings, and open the CLAT dashboard and the *CLAT Interview Schedule*, *CLAT
Outstanding Fee* and *CLAT Fee Components* reports. Shipped in the DocType, Report, Page and Desktop
Icon JSON and `fixtures/role.json`. Patch `clat_document_verifier_role` creates the role, gives it to
every AAD Staff user named as a verifier today (round Interview / Document Verifiers team, an interview
slot, or a candidate's verifier / document verifier; they keep AAD Staff), and moves AAD Staff rules on
CLAT DocTypes (Custom DocPerm) and CLAT reports / the dashboard page (Custom Role) to the new role.
AAD Staff users who are not named as a verifier lose CLAT access: give them the role by hand if they
still need it. Correction reviewers keep their own role. Tests: `TestCLATDocumentVerifierRole`
(`test_clat_patches`).

**Viewing uploaded files (2026-12-17).** Files are private: Frappe opens one only for users who can
read the record it is attached to. A file uploaded from the staff app's form (or any API upload) into a
child-table row was never attached, so only the uploader could open it and everyone else got
*403 Not Permitted*. `documents.attach_child_files` (Candidate and Settings `on_update`) now attaches
such a file, but only an unattached file uploaded by the person saving (as Frappe does for parent
fields): a pasted URL of someone else's file gives no access. Patch `clat_admin_access` attaches the
files already stuck. On the portal, a View link opened after the session ended (24 hours idle since 2026-12-28, or a
password reset) now goes to the login page instead of the bare 403 page. Tests:
`test_staff_upload_in_document_row_opens_for_other_staff`, `test_view_document_after_session_ended_goes_to_login`.

**Candidate portal app (Vue, 2026-12-13).** `/clat-admission` is a Vue 3 + frappe-ui app
(`frontend/src/clat_portal`, entry `clat_portal` in `frontend/vite.config.js`), like the Student and
Parent portals. `slcm/www/clat-admission/index.py` renders the host page with public boot data only
(university name, short name, admissions email); `hooks.website_route_rules` sends
`/clat-admission/<step>` to it. One route per step: `overview`, `form`, `documents`, `submit`,
`interview`, `fee`, `reporting`, `class-xii`, `undertakings`, `helpdesk`; the steps shown and the one
opened first follow the record (`composables/useTabs.js`), and old `#tab` links are moved to the path.
**Layout** (`layouts/PortalLayout.vue`, 2026-12-18): on a desktop (≥ 1024 px) the open step's card runs
down to the bottom of the left column (profile, tabs, admission progress), so both columns end on one
line on every tab; a longer step simply makes the page longer. The card that grows is the step's last
one (Submit has two). The Back / Next row (`components/common/StepFooter.vue`) sits below that line.
Phones are unchanged.
The backend (`slcm.admission.clat.portal`) is unchanged: `services/clat.js` is the only file naming
its methods. The session token stays in the browser tab (`sessionStorage`, same key as before, so a
signed-in tab stays signed in); a 403 outside login shows the login again and keeps the typed form.
**Log out asks first** (2026-12-14): both Log out buttons (top bar, and the "could not open your
record" card) open a "Log out?" popup (`confirmLogout` in `stores/portal.js`); Cancel, Esc or the
close button keep the session. When the form has typed changes not yet saved, the popup warns that
they will be lost (amber). Clicking Log out again while the popup is open opens no second one.
Test: `slcm/tests/clat/ui/clat_portal_logout.spec.js` (logout endpoint stubbed).
Form rules (`utils/formRules.js`) are the same as `form_rules.py` / `_validate_submission`; the
server checks them again. Deployment needs `bench build --app slcm` (the build output is not in git).
Years of passing are 4 digits from 1950 to this year; **Class XII year may be next year**
(2026-12-16), for candidates still in Class XII ("Appearing"). Class X and LL.B. stay capped at this year.


**Office app (Vue, 2026-12-13).** Admission staff do all CLAT work at `/clat-office`
(`frontend/src/clat_office`, host page `slcm/www/clat-office.html`), set in Merriweather with a
sidebar: Dashboard, Candidates, Master (the rounds; renamed from Rounds 2026-12-14, URL still `/clat-office/rounds`), Payments, the Interview Schedule and Outstanding Fee reports,
Undertakings, Mail Templates, Reminder Log and Settings. Candidates and Rounds keep their own pages
(stage actions, document checks, interview slots, verifier board, allotment import, master sheet,
"Fill dates from D") plus an "Edit all fields" / "Edit round" form with Save and Delete. Every other
area uses one generic list (search, filters, paging, select → Edit field / Delete, CSV export, New)
and form (the DocType's tabs, sections, columns, child tables, depends_on, fetch_from) driven by
`slcm.admission.clat.office.get_record_meta`. **fetch_from** (2026-12-14): when a Link changes, the form
reads its dependent fields from the linked record (permission-aware list read), as the desk does:
read-only / plain fetch fields are overwritten, `fetch_if_empty` ones only filled when empty; a new
record that opens with the Link set is filled once; opening an existing record fetches nothing. A
read-only fetched field is not checked as required in the browser (the server sets it on save). Only the record types in `office.RECORDS` are served;
Payments and the Reminder Log are view only. Single saves use Frappe's `/api/v2/document` (its own
permission checks); `office.bulk_update` / `office.bulk_delete` check permission on each record, run
each in its own savepoint and report what failed (max 200 at a time; bulk edit only takes editable
fields the user may write). HTML / Code fields (mail templates) are edited as plain text so Jinja is
kept. Users without read access to CLAT Admission Candidate get a "no access" page; Guests are sent to
the login.

**Candidate portal security.** Candidates log in at `/clat-admission` (changed 2026-12-07; it was a
link-only portal before). The mails link to this login page; the link alone opens nothing.
- **Step 1:** the candidate enters only the CLAT Admit Card Number. The server answers what comes next:
  - a password is already set → **Password** (log in);
  - first visit → **Email me the link** (changed 2026-12-14; it asked the date of birth before).
    `request_first_login_link` mails a one-hour, one-use set-password link to the email registered
    with CLAT, at most one mail per admit card every 2 minutes ("Send again in Ns" on the page).
    The candidate then sets a password: 8 to 128 characters, letters and numbers, not containing
    the admit card. Once a password is set, no more first-visit links are sent (use Forgot password).
  An unknown admit card gets the same first-visit screen and the same reply, so step 1 does not
  reveal whether an admit card exists (only that a password has been set, for candidates who set
  one). The date of birth is asked in the admission form instead ("As given in your CLAT admit
  card."). The patch `clat_login_without_dob` rewords the login help in the saved CLAT mail
  templates (exact old text only; templates the office reworded keep their wording).
- **Forgot password:** a one-hour, one-use reset link goes to the email registered with CLAT.
  The office can also use **Portal → Reset Portal Password** on the candidate. That ends the
  candidate's sessions, and at the next visit they get a set-password link by mail.
- **Set Portal Password (no mail)** (added 2026-12-17): the office sets a known password and gives
  it to the candidate itself, e.g. for test candidates or a candidate who cannot get the mail.
  - Desk form: **Portal → Set Portal Password**. Desk list: tick candidates →
    **CLAT Bulk Actions → Set Portal Password (no mail)…** (one password for all, at most 500).
    Staff app: candidate → **More actions → Set portal password**.
  - Allowed only for users with **write on permlevel 1** of CLAT Admission Candidate (Role
    Permissions; by default System Manager, Admission Admin, CLAT Admin), because a known password
    lets staff sign in as the candidate. Write on the candidate alone (Admission Officer, AAD) is not
    enough. The server checks every candidate before any password changes.
  - Same password rules as the portal. It is set on every record of the admit card, ends older
    portal sessions and lifts a login lock. No mail is sent. The timeline notes who set it (never
    the password).
  - The bulk call (`bulk_set_portal_password`) always runs in the request, never as a background
    job, so the password is not stored with a queued job.
- Passwords are hashed in `__Auth` (as Frappe's user passwords), on every record of the admit
  card, so a candidate allotted again in a later round keeps the same password.
- A login gives a random 256-bit session token, kept in the browser tab's `sessionStorage`
  (closing the tab logs out). Sessions end after 24 hours without use (renewed on use), 7 days after
  the login, at logout or at a password reset (see *Portal sessions survive deploys* below).
- Five failed attempts on one admit card lock it for 15 minutes. Every auth method is also
  rate-limited per IP. Error messages and the reset reply never reveal whether an admit card exists.
- The candidate record shows **Portal Password Set On** and **Portal Last Login** (read-only;
  only the portal sets them, so a form saved by staff cannot wipe them).
- All portal methods are Guest, resolve the candidate only from the session, and are rate-limited
  per IP. Only the candidate's own form fields can change. Allotment data and the University's
  decisions cannot. Financial aid is not on the portal: `save_form` ignores `financial_aid_status`
  and `get_portal_data` returns neither it nor the financial aid links.
- **CLAT data is locked on the form** (2026-12-09). Gender, mobile and alternate
  mobile that came from the Consortium list are shown greyed out ("From your CLAT record") and
  `save_form` ignores them. The hidden candidate field **Consortium Fields** records which ones
  the list gave: set when the candidate is created (import or by hand) and when a re-import fills
  a field. A field the list left empty stays the candidate's to fill. The office corrects CLAT
  data on the desk form; a field the office empties becomes editable on the portal again.
  The patch `clat_lock_consortium_fields` fills Consortium Fields for candidates imported before
  this (a filled field counts as the Consortium's unless the Version log shows the candidate,
  as Guest, filled it from empty). Date of birth is not locked since 2026-12-14: the import still
  fills it, and the candidate confirms or corrects it on the form.
  The note under **Personal details** tells the candidate to raise a helpdesk ticket if a greyed-out
  detail is wrong (since 2026-12-16; it used to say "write to the admissions office").
- Uploads are limited by type and size and checked by content (PDF / JPEG / PNG signatures,
  plus Frappe's own PDF check), and stored as private files.
- The page sets `<meta name="referrer" content="no-referrer">` (a reset link carries a one-time
  token) and `noindex`.

## Deployment

1. `bench --site <site> migrate` creates the DocTypes, page, sidebar and icon. The patch
   `slcm.patches.v2_0.clat_admission_defaults` creates the mail templates and the default
   document checklist. It only fills what is empty, so it is safe to run again.
   The patch `clat_returned_for_correction` renames the mail template "CLAT - Document
   Deficiency" to "CLAT - Returned for Correction". It moves the Settings links itself instead
   of re-saving Settings, because on older sites the document checklist still holds condition
   names ("Category SC/ST/OBC", "EWS", …) that only the next patch, `clat_seat_based_documents`,
   renames. (Re-saving Settings failed UAT migrate on 2026-12-08.)
   `clat_returned_for_correction` must run before `clat_class_xii_and_accommodation`: that patch
   re-saves every unpaid candidate, and a candidate still on "Documents Deficient" / "Deficient"
   fails the Select check. `test_clat_patches` runs both in `patches.txt` order on such a
   candidate; the *CLAT admission* workflow runs it on every pull request that touches
   `patches.txt` or the CLAT code.
   `clat_mails_office_drafts_dec09` (2026-12-09) brings saved templates up to the 2027 drafts
   (fingerprint check: office edits are kept and listed in the log), creates "CLAT - Form
   Reminder" and links it in Settings. Safe to run again (`test_clat_mail_drafts`).
   Default mail subjects in `clat/defaults.py` must stay within 140 characters: a fresh site's
   Email Template subject column is 140 wide until the 500-length property setter reaches the
   table, and `apply_defaults()` fails there otherwise (`test_subjects_fit_a_fresh_site`).
2. No `bench build` is needed (no bundled assets). Restart bench / workers after deploy so the
   new scheduler job is picked up. (CLAT Finance, 2026-12-22: migrate creates the role and its
   permissions; restart so the new `boot_session` hook loads.)
3. In **CLAT Admission Settings**, set *Send Mails From*, *Portal Base URL* (the public site URL),
   and the FAQ / fee links (the financial aid links are kept for the office but not shown on the portal). Review the templates and the document list.
4. Razorpay Settings must already be configured, as they are for the existing admission payments.
   Add the site's webhook if it is not set up yet.

## Open points for the office

- Housing fee for Bengaluru residents: the notification gives one fee table for everyone, and
  the system charges it as published. Change the fee structure if residents should not pay housing.
- The correction mail is new. The 2026 notification has no route back after a failed verification.
- Confirmation Fee status comes from the Consortium, either by re-importing its list (column
  *Confirmation Fee*) or by ticking it on the candidate.

## Finance items (2026-12-13)

From Finance's "CLAT - Frappe - Finance requirements":
- **Offline payment (bank transfer):** on the portal's Fee step a candidate with the fee link can send
  the payment details: date, Transaction ID / UTR, amount, account holder, bank, IFSC and the proof
  (one at a time; UTR unique; the fee can be paid in several transfers, see *Fee paid in parts* below). They become a **CLAT Offline Payment** (Pending Verification, shown as *Awaiting Approval*). The office
  (Offline Payments in the office app, or the candidate's Fees tab) views the proof and **Accepts**:
  the fee is booked as Offline with the receipt and the fee received mail. **Reject** needs a reason;
  the candidate gets the "Offline Payment Not Accepted" mail and can send the details again.
  In *Office check* the office records the **Settlement Date** (date picker: when the money reached
  the University's account) and the **University Bank Account** it was credited to (2026-12-18;
  office-only). The account is a dropdown: HDFC Bank General 50100508244465 (default, filled in on
  every new or saved payment left empty), ICICI Bank General 231701001061, UBI Bank General
  520101045114133, UBI Bank PACE 520101045120011. Patch `clat_offline_payment_default_bank` fills the
  default on existing payments (not Rejected ones).
  **Receipt No.** (`receipt_number`, read-only): see *Electronic Fee Receipt for each payment* below
  (each approved transfer has its own number since 2026-12-20; pending and rejected transfers have
  none). It is a column in the office Offline Payments list. The office
  record lists now show up to 6 "in list view" fields besides the title column (the title no longer
  takes one of the slots), so the list shows Amount Paid and Receipt No. The Offline Payments list opens with
  Receipt No., Candidate, then Candidate Name (with the payment ID under it) and the rest: a section in
  `config/sections.js` can set `leadColumns` to show list columns before the title column.
  Report: **CLAT Offline Payments** (shows the settlement and Receipt No., after the payment ID).
- **Fee collection report:** **CLAT Fee Collection**, the NLSAT format (Student ID, CLAT Admit Card
  Number in place of the application number, payment / settlement dates and status), online
  (Razorpay Payment Requests) and offline (accepted bank transfers).
- **Zoho upload:** the Fee Payment Zoho Journal Upload has the source **CLAT University Fee**: online
  payments from the Razorpay settlement (as NLSAT, same MID) and accepted bank transfers. One credit
  line per component (Admission, Tuition and Facilities net of the CLAT fees and the aid, Housing,
  Refundable Deposit), all to **Fees Received in Advance** (Finance's mapping); the debit is the NLSAT
  bank account, or for bank transfers Settings → Zoho Bank Account (bank transfers).
- **University financial aid (fee waiver):** a waiver **per component** since 2026-12-15 (see *Finance
  fee items, 2026-12-15* below); before, one amount adjusted against Tuition and Facilities.
  Approved after payment, the paid fee is not changed (reimbursed instead).
  Patch `clat_finance_items` adds the mail template and recomputes unpaid candidates with approved aid.

## Form reminder the same evening (2026-12-14)

The Admissions Office's day: the CLAT list arrives ~10:00, the allotted candidates are uploaded and get
the login mail by ~12:00, and they have 24 hours (form deadline 12:00 the next day). The **first
reminder** goes the same day at **20:00** to candidates still at Form Sent.

- Reminder Rules have an optional **Send at** time. A rule with a time is checked every 15 minutes
  (`scheduler.send_timed_stage_reminders`) and sends on its day once the time has passed; rules
  without one stay in the daily 10:00 run.
- "Days after reaching the stage" + Send at: only candidates who were already in the stage at that
  time (a form sent at 21:30 does not get the 20:00 reminder late). Each reminder once (Reminder Log).
- The rule (Form Sent, 0 days after, 20:00, "CLAT - Form Reminder", the office's reminder draft) is
  added switched on by patch `clat_form_evening_reminder`.

## Bulk mail from the Candidates list (2026-12-14)

Staff app → **Candidates** → **Send mail**. One personal mail per candidate.

- **To** (2026-12-14): *Send mail* works with or without ticked rows. The ticked candidates come in
  as recipients; more are added by name or admit card (digits = admit card, as the list's search),
  or **Add all** of a round (up to 1,000 per send; ones already in the list are not added twice).
  Each can be removed, or *Remove all*. Search only finds candidates the user may see; the server
  still checks write permission on every recipient. Changing the list in the dialog does not change
  the ticks on the page.

- **Mail template**: any enabled "CLAT - …" Email Template, or *Write my own mail*. The subject and
  text can be changed for this send only; the saved template is not touched. *Insert field* adds a
  candidate detail (same list as the Mail Templates editor) at the cursor.
- **Attachments**: files from the computer, up to 5, 10 MB together. They are uploaded as private
  files and go with every mail.
- **Preview as**: the mail rendered for any of the ticked candidates (not sent). A template syntax
  mistake shows here and blocks *Send*.
- *Send to N* asks once more, then sends. Each candidate is filled in on its own: one without an email,
  or one missing a detail the text uses (e.g. `offline_payment` in a stage-only template), is listed
  as *not sent* and the rest still go. More than 20 candidates run in the background and the sender
  gets a notification.
- A whole filtered list can be mailed: tick the header box, then *Tick all N matching these filters*
  (up to 1,000).
- Each sent mail adds an Info comment on the candidate ("Mail sent: <subject> (from <template>) with
  N attachment(s)"). Reply-to and CC follow CLAT Admission Settings, as the stage mails.
- Access: **write** permission on every selected candidate (checked on the server for each one,
  so a verifier reaches only their own candidates). Code: `slcm/admission/clat/bulk_mail.py`
  (`get_options`, `get_template`, `send_bulk_mail`), `BulkMailDialog.vue`, `AttachmentPicker.vue`.

## Portal documents (2026-12-14)

Public files on the candidate portal: FAQs, brochure, fee structure, Admission Notification and so on.

- **Where they are edited:** CLAT Admission Settings → General → **Portal documents** (desk form or
  the office app's Settings page; the Settings' own permissions decide who can edit). Each row: Title,
  File, For (All / UG / PG), Show on portal, Order (lower first), Description (one line).
- **Also listed:** the **Admission Notification (PDF)** of every **Active** round, titled
  "Admission Notification – <round>", with its date and the round's level. Draft and Closed rounds
  are not listed.
- **Login page** (`/clat-admission`, before login; `components/auth/LoginPage.vue`, redesigned
  2026-12-15): a maroon welcome band ("Welcome to the <university> admission portal") with the
  login card beside the welcome text (below it on a phone), then **How admission works** (the five
  steps of the progress list after login), then the **Documents & notices** card. With no documents
  that card is not shown and the login card keeps its place in the band. A load error shows in full with **Try again**. Download per row and All / UG / PG buttons when both
  levels have documents. Since 2026-12-14 the UG / PG buttons and row labels are the names of that level's enabled
  CLAT Programmes (e.g. *B.A., LL.B. (Hons.)*), sent by the server as `level_label`. No documents → no card.
  The **Need help?** card was removed from the login page on 2026-12-17 (the Helpdesk tab after login
  is where candidates raise a ticket).
- **After login:** Helpdesk → the same list for the candidate's programme (their level + All), above
  Useful links (the FAQ link and the other Settings links stay as they are).
- **Security:** guest GET endpoints, rate-limited per IP: `portal.list_public_documents(level)`
  (60/min) and `portal.download_public_document(id)` (30/min), in
  `slcm/admission/clat/public_documents.py`. The list carries ids (`doc:<row>`, `round:<round>`),
  never file paths. A download is allowed only for an id that is listed right now (shown row or
  Active round); anything else is a 404. Files are streamed, so private files work and no other
  file of the site can be reached. Only upload documents that may be public.
- **Logged in to the site in the same browser** (fixed 2026-12-14): a browser also logged in as a
  Website User (an applicant or student) got "Not permitted" on the CLAT login page, because
  `slcm/security/api_guard.py` closes every `slcm.admission.*` method to website users. The guard
  now lets through the CLAT portal's Guest (`allow_guest`) methods under `slcm.admission.clat.portal.`
  only; they identify the candidate by the portal token, never the site user, and anyone may call
  them logged out anyway. Staff-only CLAT methods stay closed (`slcm/security/test_api_guard.py`).
- Code: DocType **CLAT Portal Document** (child of Settings), `components/common/PublicDocuments.vue`,
  `composables/usePublicDocuments.js`, `components/auth/LoginPage.vue` (login page), `components/helpdesk/HelpLinks.vue`.
- Tests: `bench --site <site> run-tests --module slcm.admission.doctype.clat_admission_candidate.test_clat_portal_documents`;
  e2e `slcm/tests/clat/ui/clat_portal_documents.spec.js`.
- Deployment: `bench migrate` (new DocType + Settings field), `bench build --app slcm`, restart.

## Helpdesk on the candidate portal (2026-12-14)

Portal → **Helpdesk** (`/clat-admission/helpdesk`, a new ticket at `/clat-admission/helpdesk/new`, one
ticket at `/clat-admission/helpdesk/<ticket>`).

- Candidates are not Frappe users, so the Helpdesk customer portal (which the NLSAT portal shows in an
  iframe) cannot serve them. The portal has its own Helpdesk tab, laid out as that customer portal
  (2026-12-18):
  - **List:** a table (ID, Subject, Topic, Status, Last updated; cards on a phone), search by ID or
    subject, a status filter (Open, Waiting for your reply, Resolved, Closed), Refresh, "n of m".
  - **New ticket:** the candidate's details read only (name, admit card, programme, rank, email,
    mobile), Topic, Subject, and the question in Helpdesk's message box (who is writing, the text, the
    paperclip for up to 3 files of the portal's allowed types and size, Submit).
  - **Ticket:** breadcrumb, **Activity** (avatars, "Admissions Office" for the office, times as
    "2 hours ago"), the reply box, and a **Ticket details** panel (ID, status, topic, team, raised,
    last updated).
  - **Close ticket** (Helpdesk's customer "Close"): unanswered → a confirm; answered and HD Settings
    *Feedback mandatory* on → **Rate this ticket** (1–5 stars, one of the HD Ticket Feedback Options
    for that rating, an optional comment ≤ 1000 characters), saved on the ticket's feedback fields.
    Endpoint `close_ticket` (token, own ticket only; the server re-checks the rating and the option).
- There is no separate Help tab (2026-12-14): its links and the Admissions Office email show as
  **Useful links** under the ticket list (`components/helpdesk/HelpLinks.vue`). Since 2026-12-22 they
  are **Admission Notifications and FAQs** (Settings `faq_url`, https://www.nls.ac.in/programme/ba-llb-hons/#admission),
  **Financial Aid for students** (Settings `financial_aid_policy_url`,
  https://www.nls.ac.in/information/students/financial-aid-for-students/) and **Fee details** (the
  programme's URL, only when set). The PM Vidyalaxmi link is no longer shown there (the form still asks
  about the loan). Patch `clat_helpdesk_useful_links` fills the two URLs where Settings has none;
  an URL already set is kept. Both URLs are also used in mails (FAQ link; financial aid policy line). Old `/clat-admission/help` and `#help` links
  open Helpdesk.
- Tickets are ordinary **HD Tickets**: ticket type **CLAT Admission**, Type of Issue (Application
  Form, Documents, Interview, Fee and Payment, Reporting and Hostel, Portal Login / Technical, Other),
  raised by the candidate's email, Raised By label **CLAT Candidate**, link field **CLAT Candidate**
  (`clat_candidate`) on the ticket, Name / ID filled with the candidate name and admit card.
- The ticket type's team is **CLAT Admission Team**: every ticket lands there. Add the agents on the
  HD Team form (Helpdesk → Teams); the team's round-robin rule assigns them. A Type of Issue can be
  given its own team on **HD Ticket Type Of Issue**.
- Agents answer in the Helpdesk app as usual. The candidate sees the mail conversation as plain text
  (never agents' internal comments) and gets the reply by email; the mail's ticket link opens the
  CLAT portal (`HDTicket.portal_uri` in the Helpdesk app, for tickets with `clat_candidate`).
  A reply from the candidate reopens a resolved ticket; a closed (or rated) ticket takes no replies.
  The status **Closed** counts as closed even though Helpdesk files it under the category Resolved
  (before 2026-12-18 such a ticket showed "Resolved" with a reply box, and the reply failed).
  The "Raised by … from the CLAT Admission portal" note on the first message is for the office only.
- Security: every endpoint is Guest + the portal session token, rate-limited, and reaches only tickets
  linked to the candidate's own records (all rounds of the admit card); another ticket is "not found".
  Files are checked as portal uploads (type, size, content) and served only from that ticket's messages.
  Code: `slcm/admission/clat/helpdesk.py` (endpoints re-exported from `portal.py`), `HelpdeskPage.vue`,
  `components/helpdesk/`.
- Setup: patch `clat_helpdesk_team` (`helpdesk.setup()`) creates the team, ticket type, Types of Issue,
  Raised By label and the HD Ticket field. It only adds what is missing and does nothing without the
  Helpdesk app.

### Helpdesk in the CLAT office (2026-12-18)

Office (`/clat-office`) → **Helpdesk** (`/clat-office/helpdesk`, in Setup just before Settings): the CLAT tickets for staff.

- **Who sees it:** the menu shows when the user may read HD Tickets (`get_boot` → `can.helpdesk`,
  `helpdesk.can_see_tickets`); no role names. A CLAT Admin gets it once made a Helpdesk agent of the
  CLAT Admission Team (automatic, see above). The endpoint checks CLAT office access and Helpdesk access
  again, and lists through `frappe.get_list`, so Helpdesk's own rules apply (with *Restrict tickets by
  team* on, an agent sees their teams' tickets only).
- **What it shows:** tickets of the ticket type *CLAT Admission* or raised from the portal; tabs Open,
  Waiting on candidate (Helpdesk *Replied*), Resolved, Closed (the status Closed) and All, with counts;
  search by ID, subject, candidate name, admit card or email; ID, subject (topic · team), candidate
  (link to the candidate page), status, assignees, last updated; 50 a page. The tab stays in the URL.
- **Replying** stays in the Helpdesk app (editor, assignment, SLA, canned replies): a click anywhere on a
  ticket's row opens `/helpdesk/tickets/<ticket>` in a new tab (since 2027-01-01; before, only the ID and
  subject). The candidate's name still opens the candidate and the tick box only ticks. **Open Helpdesk**
  opens the Helpdesk ticket list. Test: the Helpdesk case in `clat_office_lists.spec.js`.
- **Edit and delete (2026-12-31), CLAT admins only:** tick tickets (or all on the page) → **Edit field**
  (Status, Priority, Team, Topic) or **Delete** (asks first; permanent). It needs delete permission on
  CLAT Admission Candidate plus Helpdesk's write / delete on each ticket: Helpdesk alone gives every
  agent delete, so verifiers and finance staff who are agents get no tick boxes. Only CLAT tickets, at
  most 200 at a time; Team offers the CLAT teams. Each ticket is saved as in the Helpdesk app (a reply
  is needed before closing; closing may mail the candidate the feedback request, per HD Settings), and
  the ones that fail are listed with the reason. Endpoints: `helpdesk.office_ticket_actions` (GET),
  `office_update_tickets`, `office_delete_tickets` (POST); page: `BulkBar.vue` with its `api` prop.
- Code: `helpdesk.office_tickets` (GET), `frontend/src/clat_office/pages/HelpdeskPage.vue`, menu in
  `config/sections.js`.

### Tests

- `bench --site <site> run-tests --module slcm.admission.doctype.clat_admission_candidate.test_clat_bulk_mail_helpdesk`
  (`test_office_helpdesk_page`: menu and list for an agent CLAT Admin, a non-agent CLAT Admin and an
  agent outside the CLAT office; another team's ticket hidden; search; tabs;
  `test_office_edits_and_deletes_ticked_tickets`: admin, verifier agent, no role, other teams' tickets)
- Browser: `cd slcm/tests/clat/ui && CLAT_OFFICE_SID=<sid> CLAT_PORTAL_TOKEN=<token> npx playwright test`
  (9 tests: list filters, raise, reply, close with and without a rating; writes are canned, nothing
  is sent). Token: `slcm.tests.clat.session.make_portal_token`.

### Deployment (bulk mail + Helpdesk)

1. Deploy the **helpdesk** app change together with slcm (`hd_ticket.py` `portal_uri`).
2. `bench --site <site> migrate` (runs `clat_helpdesk_team`).
3. `bench build --app slcm` (the Vue apps' build output is not in git), then restart.
4. Add the agents to **CLAT Admission Team**.

## Fee structure in Settings (2026-12-14)

> Superseded the same day by *Programmes as records*: the fee structure is now on each CLAT
> Programme. Kept for the history of the patch.

The fee table moved from each round to **CLAT Admission Settings → Fee Structure**, so the office
enters it once per programme instead of on every round.

- **Fee Structure (BA LLB)** is used by every UG round, **Fee Structure (LLM)** by every PG round.
  Rows and columns are the same as the old round Fee Table (CLAT Round Fee). Total Fee and Net Fee
  Payable are worked out on save; the same category group twice is refused.
- In the office app the table shows every fee column (Student Refundable Deposit, Total, both
  "Less" fees, Net) like the desk grid: office child tables list the *In List View* fields while
  their *Columns* widths fit in 10 (default width 2), and scroll sideways on narrow screens.
- **Payment Gateway** (default Razorpay) moved to the same tab; the University Fee payment link uses it.
- Saving a changed fee structure queues a job that re-saves every unpaid candidate of that
  programme in rounds that are not **Closed**, so their fee follows the new figures. A candidate who
  fails to save is logged (Error Log "CLAT fee refresh failed") and the rest go on.
- A candidate whose group has no row gets no fee; sending the fee link says which programme's fee
  structure is missing the row.
- Rounds no longer have a Fee Table tab. The round's setup checklist shows *Fee Structure filled*
  from Settings, and its *Set up* button opens Settings. New rounds no longer copy fees.
- Patch `clat_fee_structure_to_settings` copies the latest round's fee table of each programme (and
  its gateway) into Settings when the Settings table is empty. An empty gateway becomes Razorpay,
  also on a site whose rounds never had a gateway column. The old round rows stay in the
  database, unused. Fees are per programme, not per CLAT year: update the structure when the new
  year's notification is published, after closing the previous year's rounds.

## Programmes as records (2026-12-14)

CLAT admission started with two fixed programmes, BA LLB (UG) and LLM (PG), wired into the code and
into pairs of Settings fields. A programme is now a **CLAT Programme** record, so a new programme
needs no code change: add the record, fill it in, start a round.

**Adding a programme** (office app → *Programmes* → New Programme, or desk → CLAT Programme):

1. **Short Name** (e.g. *BBA LLB*): the record's name, used in round titles, the office app,
   reports and the dashboard filter. Set once; it cannot be changed later.
2. **Programme Name in Mails** (e.g. *B.B.A., LL.B. (Hons.)*): what candidates see in mails
   (`{{ programme_name }}`), on the portal and in the Annexure-I undertaking.
3. **Level** UG or PG. The level carries the rules that differ between UG and PG: Class XII vs LLB as the
   qualifying exam (portal form, Annexure-I), on-campus vs off-campus housing, LLB required to submit,
   Student Master *Level of Study*. Document requirements, undertakings, portal documents and stage
   reminder rules set to UG or PG apply to every programme of that level.
4. **SLCM Programme**: the Programme a confirmed candidate's Student Master gets; a new round starts with it.
5. **Fee Structure**: one row per category group (same table and rules as before).
6. **Mails for this programme**: Admission Form, Provisional Acceptance and University Fee Payment
   mails (Email Templates). Copy an existing "CLAT - …" template under Mail Templates and change its
   wording first. Every other CLAT mail is shared and stays in Settings → Mail Templates.
7. **Fee Details URL** and **Financial Aid Application Form URL** (empty = the one in Settings).
8. Then create a round and pick the programme (*New round* in the import dialog offers the enabled
   programmes; the round title becomes `CLAT <year> - <Short Name> - <list> List`).

**Rules**

- A round's **Programme** (`clat_programme`, required) sets its *Programme Level*; its *SLCM
  Programme* defaults from the programme. The office New Round form shows both as soon as the programme is
  picked (fetch_from; before 2026-12-14 the level stayed "—" until saved and Create asked for them). A round saved with only a level (older callers, the demo
  data) gets that level's first programme. A disabled programme cannot start a new round; its
  existing rounds keep working.
- Candidates carry the round's programme (`clat_programme`, fetched) next to the level.
- Fees, the three programme mails and the two links come from the candidate's programme
  (`slcm.admission.clat.programme_of`). A missing programme mail says which programme to fix.
- Changing a programme's fee structure re-saves its unpaid candidates in rounds that are not
  Closed (as before). Changing its level updates its rounds and re-saves their open candidates
  (background job `sync_programme_level`), so document rules follow.
- A programme used by a round or candidate cannot be deleted (Frappe link check).
- Office app: new **Programmes** sidebar item (generic list and form); Settings → Fee Structure lists the
  programmes with links; Rounds, the round page, Candidates and the candidate page show the
  programme's short name. Desk dashboard: the *Programme* filter and breakdown use CLAT Programme;
  saved filters with UG / PG are dropped once. Reports *CLAT Outstanding Fee* and *CLAT Fee
  Collection*: the *Programme* filter is a CLAT Programme link (an older `programme_level` filter
  still works).
- Access: System Manager, Admission Admin and Admission Manager edit programmes; AAD, Admission
  Officer, CLAT Document Verifier, slcm_FINO Officer and CLAT Correction Reviewer read them.

**Removed from CLAT Admission Settings**: Fee Structure (BA LLB) / (LLM), Admission Form, Provisional
Acceptance and University Fee Payment Mail (BA LLB) / (LLM), Fee Details URL (BA LLB) / (LLM),
Financial Aid Application Form URL (LLM), and the hidden per-programme verifier lists (verifier
teams have been on each round since 2026-12-13). *Financial Aid Application Form URL* stays as the
default for every programme.

**Shared mail wording to check when adding a programme**: the default *CLAT - Form Received* text
says "5-year" before the programme name for every UG candidate, and *CLAT - Reporting Day* promises
on-campus housing to eligible UG candidates. Edit those templates if the new programme differs.

**Patch** `clat_programmes` (post model sync, safe to run twice): creates *BA LLB* and *LLM* when
missing (a site with rounds or saved CLAT settings), moves the Settings values above onto them (a
value already on a programme is kept), links every round to the first programme of its level and
every candidate to its round's programme, then deletes the old Settings values. Fresh sites get
both programmes from `apply_defaults` (`apply_programme_defaults`).

**Tests**: `test_new_programme_needs_no_code_change`, `test_round_with_only_a_level_gets_that_levels_programme`,
`test_programme_fee_structure_totals_and_duplicates`, `test_programme_fee_change_refreshes_unpaid_candidates`
(test_clat_admission_candidate); `test_programmes_patch_moves_settings_values_to_programmes`,
`test_programmes_patch_creates_a_missing_programme` (test_clat_patches); Playwright
`slcm/tests/clat/ui/clat_fee_structure.spec.js` (Settings → programmes, Programmes list and form, New round
programme picker, round shows its programme).

**Deployment**: `bench --site <site> migrate` (runs `clat_programmes`), `bench build --app slcm`
(office and portal build output is not in git), restart. Then check each programme's fee structure,
mails and SLCM Programme under *Programmes*; set the LLM programme's *SLCM Programme* if no LLM round
existed yet.

## Fee wording, offline payment notes and fee set by hand (2026-12-14)

From the Admissions Office's review of the portal Fee step.

- **Fee Structure** (was *Fee Certificate*): the portal button, the office Fees tab and the desk Fee
  menu say *Fee Structure (PDF)*; the PDF heading is **FEE STRUCTURE** and the file
  `Fee-Structure-<admit card>.pdf`. The print format keeps its name *CLAT Fee Certificate*. Portal note
  under it: "Please note that this document may be used for educational loan purposes, as it outlines
  the fee structure for the entire duration of the programme."
- **Fee Receipt** note on the portal (paid fee): "This document may be submitted to the bank upon
  disbursement of the educational loan or retained for future reference."
- **Offline payment, Important Notes** on the portal (above the bank transfer form): status stays Unpaid
  until the details for the full amount are submitted and updated; 3-4 working days to verify; offline
  payment is only for candidates with an educational loan; others raise a support ticket (link to the
  portal Helpdesk).
- **Offline payment status labels**: the stored values stay *Pending Verification / Accepted /
  Rejected*; the portal, the office Fees tab and the **CLAT Offline Payments** report show them as
  **Awaiting approval / Approved / Rejected**. On the portal *Awaiting approval* is orange, bigger and
  bold. The report's Status filter offers the same labels (a stored value still works).
- **Edit fee by hand** (`fee_set_by_hand`, Fees tab): the Admissions Office can change Admission Fee,
  Tuition and Facilities Fee, Housing Fee, Refundable Deposit, Less: Counselling Registration Fee and
  Less: Confirmation Fee for one candidate. While ticked the fee structure no longer overwrites them;
  *Total Fee* (Admission + Tuition + Housing + Deposit) and *Net Fee Payable* (Total − the two CLAT fees −
  University Financial Aid) are still added up. Untick to go back to the fee structure. Negative amounts
  are refused. Once the University Fee is **Paid** the amounts and the tick are locked (receipts are
  issued against them).
- **Access**: the tick and those six amounts are at **permlevel 1**. Every role that reads the candidate
  reads them; **System Manager** and **Admission Admin** write them (Role Permissions; add write at
  level 1 for another role to let it edit fees). Other staff saving a candidate can't change them (Frappe
  puts the stored values back).

- **Correcting offline payment details** (office app → Offline Payments → a payment): the payment
  details (date, UTR, amount, account holder, bank, IFSC, proof) are at **permlevel 1**; **System
  Manager** and **Admission Admin** can correct them while the payment is *Pending Verification* and
  after it is *Accepted* (2026-12-15). They
  go through the same checks as the portal (IFSC format, UTR format and unique, amount > 0, no future
  date). Each correction adds a comment on the payment ("Payment details corrected by the office: …";
  the version history has the old values). A new proof uploaded there is attached to the payment, so
  every reader can open it. **Accepted** payments: the correction is carried to the fee booked on the
  candidate (`resync_offline_transfers`), so the Fee Receipt / Electronic Fee Receipt show it; the
  receipt number stays. Fee booked from the transfers alone: Payment Reference (UTRs), Bank, Fee Paid
  On (latest transfer date) and the amount paid are rebuilt from them. Fee completed by *Record Offline
  Payment*: only this transfer's UTR / bank are swapped and the amount changes by the difference.
  **Amount corrected down below the Net Fee Payable** (the bank statement shows less): while the
  candidate is at *Fee Paid* the fee is set back to unpaid: University Fee *Pending*, status *Fee
  Pending*, payment amount / date / mode / reference / bank cleared, *Received by bank transfer* = the
  accepted transfers, the receipt number kept (reused when the fee is booked again). A comment on the
  candidate keeps the old booking (amount and reference: a balance recorded directly must be recorded
  again); no mail is sent, the office tells the candidate. The candidate can then send the balance by
  bank transfer; the fee scheduler treats it as any unpaid fee (Overdue / cancel after the deadline, per
  Settings). Once the candidate has moved on (Admission Confirmed, Enrolled, …) this is refused. A part payment
  (fee still Pending): *Received by bank transfer* is updated; if the corrected amount now covers
  the fee, it is booked as paid with the fee received mail, as Accept would. Each correction adds a
  comment on the candidate too. **Rejected** payments stay locked (server-side): the candidate sends
  new details instead. Accept /
  Reject are disabled while the form has unsaved edits, so they always act on the saved details. The
  candidate of a payment can't be changed (`set_only_once`), and *Remarks* is read-only (it is the
  reason sent with Reject). The office app can't create, delete or bulk-edit offline payments
  (`edit_only` in `office.RECORDS`; `can.bulk_edit` in the record meta).

- **Electronic Fee Receipt layout**: *Payment Reference* (was *Instrument No*) and *Payment Date* (was
  *Instrument Date*); only the fee components the candidate is charged are listed (Admission Fee,
  Tuition and Facilities fee, Housing Fee, Refundable Deposit; a zero component has no row, rows are
  numbered in order); "\*\*\* This is a computer generated receipt, hence it does not require
  signature/seal. \*\*\*" is centred at the bottom of the page, above the footer line.
- **Remarks on the Electronic Fee Receipt**: only the transfer's own *Receipt Remarks* (CLAT Offline
  Payment), as plain text. None written, or a payment that is not a bank transfer (online, or recorded by
  Finance): no Remarks line. The general *E-Receipt Remarks* in CLAT Admission Settings was removed on
  2026-12-31 (see *Electronic Fee Receipt: no general remarks*).
- **Fee Receipt** (2026-12-15): rows only for the fees the candidate is charged (Admission, Tuition,
  Housing, Refundable Deposit, Confirmation Fee and Counselling Registration Fee paid to CLAT). University
  Financial Aid is a **Less** row (shown as "- amount") and the **Total is the fee less the aid**, so the
  rows add up (before, the aid was listed as a plus row under a Total without it). The payment line reads
  *Receipt No. · Payment Date · Payment Mode · Payment Reference · Bank*. Its note comes from Settings →
  **Fee Receipt Remarks** (`fee_receipt_remarks`; empty = Finance's wording about the CLAT fees, shown only
  when there are CLAT fees). It is a template worked out per candidate: `{{ clat_year }}`,
  `{{ academic_year }}`, `{{ allotment_list }}`, `{{ candidate_name }}`, `{{ payment_mode }}`,
  `{{ amt(clat_fees) }}`, `{{ amt(financial_aid) }}`, `{{ amt(amount_paid) }}`, `{{ doc.<field> }}`, and
  `{% if … %}` conditions. A syntax mistake is refused on save; a template that fails when printed is
  logged (Error Log "CLAT receipt remarks") and the default wording prints. Jinja method
  `clat_receipt_remarks(doc, kind)` (`slcm/admission/clat/receipt.py`). Without a signature image, "\*\*\* This is a computer generated receipt…
  \*\*\*" is centred at the bottom, as on the Electronic Fee Receipt.
- **Portal Fee step once paid** (2026-12-15): the table ends with *Net Fee*, *Less: Amount Paid* and
  **Balance Payable** (₹0 in green; what is left, in red, if a payment was short) instead of *Net Fee
  Payable*, and the "Pay by …" deadline line is hidden. Unpaid: unchanged (*Net Fee Payable*).
- ~~No Electronic Fee Receipt on the portal~~ (2026-12-15, reversed 2026-12-20): see *Electronic Fee
  Receipt for each payment* below.
- **Electronic Fee Receipt for each payment** (2026-12-20; Finance: "available against each transaction
  even if partial payment is captured", Vidya's mail of 2026-12-14 point 2):
  - *Receipt numbers*: every bank transfer the office approves gets the next number of the receipt
    series (`CLAT Offline Payment.receipt_number`, given in `validate` when it becomes Accepted, never
    taken back). A fee booked from approved transfers alone takes the **first** transfer's number as the
    candidate's Receipt No. (no extra number); online payments and a balance Finance records directly
    get a number of their own (`receipt.next_receipt_number`, `_transfers_receipt`).
  - *The receipt*: the same print format, *CLAT Electronic Fee Receipt*, printed for one transfer
    (`receipt.payment_receipt_pdf`, Jinja `clat_e_receipt_payment`): its receipt number, approval date,
    UTR, bank, payment date and amount. A part payment has one line, *University Fee, AY … (part
    payment)*, and a line *Net Fee Payable · Received so far (with this payment) · Balance*; a single
    transfer for the whole fee lists the components as before. Printed for a fee paid by transfers
    without naming one (desk Fee menu), it shows the latest transfer.
  - *Mail*: approving a part payment sends the new **Part Payment Received** mail (Settings →
    `tpl_offline_payment_accepted`, template "CLAT - Part Payment Received", stamp
    `offline_payment_accepted_mail_sent_on`) with that transfer's e-receipt; the transfer that completes
    the fee sends the *Fee received* mail with its own e-receipt. The office Accept dialog offers the
    mail tick-box for both.
  - *Portal* (payment history): each approved transfer shows *Receipt No.* and an **E-Receipt** link
    (`download_receipt(kind="e_receipt", payment=<transfer>)`, the candidate's own approved transfers
    only); the paid online payment shows **E-Receipt** and **Fee Receipt**. A fee paid by transfers has
    no e-receipt of its own (refused without `payment`).
  - *Office*: Fees tab lists each approved transfer with its Receipt No. and **E-Receipt**; the offline
    payment page has **E-Receipt <no.>**; staff download `receipt.download_payment_receipt(payment)`
    (read permission on the transfer and the candidate). The fee-level *Electronic Fee Receipt* button is
    hidden for a fee paid by transfers. The Fee Receipt's payment table shows each payment's own number.
  - Patch `clat_offline_payment_own_receipts`: existing approved transfers get their own numbers (a fee
    paid by transfers keeps its number on the first one; copies of the candidate's number get a new
    one), pending / rejected lose any, and the new mail template is created. Safe to run again.
    `clat_offline_payment_receipt_number` (2026-12-18, copied the candidate's number) is now a no-op.
  - Not changed: Report *CLAT Fee Collection* still shows one row per candidate for offline fees.
- **Pay button label** (2026-12-15): "Pay ₹… **again**" only when the newest online attempt *Failed* or
  was *Cancelled*. Clicking Pay creates a Payment Request at once, so a checkout opened and closed
  without paying leaves a *Pending* attempt; the next Pay reuses that request, so the button stays
  "Pay ₹…" (before, any earlier attempt added "again").
- **Both receipts, online payments**: Payment Reference is the gateway's payment id (Razorpay or
  Easebuzz) and Bank is that gateway (the Electronic Fee Receipt said "Razorpay" for Easebuzz payments).
- **Fee paid in parts by bank transfer** (2026-12-15):
  - *Portal*: after a transfer is accepted (or while one awaits approval) the candidate can **Add another
    bank transfer** until the fee is covered. The form is pre-filled with what is still open and refuses
    more than *net fee − accepted − awaiting approval* (₹0.50 tolerance). A line shows *Received ·
    awaiting approval · balance · you can still send details for*. The fee table shows *Less: Received
    by bank transfer* and the balance.
  - *Online Pay is paused* once any transfer is accepted or awaiting approval ("pay the balance by bank
    transfer too"), so a fee is never split between online and offline.
  - *Office Accept* (`CLAT Offline Payment.accept`, dialog fed by `fee_position`) says whether this transfer
    **completes** the fee or is a **part payment**:
    - Complete: the fee is booked once as *Offline* for the sum of the accepted transfers (UTRs and banks
      joined, latest payment date), with the receipt and, if ticked, the fee received mail.
    - Part: only the new field **Received by bank transfer** (`offline_received`, read-only) on the
      candidate is updated and a comment is added; the fee stays Pending. Since 2026-12-20 the transfer
      gets its own receipt number and the *Part Payment Received* mail with its e-receipt (if ticked).
  - Accepting a transfer for a candidate whose fee is already Paid is refused (reject it instead).
  - **Record Offline Payment** (desk/office direct action) counts the accepted transfers and refuses an
    amount that would leave a balance. Amount 0 is allowed when the accepted parts already cover the fee.
  - *Office Fees tab*: "Received by bank transfer ₹X of ₹Y · balance ₹Z".
  - *Report CLAT Outstanding Fee*: new columns **Received (bank transfers)** and **Balance Outstanding**.

**Tests**: `test_fee_receipt_aid_total_layout_and_remarks`, `test_e_receipt_layout_and_no_general_remarks`, `test_office_corrects_offline_payment_details`, `test_admin_sets_fee_by_hand` (Admission Officer can't, Admission Admin can, totals, untick,
paid lock, office meta read-only flags), `test_fee_paid_in_parts_by_bank_transfer`,
`test_record_offline_payment_counts_accepted_parts`, `test_office_corrects_accepted_part_transfers` and the report labels/filter in `test_offline_payment_from_portal`
(test_clat_admission_candidate); Playwright `slcm/tests/clat/ui/clat_fee_documents_offline.spec.js`.

**Deployment**: `bench --site <site> migrate` (new fields incl. `offline_received`, permlevel 1 permissions, print formats; the
new Jinja method in hooks needs the restart),
`bench build --app slcm`, restart. If the site has **Custom DocPerm** rows for *CLAT Admission
Candidate* or *CLAT Offline Payment* (Role Permissions Manager), add the level 1 read rows there too, or staff lose sight of the
fee amounts.

## Finance fee items, 2026-12-15 (second pass)

Finance's list of 20 fee points (A Electronic Fee Receipt, B Fee Structure, C fee payable display,
D offline payments, E financial aid). Points done earlier in this file are unchanged; this pass closes
the rest.

- **University Financial Aid by component (E19, E20)**, as SLCM's *University Financial Aid*
  (Tuition & Facilities / Hostel & Mess). Candidate → Fees → Financial aid:
  - **Fee Waiver: Tuition and Facilities Fee** (`aid_tuition_fee`) and **Fee Waiver: Housing Fee**
    (`aid_housing_fee`), entered by the office with University Financial Aid = Approved. Never on the
    Admission Fee or the Refundable Deposit (no field for them).
  - *Financial Aid Approved (total)* (`financial_aid_amount`) is now read-only: the two added up.
  - Caps: the tuition waiver ≤ Tuition and Facilities Fee less the CLAT fees (they are adjusted against
    tuition); the housing waiver ≤ Housing Fee (0 when no accommodation). Entering more is refused. A
    fee that drops later (accommodation given up, fee structure changed) only caps what comes off; what
    the office approved is kept.
  - Applied (read-only): `less_aid_tuition_fee`, `less_aid_housing_fee`; `less_financial_aid` = both,
    off the Net Fee Payable while the fee is unpaid. Frozen once paid (a later change is reimbursed).
  - Portal Fee step: each waiver as *less University Financial Aid Fee Waiver (₹X)* under its
    component, then *Total Fee (after fee waiver)*.
  - Electronic Fee Receipt: Tuition net of the CLAT fees and its waiver; Housing net of its waiver (the
    rows still add up to the amount paid); default remarks say which component each waiver is on
    (new placeholders `aid_tuition`, `aid_housing`).
  - Fee Receipt: one *Less: University Financial Aid Fee Waiver – <component>* row per waiver, in
    brackets. Fee Structure: the same rows in the first-year column.
  - Zoho journal and Report *CLAT Outstanding Fee*: each waiver off its own component.
  - Student conversion: approved aid becomes an SLCM **University Financial Aid** (academic year of
    admission, 1st-year, Tuition & Facilities = tuition waiver, Hostel & Mess = housing waiver,
    Accepted), once per student and year (`student.record_financial_aid`).
  - Patch `clat_aid_by_component`: an existing single amount becomes the tuition waiver (where every
    receipt already put it); unpaid fees are recomputed; one now larger than the tuition left is capped
    and printed in the migrate log, for the office to split onto housing.
- **Fee Structure heading and wording (B8)**: bold **For Education Loan Purpose** under FEE STRUCTURE.
  Settings → *Fee Structure Intro* and *Fee Structure Bank Transfer Note* (Jinja, same placeholders as
  Fee Receipt Remarks plus `programme`) replace the intro paragraph and the line above the bank account;
  empty = the current wording. Rows with no waiver are no longer printed.
- **Pay button (A6)**: always *Pay ₹X* (no "again" after a failed attempt).
- **Receipt in the payment history (A2)**: the Fee Receipt is offered with the payment it belongs to:
  under the *Paid …* notice, on the Paid row of *Online payments* (was *Payment attempts*), and on
  approved bank transfers. Bank transfers stay listed after the fee is paid (without the notes and
  the form). It is still mailed with the Fee received mail. The Electronic Fee Receipt is offered per
  payment since 2026-12-20 (see *Electronic Fee Receipt for each payment*).
- **Paid fee display (C11, C12, C13)**: *Less: Amount Paid* is bold, larger and green; *Balance
  Payable* ₹0 when fully paid, else what is left. All deductions on the portal are in brackets
  (*(₹X)*), not with a minus sign.
- **Awaiting Approval (D15)**: title case on the portal, the office and the report (the report filter
  still accepts the old "Awaiting approval").
- **Bulk approval from Excel (D17)**: office app → Offline Payments → **Approve from Excel**.
  Download the transfers awaiting approval (`offline_bulk.download_offline_review_sheet`), fill
  *Action* (Approve / Reject) and *Reason* (for Reject; the candidate sees it), upload, **Preview**, then
  **Apply**. Rows match on Payment ID (or UTR); the sheet's UTR and amount must match the payment
  (₹0.50), so a transfer whose amount differs is corrected first. Rows left empty are skipped; the
  same payment twice, an unknown UTR or an already decided payment are listed, not acted on. Apply
  re-checks every row and runs the payment's own Accept / Reject (write permission on the payment and
  the candidate, part vs full fee, receipt, mails if ticked), each in its own savepoint; more than 25
  decisions run in the background with a notification. Needs write on CLAT Offline Payment
  (`review_offline_sheet`, POST).
- **Only the HDFC account (D18)**: there is one University account (Settings → bank fields), no
  selection. Fill it with the HDFC details on each site.

**Tests**: `test_clat_fee_finance_items` (aid caps / net, after payment, portal + PDFs + Zoho +
Outstanding, Fee Structure Settings wording, patch, SLCM hand-over, bulk preview / apply, bulk
permission, review sheet download); updated `test_financial_aid_waiver_reduces_net_fee`,
`test_fee_receipt_aid_total_layout_and_remarks`; Playwright `clat_fee_documents_offline.spec.js`
(waiver rows, brackets, paid amount style, receipt in history, Pay label, Approve from Excel dialog).

**Deployment**: `bench --site <site> migrate` (new candidate and Settings fields, print formats, patch
`clat_aid_by_component`), `bench build --app slcm`, restart. Then: fill the HDFC account in Settings;
paste Finance's Fee Structure sentences when they arrive; check the migrate log for aid capped at
tuition.

## Office app appearance (2026-12-15)

Settings → **Appearance** sets how the CLAT office app (`/clat-office`) looks, the way Pathways
Settings does:

- **App name**: the title in the top bar and the browser tab. Default "CLAT Admissions".
- **Logo**: an image in the top bar. It is uploaded as a public file, because every staff user
  sees it, verifiers included. The server refuses a private logo. "Use the default mark" brings
  back the scales icon.
- **Brand colour**: six presets or any `#RRGGBB`. The top bar, primary buttons, headings and
  highlights follow it. A warning shows when white text on the colour is hard to read.
- **Body font / Heading font**: Merriweather (the default), Inter, Roboto, Open Sans, Lato,
  Poppins, Noto Sans, Lora, Source Serif 4, Playfair Display or System Default. Fonts load from
  Google Fonts.

How it works:

- The fields are on CLAT Admission Settings (`app_name`, `app_logo`, `brand_color`,
  `body_font`, `heading_font`). They are hidden on the Desk form; the office app's Appearance tab
  edits them, with a preview, and the page's Save stores them.
- `office.get_boot` returns them as `appearance` to every staff user. It is branding only.
- `clat_office/utils/theme.js` sets the CSS variables `--clat-accent*` and
  `--clat-font-body` / `--clat-font-heading` that the app already uses.
- Blank values fall back to the defaults when saved. Patch
  `clat_office_appearance_defaults` fills them on existing sites.
- The candidate portal keeps the University's maroon and Merriweather.

"Open the desk" in the account menu now opens the desk in a new tab, so the office app stays open.

## Requests to change a locked field (2026-12-15)

Fields the Consortium list gave (gender, mobile, alternate mobile: `CONSORTIUM_FORM_FIELDS`) are
greyed out on the candidate's form. A candidate who needs one changed asks for it on the portal:

1. **Portal → Change requests** (shown while the candidate has a locked field or a request): pick
   the field, see its value now, and say why (at least 10 characters). Each locked field on the
   form also has a **Request a change** link, which opens this tab with the field chosen. One
   waiting request per field. Requests are refused once the form is closed (deadline passed,
   submitted, or only sent-back documents may change); the candidate is told to write to the
   Admissions Office.
2. **Office → Change Requests** (approvers only): Waiting / Approved / Rejected / All. **Approve**
   (optional note) removes the field from the candidate's `consortium_fields`, so it opens on their
   form. **Reject** needs a reason, and the field stays locked. Each decision is noted on the
   candidate's timeline.
3. The candidate sees the decision on the Change requests tab: "Approved. Change it on your
   Application Form", or "Not approved: <reason>".

**Who decides:** CLAT Settings → Rules → **Requests to change locked fields → Who approves**.
Administrator and System Managers can always decide. When the list is empty, only they can.

**Mails** (CLAT Settings → Mail Templates → "Requests to change locked fields"; editable in Mail
Templates; patch `clat_change_request_mails` creates them):
- **CLAT - Change Request Received (office)**: goes to the approvers when a candidate asks. It has the
  field, the value now, the reason and a link to the Change Requests page. When "Who approves" is
  empty, it goes to the office notification emails, or else the Admissions Email.
- **CLAT - Change Request Decided**: goes to the candidate on Approve (the field is open, change it
  by the form deadline, plus the office's note) or Reject (the reason).
- Template fields: `change_request.field_label / current_value / reason / status / decision_note`,
  and `office_link`.
- A failed mail is logged and never stops the request or the decision.

Records: **CLAT Field Change Request** (candidate, field, value then, reason, status, decided
by / on, note). Code: `slcm/admission/clat/field_changes.py`. The portal call
`request_field_change` (token) is re-exported from `portal.py`; the office calls
`list_requests` / `decide_request` check the approver list on the server.

## Fee reports and Bulk Approval page (2026-12-15)

**Office → Reports** is one sidebar entry. It opens a Reports home page (`/clat-office/reports`, `pages/ReportsPage.vue`) with **Fee reports** (Outstanding Fee, Component-wise Fee, Offline Payments Report) and **Other reports** (Fee Collection, Interview Schedule). It shows only the reports the user may run.

| Report | What it shows |
|---|---|
| Outstanding Fee | Candidates who still owe the University Fee, one column per component, with part payments received and the balance |
| **Component-wise Fee** (new, `CLAT Fee Components`) | One row per component (Admission, Tuition and Facilities, Housing, Refundable Deposit): candidates, fee, less paid to CLAT, less Financial Aid waiver, net due, collected, outstanding, and a total. Summary: candidates, fee paid, fee not paid |
| Offline Payments Report | Every bank transfer a candidate sent, the office's decision and the fee Receipt No. |

Component-wise rules (same as Finance's receipt):
- Fees paid to CLAT and the tuition waiver come off the Tuition and Facilities Fee; the housing waiver comes off the Housing Fee.
- A candidate whose fee is **Paid** counts as collected on every component.
- Part payments by bank transfer are not split by component, so they are shown on a line of their own.
- Withdrawn, Cancelled and Rejected candidates are left out.

**Office → Payment Approval** (`/clat-office/offline-approval`, shown to users with write access to CLAT Offline Payment; also opened from the "Approve in bulk" button on Offline Payments)
- Lists the transfers awaiting approval, oldest first (up to 500). You can filter by round and search by name, admit card, UTR or bank.
- Each row shows what approving it does: "Fee paid in full", "Part payment" with the balance left, or "Fee already paid" (reject these instead).
- Tick rows, then **Approve** or **Reject** (a reason is required; the candidates see it), and choose whether to send the usual mails.
- Each payment runs its own Accept / Reject (`offline_bulk.decide_selected` → `_apply`), so the permissions, receipts and mails are the same as the single buttons. Payments already decided are skipped. More than 25 run in the background, and you get a notification when they finish.
- "Approve from Excel" (the sheet flow) is still on the page.

Deployment: `bench migrate` (new Script Report), `bench build --app slcm`, restart.

## Fee structure by allotted seat (2026-12-18)

Finance's CLAT fee sheet is the default **Fee Structure** of BA LLB and LLM (editable on each
programme in the office app, *Programmes*). The table has the sheet's columns, in its order:
Category Group, **Allotted Category** (new), Admission Fee, Tuition and Facilities Fee, Less:
Counselling Registration Fee, Less: Confirmation Fee, **Net Tuition and Facilities Fee** (new, =
Tuition - Counselling - Confirmation, fills in on save), Housing Fee, Student Refundable Deposit,
Total Fee, Net Fee Payable to the University.

| Category Group | Allotted Category | Counselling | Deposit | Net Fee Payable |
|---|---|---|---|---|
| General/OBC/BC/EWS/PwD/SC/ST (any) | General | 30,000 | 23,700 | 4,38,600 |
| General | KA-Students | 30,000 | 23,700 | 4,38,600 |
| OBC/BC/EWS/PwD | OBC/EWS | 20,000 | 23,700 | 4,48,600 |
| OBC/BC/EWS/PwD | KA-Students | 20,000 | 23,700 | 4,48,600 |
| SC/ST | SC/ST | 20,000 | 18,800 | 4,43,700 |
| SC/ST | KA-Students | 20,000 | 18,800 | 4,43,700 |

(All rows: Admission 13,900, Tuition and Facilities 3,18,200, Housing 1,32,800, Confirmation 20,000.)

- **Which row a candidate gets** (`match_fee_row`): their own category (Category Group: SC/ST; OBC,
  EWS or PwD; else General) on their allotted seat (General, KA-Students, OBC/EWS from OBC or EWS,
  SC/ST; without an allotted category, the seat's vertical reservation), else the seat's
  any-category row. So anyone on a General seat pays the General row (an SC candidate too, as in the
  sheet). No matching row: "has no row for General on a SC/ST seat"; add it or set the fee by hand.
- **Older rows** (no Allotted Category) still match as before, by the Category Group from the own and
  allotted category. One row per Category Group + Allotted Category pair.
- Patch `clat_default_fee_structure` sets the sheet on BA LLB and LLM when their table is empty or
  still in the older shape; once set, the office's edits are kept. Saving recalculates the fee of
  unpaid candidates in the programme's open rounds (as any fee edit does). New sites get the sheet
  with the default programmes.
- Office app: the fee table shows every column (the 10-unit desk-grid limit does not apply to
  CLAT Round Fee), long text wraps, and the row actions stay pinned on the right.
- Tests: `test_fee_structure_sheet_columns`, `test_fee_row_by_own_category_and_allotted_seat`,
  `test_default_fee_structure_patch` (test_clat_fee_finance_items).

Deployment: `bench migrate` (DocType change + patch), `bench build --app slcm`, restart.

## Fee Structure and Fee Receipt: Finance's review (2026-12-18)

Changes Finance asked for after UAT, and why the scholarship line and the signature had gone:

- **University Scholarship always printed.** The Fee Structure and the Fee Receipt list *Less: University
  Scholarship – Tuition and Facilities fee* (and *– Housing fee* when Housing is charged) even at 0. The
  per-component waiver (2026-12-14) had made these rows appear only when non-zero.
- **Signed, never "computer generated".** The Fee Structure and the Fee Receipt carry the CFO signature
  (`clat_fee_signatory`): CLAT Admission Settings → *Signature and seal* when set, otherwise
  **Fee Certificate Settings** → CFO signature (+ seal, + designation unless the image carries it). With
  neither, the designation is printed with space to sign by hand. The signature showed only when the CLAT
  Settings image was uploaded, so a site without it printed "computer generated". The Electronic Fee Receipt
  keeps its computer-generated line (Finance's format).
- **Note and bank account** on the Fee Structure: *Fee Structure Note* (new Settings field; default
  "Note: The fees / charges are provisional and subject to ratification & revision by the governing
  authorities of the University.", Finance's SLCM fee certificate wording), then the bank sentence and
  the account (`clat_fee_bank_rows`): CLAT Settings → Bank when its account number is set, otherwise the
  account in Fee Certificate Settings.
- **"For Education Loan Purpose" removed**; no-break space before the candidate's name (wkhtmltopdf lost
  the plain space in justified text: "thatMeera").
- **One A4 sheet, footer at the foot of the page.** The page box was `min-height: 335mm`: Frappe Cloud's
  patched wkhtmltopdf prints CSS at true size, so the footer ran onto page 2. The box is now sized for the
  wkhtmltopdf in use (`clat_pdf_true_scale()`, the SLCM Fee Certificate's check for "patched qt"):
  258mm at true size, 343mm on the unpatched build (e.g. Ubuntu's package), which prints CSS at 0.765.
  It starts 20mm down (page margin + `.print-format` margin) and, with the 8mm margin after it, ends
  within 289mm, so there is no blank second page. Measured: footer ends at 280mm (local, unpatched) and
  276mm (true size). 11pt text and a tighter table; worst case (housing, both scholarship rows, long
  name, signature and seal) is 231mm of content, inside the 258mm box.
- **Fee Receipt: payment details as a table, one row per payment.** The one-line "Receipt No. · Payment
  Date · Mode · Reference · Bank" summary (which joined part payments' UTRs and banks with commas) is
  replaced by a table in Finance's format: Sl No, Receipt No, Payment Date, Payment mode, Payment
  Reference No, Fee Amount (since 2026-12-31), Bank Name. Every row carries the candidate's receipt number (one
  receipt per fee). `clat_fee_payment_rows(doc)` (Jinja method, receipt.py) builds the rows: offline =
  each accepted CLAT Offline Payment (oldest first), then the balance Finance recorded directly, if any
  (its reference and bank are those not taken by a transfer; dated `fee_paid_on`); online = the single
  gateway payment (gateway id, Razorpay / Easebuzz). The Electronic Fee Receipt is unchanged.
- Tests: `test_fee_structure_and_receipt_finance_changes`, `test_fee_receipt_lists_each_payment`
  (test_clat_fee_finance_items).

Deployment: `bench migrate` (print formats, new Settings field), restart. Check that Fee Certificate
Settings has the CFO signature and the bank account, or fill CLAT Admission Settings → Fee documents / Bank.


## Office list filters follow Desk; menu after a deploy (2026-12-21)

- **Filters come from the DocType.** Every office list (Candidates and the generic record lists)
  shows the fields ticked **In Standard Filter**, the same flag Desk's list uses. Tick or untick it in
  Desk (DocType, or Customize Form for a Property Setter) and the app follows after a reload, no code
  change. Only fields the user can read are offered (record meta, permlevels). Without any ticked
  field a list falls back to its first 4 Select / Link / Check fields, as before.
  Inputs by type: Select, Check and Link → a multi-select since 2027-01-01 (see *Office filters take
  several values* below; *Not set* is offered when the field may be blank); Data → contains; Date → a date.
  The first ones are in view (3 on Candidates, next to Search / Round / Status; 4 elsewhere), plus
  any other one that has a value (e.g. from the address); there is no More filters button (removed
  2026-12-21 on request): other fields are filtered with Custom filter. **Clear filters** resets them all.
- **Custom filter** (as Desk's Filter button): any readable field, an operator for its type
  (equals, not equals, contains, does not contain, >, <, ≥, ≤, is set, is not set; for Select and Link
  fields *is one of* / *is not one of* with several values to tick) and a value; as many
  rows as needed. Incomplete rows are dropped on Apply.
- **Helpdesk page** (2026-12-21): **Custom filter** on any HD Ticket field the user can read (plus ID,
  Created On, Last Updated). Its list comes from `helpdesk.office_ticket_filter_fields`;
  `helpdesk.office_tickets(filters=…)` checks each row (readable field, one of = != like "not like" > <
  >= <=, in / not in with 1 to 100 texts, or is set / not set, at most 20 rows) and applies them with `frappe.get_list`, so Helpdesk's
  own rules still decide which tickets show. The tab counts follow the filters; Clear filters resets
  search and custom rows. Tests: `test_office_helpdesk_page` in `test_clat_bulk_mail_helpdesk` and the
  Helpdesk case in `clat_office_list_filters.spec.js`.
- Candidates keeps the filters in the address (`?university_fee_status=Paid`, custom rows in
  `?cf=`), so a filtered list can be bookmarked or sent; the dashboard's status links still work.
- CLAT Admission Candidate now ticks In Standard Filter on Interview Status, Payment Mode,
  University Financial Aid, Accommodation, Class XII Marksheet (compliance), LLB Result, Gender,
  Karnataka Student, PwD and Open for corrections (Desk's list filters; in the app they show when
  set from the address, otherwise through Custom filter).
- Code: `frontend/src/clat_office/utils/listFilters.js`, `components/records/ListFilters.vue`,
  `components/records/CustomFilterDialog.vue`. Lists read with `/api/v2` (permission-aware get_list).
- **Menu after a deploy.** Pages are loaded on demand; `bench build` deletes the old page files, so a
  tab opened before a deploy could not switch pages until a refresh (the click did nothing).
  `frontend/src/shared/staleChunks.js` (in the CLAT office, CLAT portal, Student, Parent and Faculty
  portal routers) loads the clicked address in full when a page file is missing, at most once per
  address in 10 seconds (no reload loop).
- Tests: `slcm/tests/clat/ui/clat_office_list_filters.spec.js` (standard filters in view, address,
  Clear, Custom filter, other lists) and `clat_office_menu_after_deploy.spec.js` (a deleted
  page file: the menu still opens the page; every menu item switches).
- Deployment: `bench migrate` (the DocType's filter flags), `bench build --app slcm`, restart.

## Portal layout: wider page, column gap, smaller help text (2026-12-22)

- The candidate portal (top bar, pages, login) is `max-w-7xl` (was `max-w-6xl`), so the form has room for long labels.
- Two-column form grids (Application form, read-only sections, Change requests) have a wider gap between columns (`gap-x-10`) and between rows.
- Help text under a field (frappe-ui `[data-slot="description"]`, e.g. "From your CLAT record") is 12px in the portal (`clat_portal/index.css`), and "Request a change" is `text-xs`, so they read as hints, not labels.
- Field titles in the form grids (`.clat-form`: Application form, Change requests) are 14px semibold `ink-gray-8` (frappe-ui's label is 13px grey); section headings are 18px bold, so the form reads heading → title → input → hint. Checkbox / declaration labels are not touched. `www/clat-admission/index.html` loads Merriweather 600 for this.
- Save draft sits in the step footer beside "Next: Documents" (`StepFooter` default slot, right-aligned with Next); the card's own actions row and its "Next: upload your documents, then submit." hint are gone.
- Phones keep one column; there is no sideways scroll at 390px, 1280px or 1860px.
- Deployment: `bench build --app slcm`.

## Remove an upload; Class X note for BA LLB only (2026-12-22)

- **Remove (Documents tab):** an uploaded document has a **Remove** button beside View / Replace. It
  asks first ("Remove this document?"). The server (`portal.remove_document(token, document_type)`,
  POST, 40/min) allows it only while the form can still change (`_can_change_form`: before the
  deadline and before submission, or after it when *Allow edit after submit* is on). It is refused
  for a document the office has **Verified**, and in correction mode (only a corrected copy can be
  uploaded there). The portal data carries `can_remove` per document, and the button follows it.
- Nothing is deleted. The row's file is cleared (status back to Pending), the file moves to
  **Earlier Uploads** like a replaced one (`_keep_replaced_files`), and the File stays. A comment
  "Candidate removed the upload of …" is added. A required document removed must be uploaded again
  before submitting.
- **Class X Marksheet:** "DigiLocker copy accepted for counselling." is for BA LLB only. Settings now
  has a UG row (with the note) and a PG row (no note), like the Class XII Marksheet. Patch
  `clat_class_x_marksheet_per_programme` splits the old "Both" row (only while it still has the
  default text) and clears the note on LL.M. candidates' rows. It shares `split()` with
  `clat_class_xii_marksheet_per_programme`.
- **Document order fix:** a candidate's documents follow the Settings order using the first row of
  *their* programme. Before, the last row of a document name gave its place, so with two Class X rows
  the Birth Certificate could come before the Class X Marksheet. The Birth Certificate patch now
  inserts after the last Class X row.
- Tests: `test_portal_remove_document`, `test_class_x_guidance_ba_llb_only`,
  `test_birth_certificate_when_dob_not_on_class_x_marksheet`; browser test
  `slcm/tests/clat/ui/clat_portal_remove_document.spec.js` (LL.M. candidate).
- Deployment: `bench migrate` (patch), `bench build --app slcm`, restart.

## Portal on phones: bottom tab bar (2026-12-22)

Below 1024px the candidate portal works like the Student, Faculty and Parent portals.

- **Bottom tab bar** (`components/layout/MobileTabs.vue`): four steps plus **More**, pinned to the
  bottom and clear of the home indicator. The open step is shown in maroon with a bar on top.
  - While the application is open: Overview, Form, Documents, Submit.
  - After that: the first four of Overview, Interview, Fee, Reporting, Class XII, Undertakings,
    Helpdesk, Documents, Form that the candidate has.
  - An amber dot marks a step that needs the candidate (fee due, documents to fix …); More gets the
    dot when such a step is only under More.
- **More** opens every step in a sheet from the bottom, with its badges. Change requests and
  Helpdesk sit below a line. Close it by dragging down, tapping outside or pressing Esc; picking a
  step closes it. When the open step has no tab, More is marked.
- **Back / Save draft / Next** stay one row under the card. On phones Back is just its arrow
  (its screen-reader name is "Back: <step>"); from 640px it shows the step's name.
- **Feel on a phone:** no grey tap flash or double-tap delay, buttons press on touch, no
  pull-to-refresh on the page, 16px fields so iOS does not zoom, the maroon bar under the notch,
  the short site name in the top bar.
- Desktop is unchanged: the sidebar lists the steps and the tab bar is hidden.
- Playwright: `slcm/tests/clat/ui/clat_portal_mobile_tabs.spec.js` (iPhone 13 and desktop).

## Payment Approval page: bulk actions on top (2026-12-23)

`/clat-office/offline-approval` (`OfflineApprovalPage.vue`) now looks like the other office lists:

- Search in the same white card as Records and Candidates.
- **Bulk actions above the table**, in the grey strip the Records list uses: "N selected · ₹ total",
  **Clear selection**, **Reject N**, **Approve N** (green, as Accept on a single payment; the confirm
  button too). The strip is always there; Reject and Approve stay
  off until something is ticked, so the table does not jump on the first tick. The old bar at the
  bottom of the screen is gone.
- frappe-ui checkboxes, as on the Records list; the header box ticks every row shown.
- A click anywhere on a row ticks or unticks it. Links, buttons, the checkbox and the UTR keep their
  own click; one click on the UTR selects it to copy, for the bank statement search. The UTR is shown
  at normal size. The second card reads **Total amount**.
- Playwright: `slcm/tests/clat/ui/clat_office_offline_approval.spec.js` (read-only).

## Helpdesk team per programme (2026-12-23)

Each CLAT programme has its own Helpdesk team: **CLAT BA LLB Team** and **CLAT LLM Team**.

- **CLAT Programme > Helpdesk > Helpdesk Team** (`helpdesk_team`, Link HD Team). A ticket a candidate
  raises on the portal goes to their programme's team (`agent_group` set before insert, so Helpdesk
  assigns it in that team's rotation). Empty, or the team disabled: the ticket type's team, the
  **CLAT Admission Team**, as before.
- With *Restrict tickets by team* on, only that team's agents see the ticket, plus CLAT Admins.
- **CLAT Admins** are members of every CLAT team (CLAT Admission Team and each programme team), out
  of their auto-assignment rotation, so they still see and hand out every CLAT ticket.
- **Setup:** patch `v2_0.clat_programme_helpdesk_teams` creates "CLAT <short name> Team" for every
  programme without a team and sets it on the programme. A new team starts with the CLAT Admission
  Team's agents (so tickets keep being assigned); the office then removes, on each HD Team form, the
  agents who do not work on that programme. A team the office already picked is left alone.
- A **new programme** gets its team on insert (`CLATProgramme.after_insert`).
- Tickets raised before the change stay in the CLAT Admission Team.
- Tests: `test_clat_bulk_mail_helpdesk` (`test_ticket_goes_to_the_programme_team`,
  `test_new_programme_gets_its_own_team`, and the CLAT Admin tests over every CLAT team).

## Overview quick links (2026-12-28)

The portal Overview (the landing page after login) shows clickable cards below the status card. Each
card is one link that opens in a new tab.

**Your programme** (from the candidate's CLAT Programme):

| Card | Field | Default |
|---|---|---|
| Admission notifications (notifications, FAQs on admission documents, University housing) | CLAT Programme `admission_info_url` (new); empty = Settings `faq_url` | BA LLB: `…/programme/ba-llb-hons/#admission`, LLM: `…/programme/llm/#admission` |
| Fee notifications (the Fees tab; the component-wise breakdown follows once approved) | CLAT Programme `fee_details_url` | BA LLB: `…/ba-llb-hons/#fees`, LLM: `…/llm/#fees` |

**Financial aid** (every programme):

| Card | Field | Default |
|---|---|---|
| Financial aid application form | CLAT Programme `financial_aid_form_url`, else Settings `financial_aid_form_url` | empty: the card shows "Opens soon" until the office sets the link |
| Financial Aid Policy | Settings `aid_policy_url` (new) | `…/financial-aid-for-students/financial-aid-policy/` |
| Financial aid FAQs | Settings `aid_faq_url` (new) | `…/financial-aid-for-students/frequently-asked-questions-faqs-university-financial-aid/` |

- A card without a link is not shown (except the application form card).
- The portal payload carries them as `quick_links`; the Helpdesk's Useful links are unchanged.
- The financial aid form link now reaches the portal once set (before: mails only), as the office asked.
- When the fee notification file is approved, upload it under Documents & notices (Public Documents)
  for UG or PG, or point Fee Details URL at it.
- Patch `v2_0.clat_portal_quick_links` fills the defaults where empty (also `apply_defaults`).
- Tests: `test_portal_quick_links`; Playwright `slcm/tests/clat/ui/clat_portal_quick_links.spec.js`.

## Address note and accommodation disclaimer for BA LLB (2026-12-28)

The note at the top of the form's **Address** section now depends on the programme
(`frontend/src/clat_portal/config/schema.js`):

- **BA LLB:** "The university has arranged housing for all BA LLB (Hons) students in university
  accommodation across surrounding areas such as Rajarajeshwari Nagar and Pattanagere. All students
  of the BA LLB (Hons.) programmes are eligible to apply for this university accommodation and all
  outstation students will be allocated these residences at the time of registration." This is the Admissions Office's wording.
- **LL.M.:** unchanged. The Housing Fee is part of the University Fee only if the candidate opts for
  accommodation, and candidates whose CLAT Admit Card shows a Bengaluru address are not given
  University accommodation.

The note shows only while the form is editable. The read-only view after the deadline hides
section notes. The text is in the code, so changing it needs a code change and `bench build --app slcm`.

The disclaimer under "Do you want to opt for University arranged accommodation?" is also split: BA LLB
says the housing fee goes to a third-party vendor and is not refunded on withdrawal; LL.M. keeps "refunded
if the University is unable to allot accommodation" (see University accommodation above). Unlike the
section note, this disclaimer shows in the read-only view too.

Test: `slcm/tests/clat/ui/clat_form_declarations.spec.js` checks both texts for each programme. It needs editable
test candidates; when both are past the form deadline, every test in that spec fails before reaching these checks.

## Portal sessions survive deploys (2026-12-28)

Candidates were logged out in the middle of their form ("Your session has ended. Please log in
again."). Portal sessions lived only in the Redis cache. `persistent_cache_keys` already protected
them from `frappe.clear_cache()`, but `bench build` empties the whole cache when it finishes
(`frappe.cache.flushdb()` in Frappe's bundler), and so does a Redis restart. Every frontend deploy
therefore logged out every candidate. On top of that, the idle limit was 4 hours.

Now (`slcm/admission/clat/portal.py`):

- A login also writes a **CLAT Portal Session** row (new DocType, module Admission): candidate,
  logged-in time, last seen. The row is named by the SHA-256 of the token; the token itself
  is never stored, so the table cannot be used to log in. The cache stays the fast path; when it has
  no entry, `_candidate` reads the row and puts the session back in the cache.
- Limits, set by the office in **Settings → General → Candidate portal login** (CLAT Admission Settings):
  - *Log out after this many hours without use* (`portal_session_idle_hours`): default 24, allowed 1–168;
    sliding, so each action resets it. The old limit was 4 hours.
  - *Log out this many days after logging in* (`portal_session_max_days`): default 7, allowed 1–30.
  - Saving the Settings page refuses values outside these ranges, and idle hours above the total limit.
    An empty value means the default. The portal also clamps whatever is stored (`portal.session_limits`),
    so a bad value can never lock every candidate out.
  - A change applies at once to every login, in the cache and in the database. Both limits are checked
    on every request against the login time and the last use (`_expired`).
  - Patch `clat_portal_session_limits` fills 24 / 7 where they were never saved.
- Portal actions are POST requests; `last_seen` is written at most every 10 minutes and only on POST
  (GET requests, the file downloads, do not commit). The cache entry records every use.
- Logout, a new password (by the candidate or the office) and deleting the candidate remove the rows.
  The scheduler's daily CLAT job (`delete_expired_sessions`) drops expired and idle rows.
- Access: System Manager and CLAT Admin may read and delete rows (no create or write); everyone else,
  Guest included, is refused.
- The browser still keeps the token in `sessionStorage`, so closing the tab still logs out.

Tests: `test_portal_session_outlives_the_cache` and `test_portal_session_limits_in_settings`, which cover:
- the session surviving a cache flush;
- the idle and total limits, and a Settings change applying to logins already in the cache;
- the Settings range checks and the defaults patch;
- logout and a new password removing the row;
- deleting the candidate removing its rows;
- the daily cleanup.

Checked by hand: a token minted before `bench build` still opened the portal after the build.

Deployment: `bench migrate` (new DocType, new Settings fields, patch). Candidates logged in before this deploy have no row, so
the deploy's own `bench build` logs them out one last time.

## Overview after the Reporting Day (2026-12-28)

Found in the role-by-role end-to-end run of 2026-12-28. The portal Overview kept showing
"Reporting Day: <date>. Report at <venue> with at least one parent and the originals of all
documents" to candidates who had already reported (Admission Confirmed, Enrolled).

- Once the office has recorded the reporting (`reporting.reported_on` in the portal payload), the
  Overview shows a green **"Admission confirmed. You reported on <date>."** with the Student ID when one
  exists: the same words as the Reporting tab. Before that (Fee Paid) the blue Reporting Day notice
  stays as it was. Withdrawn / cancelled candidates see only the closed notice.
- Code: `frontend/src/clat_portal/components/common/OverviewAlerts.vue` (frontend only, no API change).
- Test: Playwright `slcm/tests/clat/ui/clat_portal_reporting_overview.spec.js` (a Fee Paid and a
  reported candidate's portal tokens).

## Office Link pickers list every option again after a pick (2026-12-28)

In the office record forms (New Round → Programme, and every other Link field that uses
`components/records/LinkInput.vue`), the picked label became the search text. Opening the list
again then showed only the picked option (for example only *BA LLB*, no *LLM*) until the user cleared
the box. Now, while the box holds the picked value's own label, the picker lists everything; typing
anything else still searches as before.

- Code: `frontend/src/clat_office/components/records/LinkInput.vue`.
- Test: Playwright `clat_round_fetch_from.spec.js` → "after a pick, opening the list again still offers
  every programme".
- Deployment for both: `bench build --app slcm` (no migrate).

## Allotment fields read only for verifiers: permission level 2 (2026-12-28)

The Consortium's allotment data on a candidate drives fees and seats, so verifiers check it but no
longer change it. The fields sit at **permission level 2** of CLAT Admission Candidate:

Round, CLAT Admit Card Number, CLAT Application Number, CLAT Rank (AIR), Category, Allotted Category,
Horizontal Category, PwD Candidate, Karnataka Student.

| Level 2 | Read | Write |
|---|---|---|
| System Manager, NLSIU Admin, Admission Admin, Admission Manager, Admission Officer, AAD, CLAT Admin, CLAT Finance, slcm_FINO Officer | yes | yes |
| CLAT Document Verifier, CLAT Correction Reviewer | yes | no |

- Standard Frappe permissions, no role names in code: the office app shows a level-2 field as plain
  text when the user has no write at level 2 (`office.get_record_meta`), and Frappe itself keeps the
  saved value when such a user saves the form or calls the API (`validate_higher_perm_levels`).
- **To change who edits them later:** Role Permissions Manager → CLAT Admission Candidate → the role's
  rule at **Level 2** → tick or untick Write (or add a Level 2 rule for a new role). No deploy needed.
- Level 1 (fee amounts) is unchanged; the Consortium fee fields (counselling fee paid, confirmation fee)
  stay at level 0.
- Patch `v2_0.clat_allotment_permlevel`: a site whose candidate permissions were customised (Custom
  DocPerm) ignores the JSON rules, so the patch adds the level-2 rules there (read for every role that
  reads the candidate, write for those that write it, except the two verifier roles); a level-2 rule the
  site already has is left alone.
- Tests: `slcm/tests/test_clat_allotment_permlevel.py` (verifier vs CLAT Admin save, office meta, patch).
- Deployment: `bench migrate` (DocType JSON + patch).

## Master page filters (2026-12-28)

The Master page (`/clat-office/rounds`) has a filter card above the rounds, styled like the other
office lists, so the office can find a round among many test and live rounds. The rounds are a table
since 2026-12-31 (they were cards), see *Office lists: one table, select, maroon buttons* below:

- **Search**: part of the round name (e.g. `12281608`, `LLM`).
- **Programme**, **CLAT year**, **Allotment list** (First … Special, in list order), **Status**
  (Draft / Active / Closed). Each offers only the values the rounds have; years newest first.
- A count (`17 of 41 rounds`), **Clear filters**, and "No rounds match these filters." when none match.
- **Custom filter** (2026-12-31): any round field, as on the other lists. The server answers which
  rounds match (permission-aware list); if that call fails no round is shown, with the error.
- The filters stay in the address (`?q=&programme=LLM&year=2027&list=First&status=Active&cf=`; several values repeat the key), so Back
  from a round and shared links keep them.
- No extra request (except for a custom filter): it filters the rounds the office boot already sends (the user's permitted rounds,
  newest 200, `office._rounds`), which now include `allotment_list`.
- Code: `frontend/src/clat_office/pages/RoundsPage.vue`, `slcm/admission/clat/office.py` (`_rounds`).
- Test: Playwright `slcm/tests/clat/ui/clat_office_master_filters.spec.js` (pickers narrow the table,
  address kept over a reload, Clear filters, search and no-match message, Custom filter, paging and sort, grid view).
- Deployment: `bench build --app slcm`, restart (no migrate).

## Office app Dashboard redesign (2026-12-29)

`/clat-office/` (frontend only; data still comes from `get_overview`, which reads through
`frappe.get_list` and so respects the user's permissions). Every number is a link to
**Candidates** with the same round plus the clicked statuses.

- **Header:** "N candidates in M rounds · Updated hh:mm", the **Round** picker and **Refresh**.
  Errors show a message with **Try again**; the first load shows skeletons.
- **KPI strip (one panel, 4 figures):** *Candidates*; *Office to-do* (every status where the office
  acts next: Form Submitted, Interview Scheduled, Correction Review, Fee Paid — `OFFICE_TODO`; the only
  amber tile, hint "24 to verify · 2 to review · 3 to mark reported"; equals the *For the office* total below); *Fee due* (₹ in lakh/crore, full amount as
  tooltip and screen-reader label); *Fee received* (progress bar, "31 of 38 paid (82%)").
- **Needs attention:** statuses by who acts next. *For the office*: Forms submitted (assign an
  interview slot), Interviews scheduled (record the verification), Corrections to review (second
  check), Fee paid (mark reported on Reporting Day). *Waiting on candidates*: Form not submitted
  (send a reminder), Returned for correction, University fee not paid. Lines with candidates are links
  with an amber (office) or grey count; empty lines are plain text with a muted 0. The panel subtitle totals both groups; the footer links to all candidates. "Nothing is waiting" when all are 0. Comes first on screens below 1280px.
- **Admission pipeline:** one row per stage that holds candidates (Form, Verification, Acceptance,
  University Fee, Admitted, Closed) with count, share of all candidates, a bar, and the statuses
  holding candidates; empty stages share one "Empty stages" line at the end. University Fee is teal so amber only means "the office acts next".
- **Rounds (unless exactly one round is picked):** active rounds first, then the most to verify; columns Round, Stages
  (one stacked bar with a colour legend; its length is the round's size against the
  largest round), To verify, Fee due, Admitted, Total; zeros are a muted "–". Below 1280px rounds are cards showing only non-zero numbers.
  Since 2027-01-01 it is the shared data table (`DataTable.vue`, `embedded`): entries per page, page
  buttons, sort by Round, To verify, Fee due, Admitted or Total, a search box and **Manage rounds**
  (*Show all* is gone). The headings stay at the top of the page while the rows scroll. A click on a row
  opens its round (users with the Master page); each number still opens those candidates.
- Stage colours (`STAGES[].theme`, `THEME_FILL` in `config/statuses.js`) use mid shades (≥ 3:1 on
  white). Components: `components/dashboard/` (DashPanel, KpiTile, AttentionCard, PipelineCard,
  RoundsTable).
- Test: `slcm/tests/clat/ui/clat_office_dashboard.spec.js` (Playwright, read-only).

## Office Fees tab: University Fee as a table; counselling deduction by Fee Category Group (2026-12-29)

- **Table layout.** The office candidate page's Fees tab shows the University Fee section as a table,
  the same rows as the candidate portal's Fee page: Admission, Tuition and Facilities (with its fee
  waiver), Housing (or "Not opted" / "Not chosen yet" / "Not eligible"), Refundable Deposit, Total
  Fee, Less: Counselling Registration Fee, Less: Confirmation Fee, Net Fee Payable (paid or part paid
  by bank transfer: Net Fee, Amount Paid / Received, Balance Payable). The Fee Category Group sits
  above it and a **Payment** table (status, received, paid, date, mode, reference, receipt no., bank,
  payment request) beside it. Rows show only fields the user can read (permlevels).
- **Edit fee by hand** turns the amounts into inputs inside the table. Total and Net Fee Payable update
  as you type, using the server's rule (`_total_manual_fee` / `_set_net_fee`, waivers capped). The
  server works the fee out again on Save. Users who cannot write permlevel 1 see the table only.
- **Code.** `RecordForm` has a new slot, `section-body-<section>`: a page lays out a section's fields
  itself inside the same card (gets `doc`, the section's shown `fields` and `editable(field)`).
  `components/candidate/UniversityFeeTable.vue` fills it for `university_fee_section`.
- **Fix: the counselling deduction follows the Fee Category Group.** `compute_fee` deducted the
  Consortium list's *Counselling Fee Paid* whenever it was set, so an SC/ST candidate imported with
  the General 30,000 kept 30,000 instead of the SC/ST row's 20,000 (UAT CLAT-2026-00007: Net 3,00,900
  instead of 3,10,900). It now always uses the matched Fee Structure row. Fees set by hand are unchanged.
- **Patch** `clat_counselling_fee_from_structure` recalculates unpaid candidates in open rounds (not set by
  hand) whose deduction changes. Paid fees and closed rounds are left alone. Safe to run twice.
- **Tests:** `test_counselling_deduction_follows_fee_category_group` (fails on the old rule);
  browser test `slcm/tests/clat/ui/clat_office_fee_table.spec.js` (table, live totals, Discard,
  restricted user without inputs).

Deployment: `bench migrate` (patch), `bench build --app slcm`, restart.

## Programme Fee Structure: edit in the table, change log (2026-12-29)

- **Edit in the table.** On *Programmes → a programme*, the Fee Structure is edited in its cells:
  Category Group and Allotted Category are dropdowns, the amounts are number inputs. Net Tuition and
  Facilities Fee, Total Fee and Net Fee Payable to the University work themselves out as you type
  (the same sums as `CLATProgramme._validate_fees` on save). Two rows with the same Category Group
  and Allotted Category are flagged before saving; the server still refuses them. Add row adds an
  empty row in the table; the bin removes one. Nothing changes until Save; Discard puts it back.
  Users who cannot write the programme see the table without inputs. Code: `ChildTable.vue`, `INLINE`
  (per child DocType, only `CLAT Round Fee` for now); other child tables still open a row dialog.
- **Fee Structure log.** A *Fee Structure log* button in the programme's save bar opens a popup:
  who saved a change, when, and per row *Changed* (the amounts typed, old → new), *Added* or *Removed*.
  Calculated columns are left out to keep it short. After a change, the fee recalculation of
  unpaid candidates adds a line ("fee recalculated for N unpaid candidate(s) in open rounds", with
  the candidates that failed, if any).
  - Source: the programme's Frappe Versions (`track_changes` was already on), so every save is
    logged, desk saves included, and the log can't be edited. The recalculation line is an *Info*
    Comment on the programme written by `refresh_candidate_fees`.
  - API: `slcm.admission.doctype.clat_programme.clat_programme.get_fee_structure_log` (GET; needs read
    permission on the programme). Versions store changed amounts as formatted text
    (`"₹ 3,18,200.00"`); they are read back with the site's number format. A table replaced wholesale
    (rows removed and added for the same category and seat) shows as those rows changed.
- **Tests no longer queue the fee refresh.** `CLATProgramme.on_update` skips the enqueue under
  `frappe.in_test`: the job ran on the site's worker after the test, outside its rollback, and
  re-saved the site's real candidates. Tests call `refresh_candidate_fees` directly.
- **Tests:** `test_fee_structure_log` (changed / added / removed / replaced rows, nothing for a save
  without fee changes, the recalculation line, refused without programme read). Browser test:
  `slcm/tests/clat/ui/clat_programme_fee_structure.spec.js`.

Deployment: `bench build --app slcm`, restart. No migrate or patch needed.

## Electronic Fee Receipt: no general remarks (2026-12-31)

- Settings → *E-Receipt Remarks* (`e_receipt_remarks`) is removed, with its card under *Wording on fee
  documents* and its default wording. The Electronic Fee Receipt prints **Remarks** only when the office
  wrote *Receipt Remarks* on that bank transfer; otherwise the line is left out. Receipts are made again on
  each download, so receipts already issued follow the same rule.
- The E-Receipt no longer says why *Tuition and Facilities fee* is lower than the full fee (CLAT fees and
  financial aid adjusted against it): the amounts are the same, only the sentence is gone. The Fee Receipt
  still lists both.
- The Fee Receipt note and the Fee Structure texts are unchanged.
- The Jinja names `clat_receipt_remarks(doc, "e_receipt")` and `clat_e_receipt_remarks(doc)` stay and
  return nothing, so a print format cached during a deploy (or a custom one) keeps printing.
- Deploy: `bench migrate`, `bench build --app slcm`, restart.
- **Tests:** `test_e_receipt_layout_and_no_general_remarks`, `test_offline_payment_receipt_number`,
  `test_document_wording_preview`, `test_prefill_receipt_remarks_patch`; browser
  `clat_settings_wording.spec.js`.

## Office Fees tab: the same fee table as the portal (2026-12-31)

- The candidate's Fees tab shows the University Fee in Finance's layout (*Particulars*, *Amount* for the
  working, *Amount*), with the same rows and amounts as the portal's Fee page: see the next sections. Both
  pages build it with `frontend/src/shared/clat/feeRows.js` and `FeeTable.vue`. Only the words for "no
  Housing Fee" differ: staff also see *Not eligible (Bengaluru resident)*.
- Unchanged: the Payment table beside it (below it on screens under 1280 px), rows only for fields the user
  can read, and *Edit fee by hand*. While editing, the full Tuition fee and the two CLAT fees are typed in the
  inner column; Tuition after deductions, Total Fee payable and Net Fee payable follow as you type.
- **Offline payments** (*Receipts and fee structure*): the candidate's bank transfers are a highlighted list:
  amount, UTR, date, bank, receipt number, status, *E-Receipt*. The amount and *Open* go to the transfer's own
  record; one awaiting approval is on amber with *Check*.
- **Tests:** browser `clat_office_fee_table.spec.js` (amounts, typing, Discard, offline payment links, same
  table as the portal, restricted user).

## Fee documents: always one page (2026-12-31)

- The Electronic Fee Receipt, Fee Receipt and Fee Structure PDFs are always **one page**. A document that
  runs over (many payments, long Receipt Remarks, a long name) is printed again a little smaller, in steps,
  until it fits (`receipt.py` `_one_page_pdf`, `PAGE_FITS`; the print formats read `doc.flags.page_fit`). The
  letterhead, the width and the footer stay as they are; the usual documents print once, at full size.
- Same rule for the portal, the mails, the office app and the desk's *Fee* menu. The last two now use
  `slcm.admission.clat.receipt.download_fee_document` (GET, read on the candidate) instead of Frappe's
  `download_pdf`. Frappe's own Print page (Menu → Print) does not go through it.
- One that still does not fit at the smallest size is logged (Error Log "CLAT fee document over one page").
- Deploy: `bench migrate`, `bench build --app slcm`, restart.
- **Tests:** `test_fee_documents_are_one_page`; 139 real and made-up documents counted with both wkhtmltopdf
  builds.

## Portal Fee page: University Fee table in Finance's layout (2026-12-31)

- Three columns: *Particulars*, *Amount* (the working) and *Amount* (adds up to the fee). **Tuition and
  Facilities fee** is shown after the fees paid to CLAT; under it, indented: the full Tuition fee, *Less:
  Confirmation Fee paid to CLAT* and *Less: Counselling Registration Fee paid to CLAT*. Before, the CLAT
  fees came off at the end of the table.
- Then Housing fee, Refundable Deposits, **Total Fee payable** (after the CLAT fees), *Less: University
  Financial Aid* ("-" when there is none; with aid, how much is on Tuition and on Housing) and **Net Fee
  payable**. Once something is paid: *Less: Amount Paid* / *Received by bank transfer* and *Balance
  Payable*, as before. Deductions stay in brackets. The digits of a column end on the same
  line, with or without a closing bracket.
- Layout only (`clat_portal/components/fee/UniversityFeeTable.vue`, rows in `shared/clat/feeRows.js`): amounts and the API are unchanged. The
  office's Fees tab uses the same table (see above).
- **Tests:** browser `clat_fee_documents_offline.spec.js` (every row and cell, paid, part paid, aid).

## Fee Structure and Fee Receipt: date, aid, footer, payment amounts (2026-12-31)

- **Date**: space above and below the date on the Fee Structure and the Fee Receipt (it sat right under the
  letterhead).
- **University Financial Aid on the Fee Structure** is shown for every year of the programme, the same as in
  the first year, and comes off each year's *Net Fee payable* (it was the first year only). One-time fees
  (Admission, Refundable Deposit) stay in the first year.
- **Payment Details on the Fee Receipt** has a *Fee Amount* column after *Payment Reference No*: what each
  payment brought in.
- Paragraphs keep 1 mm (the small note 3 mm) free on the right: the patched build cut the last letter of a justified line.
- **Footer** lower on all three fee documents: it ends about 9 mm above the edge of the page. The page
  margins are no longer repeated around the content, because the two wkhtmltopdf builds treated that
  differently and Frappe Cloud placed the footer 10 mm higher than an unpatched build. The box is now 278 mm
  at true size, 363 mm on the unpatched build, and both give the same page.
- **Tests:** `test_fee_structure_and_receipt_finance_changes`, `test_fee_receipt_lists_each_payment`. Printed
  with both builds (0.12.6 unpatched, 0.12.6.1 with patched Qt).

## Offline payments: fee components table (2026-12-31)

- CLAT Offline Payment → **Fee Components** (child table *CLAT Offline Payment Component*: component,
  amount) replaces the single *Fee Component* dropdown of 2026-12-29. It says what the transfer pays for.
- **Filled in automatically** (`slcm/admission/clat/fee_components.py`): the amount goes, in the order of
  Finance's receipt, to Admission Fee, Tuition and Facilities Fee (less the fees paid to CLAT and its aid
  waiver), Housing Fee (less its waiver) and Refundable Deposit, each up to what the candidate's other
  transfers left on it. More than the whole fee is an *Excess Amount* row. It is worked out when the
  candidate sends the transfer (transfers sent earlier count), again when it is accepted (only accepted ones
  count) and when its amount is corrected.
- **Changed by the office**: the office app shows *Fees covered by this payment*, a plain table (*Fee*,
  *Fee amount*, *Paid in other payments*, *Paid in this payment*, Total). **Change** adds a tick and an
  amount to each fee; a ticked fee takes what is not assigned yet; **Reset to automatic** goes back. On save: one row per component, only charged components, not more
  than can still be paid on it, and the rows add up to the Amount Paid. The split is then kept
  (`components_by_hand`), and the candidate's other accepted transfers that were filled in automatically
  move to what it leaves. Anyone with write on the payment can change it, except on a rejected transfer.
- **Electronic Fee Receipt**: a part payment prints one "<component>, AY … (part payment)" line per row. A
  transfer that is the whole fee lists the components as before, plus *Excess Amount* if there is one.
- Patch `clat_offline_payment_components` fills existing transfers: one the office had set to a component
  keeps it, the others are split, oldest first. Receipts already issued for part payments therefore show
  the components instead of "University Fee" when downloaded again; amounts and numbers do not change.
- Finance reports are unchanged (Component-wise Fee still shows part payments on one line).
- Deploy: `bench migrate`, `bench build --app slcm`, restart.
- **Tests:** `test_offline_payment_fee_components`, `test_offline_payment_components_access`,
  `test_offline_payment_components_patch`, `test_offline_payment_receipt_number`; browser
  `clat_offline_fee_components.spec.js`.

## Electronic Fee Receipt: footer position (2026-12-31)

- The footer image sits at the foot of the page again, level with the Fee Receipt and Fee Structure
  (`min-height` 258 mm; 343 mm on the unpatched wkhtmltopdf; 278 / 363 since the change above). The "computer generated receipt" line stays
  where it was, about 15 mm above the footer. Long remarks still keep clear of both.
- **Tests:** `test_fee_structure_and_receipt_finance_changes`.

## Electronic Fee Receipt and portal Fee page changes (2026-12-29)

- **E-Receipt of a bank transfer: no balance line.** The line "Net Fee Payable | Received so far (with
  this payment) | Balance" is removed from the Electronic Fee Receipt. The portal Fee page still shows
  the fee, what was received and the balance.
- **Fee Component per transfer (office)** (replaced on 2026-12-31, see *Offline payments: fee components
  table*). CLAT Offline Payment → Office check → *Fee Component*:
  University Fee (default), Admission Fee, Tuition and Facilities Fee, Housing Fee or Refundable
  Deposit. A part payment's E-Receipt line reads "<component>, AY 2027-28 (part payment)". A transfer
  that is the whole fee still lists every component. A component the candidate is not charged (its
  fee is 0, e.g. Housing without accommodation) is refused on save. Finance reports
  (Component-wise Fee, Fee Collection) are unchanged: they still count transfers against the
  University Fee as a whole.
- **Receipt Remarks per transfer (office).** CLAT Offline Payment → *Receipt Remarks* prints under
  Remarks on that transfer's E-Receipt (plain text). Empty: no Remarks line (since 2026-12-31). Both
  fields can be changed after approval; the receipt is made again on each download.
- **Settings remarks prefilled.** Patch `clat_prefill_receipt_remarks` fills an empty Settings →
  *Fee Receipt Remarks* (General tab, "Fee documents") with the default
  wording, so the office edits the sentence that prints. The receipt prints the same text until it is
  changed; wording the office already wrote is kept.
- **Settings → General → Wording on fee documents** (new section, split from "Fee documents"): the
  four texts (Fee Receipt note, Fee Structure opening paragraph / bank transfer line /
  note) in one full-width card each, with a *Standard wording* / *Custom* badge, a box with coloured
  `{{ }}` parts, and a live preview for a recent candidate. Chips insert a candidate detail at the
  cursor (*Programme* only in the Fee Structure texts). *Edit* starts an empty text from the standard
  wording; *Use standard* puts it back; a broken template shows the mistake in plain words. Endpoints
  `office.get_document_wording_defaults` (GET) and `office.preview_document_wording` (POST, nothing
  saved), both need read on CLAT Admission Settings. Desk keeps the plain fields.
- **Rejection Reason.** The read-only *Remarks* on CLAT Offline Payment (the reason sent with Reject,
  `office_remarks`) is now labelled *Rejection Reason* and shows only on a rejected transfer, so it is
  not mistaken for a second receipt remarks box.
- **Footer 15 mm higher.** The "computer generated receipt" line and the footer image sit 15 mm higher
  (`min-height` 243 mm, 323 mm on the unpatched wkhtmltopdf; was 258 / 343). Changed again on 2026-12-31:
  the footer image is back down (see *Electronic Fee Receipt: footer position*).
- **Portal → Fee → Bank transfers.** An approved transfer's row shows its *E-Receipt* only; the *Fee
  Receipt* stays the button above (and in the online payment history).
- **Portal → Fee → University Fee table** has a header row: *Particulars* | *Amount*.
- **Tests:** `test_offline_payment_receipt_number` (no balance line, component and remarks printed,
  uncharged component refused, empty remarks: no Remarks line), `test_prefill_receipt_remarks_patch`
  (fills empty only, keeps own wording, runs twice), `test_document_wording_preview` (defaults, preview,
  mistake, unknown field, no Settings read refused), `test_fee_structure_and_receipt_finance_changes`
  (page box); browser `clat_fee_documents_offline.spec.js` (header row, E-Receipt only on a transfer row),
  `clat_settings_wording.spec.js` (cards, preview, Edit, insert a detail, mistake, Use standard, Discard).

- **Fee Structure layout (Finance, 2026-12-29).** *Less: University Financial Aid – …* (was University
  Scholarship). Every fee component is listed even at 0 (Housing fee too), and both aid rows (Tuition
  and Facilities, Housing) are always printed, 0 when there is no aid. The signature matches the Fee
  Receipt: 56px above it, 34 mm signature, 30 mm seal. Particulars is wider for both programmes:
  66% beside the single LL.M year column, 50% beside the five BA LLB years (both were 40%).
  Sl. No. is 8% (was 6%). Test:
  `test_fee_structure_and_receipt_finance_changes`.
- **Fee Receipt layout (Finance).** The aid rows read *Less: University Financial Aid – …* (was
  University Scholarship; the Fee Structure keeps its wording) and are printed only for a component
  with aid: no aid, no row (they were printed at 0; the Fee Structure still prints them at 0). The payments table has a *Payment
  Details* title with 16px above it. The note and the signature have 56px between them (was 6px).
  The signature is 34 mm high (was 24 mm), the seal 30 mm (was 22 mm). Tests:
  `test_fee_structure_and_receipt_finance_changes`, `test_aid_on_portal_pdfs_zoho_and_outstanding`.

Deployment: `bench migrate` (CLAT Offline Payment fields, CLAT Electronic Fee Receipt print format,
remarks prefill patch),
`bench build --app slcm`, restart.

## Office lists: one table, select, maroon buttons (2026-12-31)

Candidates, Master and every record list (Offline Payments, Payments, Programmes, Undertakings, Mail
Templates, Reminder Log) use one table, `components/common/DataTable.vue`:

- **Pages instead of scrolling.** *Show 10 / 25 / 50 / 100 entries* (10 by default, one choice for all
  lists, remembered in the browser), *Showing 1 to 10 of 41 entries* and page buttons (also under the
  reports: `TablePager.vue`). From 25 rows the table scrolls inside its box; headings and page buttons
  stay in view.
- **Sort** by any column heading. Rows that tie are ordered by ID, so no row shows on two pages.
- **Select.** A tick box on every row and *Select all on this page*; ticks are kept across pages and
  cleared when a filter changes. What ticked rows offer follows the user's permissions:
  - *Export selected* (export permission): `<list>-selected.csv`;
  - *Edit field* / *Delete* as before. Offline Payments still can't be edited or deleted in bulk;
  - Offline Payments: **Approve or reject** opens Payment Approval with those transfers ticked
    (`?tick=`, removed from the address at once). Nothing is decided on the list: Payment Approval shows
    what each transfer does to the fee. Transfers already decided are ignored.
  A list where the user can do none of these has no tick boxes.
- **Master** is a table (Round, Programme, CLAT year, Allotment list, Status, Candidates, Admitted). Its
  *List view* button is gone: the table does what that page did. `/clat-office/records/rounds` still opens.
  A **Table / Grid** switch (top right, remembered in the browser) shows the rounds as cards instead, three
  in a row, 12 / 24 / 48 / 96 a page, with the same filters, ticks and order. Phones always show cards, so
  the switch is not there.
- **Maroon buttons.** Every grey button follows the brand colour (Settings → Appearance, NLSIU maroon by
  default): main action solid, the others maroon on pale maroon. Two colours mean the same everywhere:
  **green approves** (Approve, Approve in bulk, Approve from Excel, Approve or reject, Accept, Verify, Mark
  Provisionally Accepted, and the button in their dialogs) and **red refuses or removes** (Reject, Return for
  correction, Delete). A disabled button is grey. Ticked rows are pale maroon on every list, Payment
  Approval too. **Bold** field titles, table headings and the name column.
  Code: `office.css`.
- **Phones:** one card per row instead of a wide table, filters behind a *Filters* button, 40px controls,
  no zoom or tap flash, bars clear of the notch and home indicator.

**Menu switching.**

- *Bug fixed:* going from one record list to another (Programmes → Undertakings → Mail Templates →
  Reminder Log) changed the heading but kept the first list's rows until a refresh. These menus share one
  route and the page was reused; `App.vue` now keys the page by `recordKey` too.
- The other pages' files load while the browser is idle (`router/index.js` `preloadPages`), the clicked
  item is marked at once and a thin bar shows if the page takes a moment.
- A list opened before shows its last rows at once while it loads again (`services/cache.js`: in memory
  only, emptied by every save, action or delete).
- Link boxes fetch their options when first used, not all on opening the page.
- Measured with 250 ms delay at 3 Mbit/s: first click on Candidates 1.4 s → 0.15 s to the page; a list
  opened before shows its rows in about 0.1 s (was 0.3 to 0.9 s).

Tests: `slcm/tests/clat/ui/clat_office_lists.spec.js` (each menu shows its own rows, item marked at once,
rows at once on return, ticks across pages and export, ticked transfers on Payment Approval, colours and
bold titles, phone cards). Deployment: `bench build --app slcm`, restart (no migrate).

## Office filters take several values (2027-01-01)

Every dropdown filter of the office app is a multi-select (`components/common/MultiFilter.vue`, on
frappe-ui's MultiSelect): search, tick boxes, **Clear** and **Select all** (only the choices the search
leaves, when something is typed). The box shows the value, or *3 selected* with the names as tooltip.
A record matches when it has **any** of the ticked values; different filters still narrow each other.

- **Where:** Candidates (Round, Status, Programme, Category, Allotted Category and the other standard
  filters), Master (Programme, CLAT year, Allotment list, Status), every record list, the Dashboard's
  Round filter, Reports, and Custom filter for Select and Link fields (Helpdesk too).
- **Still one value:** *Date Based On* (Fee Collection: a mode, not a filter) and *Round* on Interview
  Schedule (the report shows one round); `single: true` in `config/sections.js`. Forms and dialogs that act
  on one round (Interview slots, Download, Import) are not filters: they open with the list's round when
  exactly one is ticked.
- **Not set** can be ticked with other values. Yes and No together on a check field is no filter.
- **Address:** a filter with several values repeats its key (`?round=A&round=B`). Older links with one
  value, and the dashboard's `?status=A,B`, still work.
- **Dashboard:** `office.get_overview(admission_round)` takes one name or a list of names (each must exist)
  and still reads through `frappe.get_list`. With two or more rounds the figures are their sum and the
  Rounds table lists them.
- **Reports:** Outstanding Fee, Component-wise Fee, Offline Payments and Fee Collection accept one value or
  a list for each filter (`slcm.admission.clat.filter_values`). Desk's report filters and saved filters are
  unchanged.
- **Tests:** Playwright `clat_office_list_filters.spec.js` (Select, Link, Round, Status, Not set, custom
  filter, report), `clat_office_master_filters.spec.js`, `clat_office_dashboard.spec.js` (two rounds, headings
  that stay in view, sort, row click); Python `test_office_app_endpoints`, `test_outstanding_fee_report`,
  `test_offline_payment_from_portal`, `test_office_helpdesk_page`.
- **Deployment:** `bench build --app slcm`, restart (Python changed; no migrate).
