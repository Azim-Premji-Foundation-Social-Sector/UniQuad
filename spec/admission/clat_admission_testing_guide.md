# CLAT Admission: Testing Guide

Walks one round from import to Student Master. Run it on a test site, never on the live site.
Allow about 45 minutes. Module overview: [clat_admission.md](clat_admission.md).

## 0. Before you start

- [ ] `bench --site <site> migrate` has run. **Admission → CLAT Admission** shows in the sidebar.
- [ ] Outgoing email works (Email Account with *Enable Outgoing*), or check **Email Queue**.
- [ ] Razorpay Settings has **test** keys (for the online payment step).
- [ ] At least one **Programme** (e.g. BALLB) and one **Academic Year** exist.
- [ ] Test users: one with **Admission Admin**, one with **CLAT Document Verifier** only, one with **AAD Staff** only (must get no CLAT access), and one with no CLAT role.
- [ ] Programmes → the programme → **Verifier teams**: add the CLAT Document Verifier user as an Interview and Document Verifier. The round's Verifiers tab says "Team: from the programme" and lists them. Add someone else under the round's own Interview Verifiers: that list now applies to this round only; empty it again and the programme's team is back.
- [ ] Sample file: `spec/admission/clat_sample_allotment_list.csv` (6 fake candidates).
      Replace the `example.com` emails with mailboxes you can open if you want to receive the mails.

## 1. Settings

Open **CLAT Admission Settings**.

| Check | Expected |
|---|---|
| Mail Templates tab | All 13 templates are filled in (`CLAT - …`) |
| Rules tab → Document Requirements | 13 rows: Admit Card, Photo, Class X, Class XII, Annexure-I (UG), LLB (PG), Caste, EWS, Disability, Karnataka, Photo ID, Other |
| Rules tab → Verifier checklist | Interview pointers and "things to watch out for" |
| General tab | Set *Send Mails From*, and *Portal Base URL* (the site address candidates can open, e.g. `http://localhost:8010` on a test machine) |
| Look | Every tab has an icon; the active tab, **Save** and the other buttons are NLS maroon |

## 2. Create a round (Stage 0)

**CLAT Admission Round → New**
1. Round `CLAT 2027 - BA LLB - First List`, CLAT Year 2027, List First, Level UG, Programme, Academic Year, Status **Active**.
2. Attach a PDF as **Admission Notification**.
3. Schedule tab: set **D** to now, click **Schedule → Fill Dates from D**, and check the dates:
   form deadline D+1 14:00, verification D+1 to D+3, D+8 13:00, fee opens D+9.
   *For testing payments today*, change **University Fee opens** to today and the **fee deadline** to next week.
4. Fees: in **CLAT Admission Settings → Fee Structure**, add General, OBC/BC/EWS/PwD and SC/ST rows to *Fee Structure (BA LLB)* (and *LLM* for PG rounds). **Total** and **Net** fill in by themselves. Rounds have no fee table of their own.
5. Interview Slots: add 2 slots (capacity 2 each) with a Teams link, meeting ID and passcode.
6. Save.

**Expected:** a "From" later than "To" is refused on the round's save; the same category twice is refused on the Settings save.

## 3. Import the allotment list (Stage 1)

**Import Allotment List** → upload the sample CSV → Import.

| Check | Expected |
|---|---|
| Result | Created 6, updated 0, errors 0 |
| Summary on the round | 6 Allotted |
| Candidate 270000002 (OBC, PWD*) | PwD ticked. Documents include Caste Certificate and Disability Certificate |
| Candidate 270000004 (EWS) | EWS Certificate required |
| Candidate 270000005 (KA-Students) | Karnataka Student ticked. Karnataka Study Certificate required |
| Candidate 270000006 | Consortium Status = Exit |
| Fees tab of 270000003 (SC) | Group SC/ST. Net = Total − 20,000 − Confirmation Fee |
| Re-import the same file | Created 0, **updated 6**, no duplicates. Statuses unchanged |

**Sample sheet:** in the Import dialog, **Download sample sheet** gives an Excel file with the columns the importer reads and 3 example rows.

**Round control panel (Details tab):** after the import, it shows the totals, the **Next steps** cards (each with a count, its action button and **View**), candidates by status, and the key dates with "in N days".

## 4. Send the admission form (Stage 1)

Round → **Stage Actions → Send Admission Forms**.

- [ ] 6 candidates move to **Form Sent**. The *Admission form mail* time is filled (Mails tab).
- [ ] Email Queue / inbox: subject "CLAT 2027: Provisional Allotment to B.A., LL.B. (Hons.) Programme at NLSIU", personal link, upload deadline as "1400 hours, …", notification PDF attached.
- [ ] Candidate → **Mails → Preview / Resend a Mail** shows the same mail.

**Form reminder (2027 draft "Reminder to fill the details"):**

- [ ] Round → *Waiting for the form* → **Send Reminders** (or the dashboard's *Waiting for form* card, or a Form Sent candidate → **Actions → Send Form Reminder**). Only **Form Sent** candidates get it; the *Form reminder* time is filled.
- [ ] Mail subject "Reminder – Mandatory Information Submission on Admission Portal", deadline as "1400 hours on January 08, 2027", login button.
- [ ] A candidate who already submitted: **Send Form Reminder** is not offered, and the bulk action reports "Not allowed".
- [ ] Edit the text in **Settings → Mail Templates → Form Reminder Mail**, save, and preview again: the new text is used.

## 4b. Test logins without mail (Set Portal Password)

To give testers ready logins, tick the candidates in the list → **CLAT Bulk Actions → Set Portal
Password (no mail)…**, or open one candidate → **Portal → Set Portal Password**.

- [ ] As Admission Admin: the password is set, no mail is queued, the timeline says who set it.
      The candidate logs in at `/clat-admission` with the admit card and that password.
- [ ] Different passwords in the two boxes → "Passwords do not match". A weak password (under 8
      characters, letters only, or containing the admit card) is refused.
- [ ] As an Admission Officer (write on the candidate, not on permlevel 1): the button is not
      shown, and calling the method through the API is refused.
- [ ] A candidate who was logged in on the portal is logged out.
- Browser test: `slcm/tests/clat/ui/clat_set_portal_password.spec.js` (Desk form, Desk list, staff app).

## 5. Candidate portal (Stage 2)

Open the link from the mail (or the candidate's **Portal → Open Portal**) in a private window, as a guest.

| Step | Expected |
|---|---|
| Open the link | Name, admit card, rank, category and the step bar. Allotment data is not editable |
| Change one letter of the token in the URL | "This link is not valid" |
| Submit with nothing filled | "Please upload: …" or "Please fill: …" |
| Upload a `.txt`, or a PDF over 5 MB | Refused with the allowed types / size |
| Rename a `.txt` to `.pdf` and upload it | "does not look like a valid PDF" |
| Fill the form, upload every **Required** document, tick all declarations, **Submit form** | "Submitted". Status **Form Submitted** |
| 270000005 (Karnataka): enter 4 years of schooling and submit | Refused: at least 7 years |
| Choose Class XII = *Appearing (Declaration)* (UG) and save | The Class XII Marksheet row is replaced by **Class XII Declaration (Annexure-I)** |
| Phone width (≈ 390 px) | One column, no sideways scrolling |
| In Desk, the candidate's Documents tab | Files are private (`/private/files/…`). Opening one in the guest window gives 403 |

Do this for 3–4 candidates. Leave 270000004 (Float) unsubmitted.

## 5b. Ask for documents before or after submission

1. Use a candidate at **Form Sent**. In the **Documents** tab, set one row to **Returned for Correction** and write the problem in **Remarks**.
   - [ ] A yellow banner says "Marked Returned for Correction: … Send the correction mail".
2. **Actions → Ask for Documents (correction mail)** saves the form and opens the dialog.
   - [ ] The text is pre-filled with the remark and the mandatory documents not uploaded yet.
3. **Send**.
   - [ ] Status **Returned for Correction**, the correction mail is queued, and the banner turns blue ("Waiting for the candidate…").
   - [ ] On the portal the document shows a red "To fix: …" note and uploads are open even after the form deadline.
   - [ ] After a re-upload the note disappears and the document is Pending again. **Submit corrections** clears "Open for corrections".
4. An **Allotted** candidate (form not sent) does not offer the action.

## 6. Interviews and verification (Stage 3 and the decision)

1. Round → **Stage Actions → Assign Interview Slots** (send mail ticked).
   - [ ] Submitted candidates are placed in **rank order**, at most *capacity* per slot. The message reports any still waiting.
   - [ ] Interview mail: date, slot, Teams link, meeting ID, passcode. The portal shows the same block.
   - [ ] The round's Interview Slots tab shows the **Assigned** counts.
2. Log in as the **CLAT Document Verifier** user and open a candidate in Interview Scheduled.
   - [ ] The Verification tab shows the checklist. Document rows show the guidance.
3. **Actions → Record Verification**:
   - **No: send a correction mail**, with text such as "EWS certificate is older than one year".
     - [ ] Status **Returned for Correction**, *Open for corrections* ticked, correction mail received.
     - [ ] The portal shows the "Returned for correction" box. Re-upload, then **Submit corrections** → *Open for corrections* is cleared.
   - **Yes: provisionally accept** (keep "mark uploaded documents as Verified" ticked).
     - [ ] Status **Provisionally Accepted**. Mandatory documents are Verified. The acceptance mail shows the Consortium Confirmation Fee and University Fee deadlines.
   - Untick "mark … as Verified" with one mandatory document still Pending → refused, and the document is named.
   - **Reject** another candidate (remarks required) → status **Rejected**, cancellation mail.
4. Log in as the **no-role** user → the candidate list and the dashboard are not accessible.

## 7. Confirmation Fee and University Fee (Stages 5 and 6)

1. On an accepted candidate, tick **Confirmation Fee paid to the Consortium**, or re-import the
   Consortium list with the *Confirmation Fee* column.
2. Round → **Send Fee Payment Links**.
   - [ ] Status **Fee Pending**, University Fee **Pending**. The fee mail shows the total, the two
         deductions, the net amount, the portal link and the financial aid / PM Vidyalaxmi text.
3. Portal: the **University Fee** card shows the breakdown and **Pay ₹ …**.
   - Set the round's *University Fee opens* to tomorrow → the portal says "Payment opens on …". Set it back.
4. **Pay** with Razorpay test credentials (UPI `success@razorpay`, or test card 4111 1111 1111 1111).
   - [ ] The portal shows "Paid ₹ … on …" and a reference.
   - [ ] Candidate: **Fee Paid**, mode Online, a Payment Request link. **SLCM Payment Request** is Paid.
   - [ ] Fee received mail.
   - [ ] Close the browser right after paying, before the success callback. The webhook or the 15-minute reconciler still marks the candidate Fee Paid.
5. Another candidate: **Actions → Record Offline Payment** (amount, UTR) → Fee Paid, mode Offline.
6. Financial aid: on the portal, answer "Applied" for University aid. In Desk, set **Approved** and an amount on the Fees tab.
   - [ ] The portal cannot set Approved: try it and the value is ignored.

## 8. Fee default and reminders (daily job)

Use `bench --site <site> execute slcm.admission.clat.scheduler.daily` instead of waiting for 10:00.

| Setup | Expected |
|---|---|
| Fee deadline = 3 days from today; one candidate Fee Pending | Fee reminder mail ("3 day(s) left") |
| Fee deadline = 1 hour ago, *Cancel automatically* **off** | Candidate stays Fee Pending, University Fee **Overdue**. The list shows "Fee Overdue" |
| Same, with *Cancel automatically* **on** | Candidate **Cancelled** with reason "University Fee not paid by the deadline", and a cancellation mail |
| Class XII deadline = today + 15 days; an Annexure-I candidate who has paid | Class XII reminder mail |

## 9. Reporting Day and student creation (Stages 7–9)

1. Round: set **Reporting Day** → **Send Reporting Day Mails** → the mail says report with a parent and the originals. The accommodation line depends on the Bengaluru answer.
2. Candidate → **Mark Reported on Campus**:
   - Without *Original documents verified* → refused.
   - With it → **Admission Confirmed**, Reported On = today.
3. **Create Student** (or round → **Create Students**) → **Enrolled**. Open **Student Master**:
   - [ ] Admission Type CLAT, admit card, rank, programme, academic year, category / EWS / PwD / Karnataka,
         parents, Class X / XII, and documents (photo, marksheets, caste, ID) are filled in.
   - [ ] Running it again does not create a second student.
4. Annexure-I candidate: the portal shows **Class XII marksheet** upload. Upload it → Desk timeline note → **Class XII → Class XII Received**.

## 10. Withdrawals and closed candidates

- 270000006 (Exit): **Withdraw / Cancel → Withdrawn** with a reason → no mail unless ticked. The portal shows "Your admission is withdrawn".
- **Send Fee Payment Link** on a Withdrawn candidate is not offered. Calling it through the API is refused.

## 11. Dashboard, bulk actions and master sheet

**Dashboard** (**CLAT Admission → Dashboard**):
- [ ] It opens on **All rounds**: the header shows the candidate count and the update time, and the all-rounds table is at the bottom. Click a round name to focus on it.
- [ ] Six KPI cards (allotted, forms submitted %, documents verified %, fee paid % with ₹ collected, admission confirmed %, needs action). **Needs action** is maroon-tinted when anything is waiting.
- [ ] With one round selected: the header shows the current phase and the next deadline, and the **Needs action** rows have buttons (Send forms, Assign slots, Send fee links, Send mails, Create students) that run on that round.
- [ ] The funnel (Allotted → Form submitted → Verified → Fee paid → Reported → Student created) shows % and the drop between steps. Fee collected and still due are shown with a bar. The category table matches the list.
- [ ] Every number opens the candidate list with the same filters. Everything is maroon or grey.
- [ ] As CLAT Document Verifier the dashboard works. As the AAD Staff-only user the CLAT office, candidates and reports are not available. As the no-role user it is not available.

**CLAT Bulk Actions** (candidate list, top bar; tick candidates first):

| Action | Expected |
|---|---|
| Any action with nothing ticked | "Select candidates" message |
| Send Admission Form | Form mails queued |
| Send Form Reminder | Reminder queued for Form Sent candidates; others "Not allowed" |
| Schedule Interview (same slot)… | All ticked get that date/slot/Teams link and the interview mail |
| Ask for Documents (correction mail)… | Text empty: each candidate gets their own list of returned/missing documents |
| Mark Consortium Confirmation Fee Paid… | Ticked with the date |
| Send Fee Payment Link on candidates not yet accepted | "Done for 0. Not done: … reason"; the rest still go through |
| Resend a Mail… | The chosen mail is queued for each |
| Withdraw / Cancel… | Status and reason set, with an optional cancellation mail |

More than 20 candidates run in the background and you get a notification with any failures.

**Master sheet:** Round → **Download Master Sheet** gives an Excel file with the office's master-sheet columns (admit card … Registration Mail Sent).

## 12. Automated tests

```
bench --site <site> set-config allow_tests true
bench --site <site> run-tests --module slcm.admission.doctype.clat_admission_candidate.test_clat_admission_candidate
bench --site <site> run-tests --module slcm.admission.doctype.clat_admission_candidate.test_clat_mail_drafts
```

`test_clat_mail_drafts` (8 tests) renders every mail for a BA LLB and an LLM candidate (no leftover
Jinja, no "None"), checks the 2027 draft wording, the Form Reminder stage guard, permission and
round step, the public-only notification link, and that the dec09 patch updates defaults, keeps
office edits and can run twice.

18 tests cover: import header mapping and re-import, duplicates, fee groups and net amount, bad tokens,
portal edit limits, fake PDFs, reserved-category uploads, the deadline lock, the Karnataka 7-year rule,
slot assignment by rank and capacity, the return-for-correction → corrections → acceptance loop, online payment
(short amount refused, idempotent), the payment window, offline payment → reporting → Student Master,
fee default (overdue and auto-cancel), asking for documents before submission, parameterised bulk
actions, stage guards, and permission checks on single and bulk actions.
