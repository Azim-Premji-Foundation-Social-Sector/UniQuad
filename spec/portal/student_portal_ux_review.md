# Student Portal: UX and visual review (2026-12-10)

A review of the Vue Student Portal on the local site, at 1366 px and 390 px. The dashboard was checked
with a full day of classes (mocked), and the other pages with a student who has little data.
Pages checked: Dashboard, Timetable, Attendance, Fees, Grades, Courses, Announcements, Profile,
Exam Timetable, Leave Request and Notifications.

## Score

| Area | Score | Notes |
|---|---|---|
| Visual design | 7 | Clean cards, one brand colour, consistent icons. Status colours have lost their meaning (see 1) |
| Typography | 6.5 | One serif face for everything, including tables and figures; many small upper-case labels |
| UX and flows | 7.5 | Clear navigation, deep links, good empty states, phone tab bar, PWA |
| Consistency | 7 | Shared SectionCard / KpiTile / EmptyState everywhere; a few outliers (see 5–7) |
| Spacing and layout | 7 | Even rhythm; dashboard columns were unbalanced (fixed) |
| Copy | 8 | Plain, friendly, specific; one abbreviation and one stale line (both fixed) |
| Progressive disclosure | 6.5 | Fees does it well; dashboard (fixed), Leave and Profile show too much up front |
| **Overall** | **7 / 10** | **About 8 once findings 1–4 are done** |

## Fixed in this change

- **Dashboard, Today's Classes** (was "Today's Sessions"): only today's classes, at most 3, starting
  from the class running now. It shows **Now**, **Next** and **Done** states and a count in the
  header ("6 classes · 3 left"). "View all N classes in Timetable" links to the full list. The "This
  week" and "Upcoming attendance sessions" lists are gone, so the card stays short. The API no
  longer stops at 6 classes, so the count is right on busy days.
- **Dashboard layout (follow-up, same day):** the calendar and Today's Classes now end level on wide
  screens. The calendar fills the row and the classes card stretches to it, which replaces the
  earlier sticky calendar that still left a gap. Course Insights moved to a full-width row of tiles
  and is hidden when there are no courses. Empty states inside cards are tighter (`py-6`). Quick
  Actions are 2 × 2 on tablets, with no orphan tile. Enrolment and Fee Summary are equal height.
- **Attendance:** counts show as `0` / `3`, not `00` / `03`, as on the dashboard. "OH" is spelled
  out as **Office Hours** on the tab, the course box and the session dialog.
- **Copy:** the empty state no longer says "check the week ahead below" after that section was
  removed.

## Open findings (most impact first)

1. **Status colours are all maroon** (Student Portal Settings: success, warning, info and danger
   are all `#920c24`). "Paid", "Active", "Enrolled", "No Dues", "All fees cleared", "Important"
   and the neutral notes on Leave and Bank Details all look like errors. **Fix in settings, no code
   needed:** success `#16a34a`, warning `#d97706`, info `#2563eb`, and keep danger maroon.
2. **Identity shown 3–4 times:** top-bar avatar, sidebar profile block and dashboard hero, plus a
   student strip on Fees, Grades and Profile. Keep one (the sidebar, or the hero on the dashboard
   only) and drop the strips, or reduce them to the term line.
3. **Leave Request** opens with four zero KPI tiles above the form. Hide the tiles until the
   student has at least one request.
4. **Profile** lists every field, including many `—`. Hide empty fields, or collapse them under
   "Show all details".
5. **Notifications** page doesn't use the shared PageHeader card or the shared EmptyState (it has
   a dashed box and a narrow centred column). Match the other pages.
6. **Typography:** use a sans or tabular face for numbers and tables (Fees, KPIs, timetable). Cut
   down the spaced upper-case micro-labels; the font's letter-spacing splits "AT TENDANCE".
7. **Data casing:** faculty names come in ALL CAPS with stray punctuation ("SIDHARTH CHAUHAN .").
   Title-case and trim them in the API, or clean the data.
8. **Quick Actions** repeat the sidebar and the phone tab bar. Make them task shortcuts (Pay fees,
   Apply for leave, Raise a ticket) or switch them off in settings.
9. **Calendar on an empty day** shows "Nothing scheduled" above a full empty hour grid. Show the
   message alone.
10. **Phone:** the Enrolment card falls to one long column, and the hero wraps "Trimester II"
    mid-phrase. Keep two columns at 360 px and above, and don't wrap the term label.
11. **Leave KPI icons:** Total, Approved and Rejected all use the same calendar icon.

## How it was checked

- Playwright screenshots of every page listed above, signed in with a dev session
  (`slcm.tests.student_portal.session.make_sid`).
- The e2e suite (`slcm/tests/student_portal/ui`), including the new
  `dashboard Today's Classes` test.
