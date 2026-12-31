# Student Portal — Services area (Helpdesk, Hostel, Venue Booking, Placements)

Vue pages of the Student Portal app (`frontend/src/student_portal/`) that replaced the server-rendered
`www/student-portal/support|hostel|venue-booking|placement` pages on 2026-12-07.

| Page | Route | Section key (Student Portal Settings) | Vue | Backend |
|---|---|---|---|---|
| Helpdesk | `/student-portal/support` (old `/helpdesk` redirects) | `support` (`menu_helpdesk`, needs the helpdesk app) | `pages/Helpdesk.vue`, `composables/useHelpdeskFrame.js` | none (Helpdesk app in a frame) |
| Hostel | `/student-portal/hostel` | `hostel` (always on) | `pages/Hostel.vue`, `components/services/Hostel*.vue` | `slcm/student_portal/hostel.py` |
| Venue Booking | `/student-portal/venue-booking` | `venue_booking` (`menu_venue_booking`) | `pages/VenueBooking.vue`, `components/services/VenueBooking*.vue`, `composables/useVenueBookingForm.js` | `slcm/student_portal/venue_booking.py` + `slcm/api/student_portal.py` venue methods |
| Placements | `/student-portal/placement` | `placement` (`menu_placement`) | `pages/Placement.vue`, `components/services/Placement*.vue` | `slcm/student_portal/placement.py` |

API module: `slcm/api/student_portal_services.py`. Every endpoint starts with
`require_student(section=…)` (signed in, Student Portal role, own Student Master, page switched on);
the student is never taken from the client. Front-end service: `services/services.js`.

## Helpdesk
The Helpdesk app (`session.helpdeskPath`: `/helpdesk/my-tickets`, `/helpdesk/tickets` for agents) in a
frame. The frame's sidebar is hidden; it uses the portal font (the Google font link is added inside the
frame), follows light / dark mode, hides the agent-only Student ID / Year quick filters and paints the
transcript fee "Pay" button in the portal accent.
Deep links: `?ticket=<id>` opens a ticket; `?new=1` opens the new-ticket form; `?new=1&payment_ref=<txn>`
(return from a transcript checkout) hands `payment_ref` to the Helpdesk form, which checks the payment.
The frame's route is kept as `?hd=<path>` so refresh reopens it; `payment_ref` is never kept.
In View as Student the page stays in the menu and the phone tab bar (as the student sees it) but
shows a notice instead of the frame: the frame would open as the signed-in desk user and list their
own tickets (boot sends no `helpdesk_path`).

## Hostel
`GET get_hostel` → resident or not (Student Master *Is Hosteller* or an Active Student Hostel Profile).
For residents: hostel name / code / type / block, room + floor, bed, key number (handed over or not),
allotted since / until, allocation status, tenure, "allocation ends in N days" (≤ 30), hall leader and
warden (first Active warden by row order) with call / mail links, the office's remarks, and the
student's last 20 Hostel Complaints (type, description, severity, status, resolution).
Hostel / room / bed come from the hostel profile, then the Student Master residence fields; the active
Hostel Allocation wins for dates, status and remarks. The status pill shows the allocation status when
the office set one (e.g. Vacated), else "Active Resident".
`POST submit_hostel_complaint(complaint_type, severity, description)` and
`POST submit_hostel_leave_request(from_date, to_date, reason)` were moved from the old page (which had
no form for them) with validation; the page does not offer them (no UI before either).

## Venue Booking
`GET get_venue_bookings` → the student's bookings (linked to their Student Master or created by them,
newest 100), counts per status, venue types (Venue Type records).
- **Form**: venue type, expected attendees, start / end (default: next half hour, 30 minutes; moving the
  start keeps the length), duration, room (from `venue_booking.get_venue_query`: type, capacity ≥
  attendees, the venue's allowed roles, free at that time), event / purpose (≤ 140), description (≤ 500),
  optional attachment (PDF / JPG / PNG / DOC(X), ≤ 10 MB, uploaded **private**). Submit →
  `slcm.api.student_portal.submit_venue_booking`.
- **History**: tabs All / Pending / Approved / Rejected / Cancelled with counts (`?status=` keeps the tab),
  table from 1024 px, cards below; admin remarks; actions view attachment, upload / replace attachment
  and cancel (both only while Pending Allotment, the server's rule; cancel asks first).
- Server rules (`slcm/api/student_portal.py`, POST only, Student Portal role + page switch):
  `submit_venue_booking` re-runs the room search for the chosen room and refuses anything the picker
  would not offer; attendees ≥ 1; attachment must be a File the student uploaded, and is linked to the
  booking. `update_venue_booking_attachment` / `cancel_venue_booking`: own booking, Pending Allotment.
  The DocType refuses past starts and overlaps; non-admins can no longer change venue, type, times or
  attendees once a booking is Allotted / Rejected / Cancelled.
- The old capacity and "room already booked — proceed anyway" dialogs are gone: the picker only offers
  big-enough free rooms and the server refused overlaps anyway.

## Placements
`GET get_placement` → counts (open, applied, shortlisted), the latest offer, the placement profile
(CGPA, internships, LinkedIn link only when http(s), status, resume), open opportunities (status Open,
soonest deadline first; Deadline Passed / Applied / "Opens <date>") and the student's applications.
`POST apply_for_opportunity(opportunity)`: not applied before, status Open, inside the application
window, and the resume on the student's placement profile is used (no profile resume → "contact the
Placement Cell"). Students cannot set their own profile to Verified / Locked
(`StudentPlacementProfile.validate`) and cannot edit a Locked profile.

## Bugs fixed (regression tests in `slcm/tests/student_portal/test_services.py`)
| Bug | Test |
|---|---|
| Placement page raised `NameError` on every load (`now` not imported) | `TestPlacement.test_page_loads` |
| Apply never sent the mandatory resume, so it always failed; deadline not enforced | `test_apply_needs_profile_resume` |
| Students could mark their own placement profile Verified via `/api/resource` | `test_student_cannot_verify_own_profile` |
| Students could move an Allotted venue booking via `/api/resource` and it stayed Allotted | `test_allotted_booking_locked_for_student` |
| `submit_venue_booking` ignored the venue's allowed roles, type and capacity | `test_submit_applies_picker_rules` |
| Venue attachment accepted any string (another student's file, `javascript:`), uploaded public, orphan File | `test_attachment_must_be_own_upload` |
| `check_room_availability` filtered statuses no booking has; returned other students' event names | `test_availability_uses_real_statuses` |
| Room search failed from the portals (`get_venue_query` needed `txt`, the portal drops empty params; the Faculty Portal too) | `test_room_search_without_txt` |
| Writes accepted GET (venue submit / cancel / attachment / swap, support ticket, hostel, placement) | `TestServicesAccess.test_writes_are_post_only` |
| Hostel leave compared dates as strings | `TestHostel.test_leave_dates_validated` |

Also: the shared venue methods now require the Student Portal role and the Venue Booking page switch;
`get_swap_log` checks the booking is the user's (or readable by them).

## Tests
`bench --site <site> run-tests --module slcm.tests.student_portal.test_services` (19 tests).
