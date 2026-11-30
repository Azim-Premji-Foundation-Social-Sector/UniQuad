"""Faculty Portal API, used by the Vue app in frontend/src/faculty_portal (served at /faculty-portal).

Every whitelisted method starts with slcm.faculty_portal.access.require_faculty(): a signed-in user
with the Faculty Portal role (Roles & Permissions > Portals) and a linked Faculty record. Writes
are POST only and pass write=True, which refuses an administrator's read-only preview. Data is
always limited to the faculty member's own classes.
"""

import datetime
import json

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit

from slcm.faculty_portal.access import require_faculty
from slcm.slcm.utils.attendance_lock import (
    assert_session_editable,
    compute_lock_state,
    get_lock_info_for_portal,
)
from slcm.utils.faculty_portal import get_faculty_name

# ── Shell ─────────────────────────────────────────────────────────────────

@frappe.whitelist(methods=["GET"])
def get_boot() -> dict:
    """Signed-in faculty member, the portal's look (with their own preferences) and menu."""
    from slcm.faculty_portal.boot import build_boot

    require_faculty()
    return build_boot()


@frappe.whitelist(methods=["GET"])
def get_faculty_notifications() -> dict:
    """Navbar bell: Faculty Announcements for this faculty member (newest 10, Urgent first), plus
    pending attendance and condonation requests. `pending_sessions` feeds the sidebar pill and is
    the same count as the dashboard's Attendance Tasks."""
    from slcm.faculty_portal.announcements import visible_announcements
    from slcm.faculty_portal.tasks import task_counts

    faculty_name = require_faculty()
    notifications = []

    for ann in visible_announcements(faculty_name, limit=10, with_content=False):
        notifications.append({
            "type": "announcement",
            "title": ann["title"],
            "category": ann["announcement_type"],
            "priority": ann["priority"],
            "subtitle": ann["publish_fmt"],
        })

    co_names = _get_faculty_class_names(faculty_name)
    pending = task_counts(co_names)["course_att"] if co_names else 0
    if pending:
        notifications.append({
            "type": "attendance",
            "title": _("{0} attendance session(s) pending").format(pending),
            "category": _("Attendance"),
            "priority": "Important" if pending > 2 else "Normal",
            "subtitle": _("Mark attendance for completed sessions"),
        })

    if co_names and frappe.get_meta("Student Attendance Condonation").has_field("faculty_recommendation"):
        cond_pending = frappe.db.count(
            "Student Attendance Condonation",
            filters={
                "class_name": ["in", co_names],
                "final_status": "Pending",
                "faculty_recommendation": ["in", ["", None, "Pending"]],
                "docstatus": ["<", 2],
            },
        )
        if cond_pending:
            notifications.append({
                "type": "condonation",
                "title": _("{0} condonation request(s) pending").format(cond_pending),
                "category": _("Condonation"),
                "priority": "Important",
                "subtitle": _("Awaiting your recommendation"),
            })

    return {
        "notifications": notifications,
        "count": len(notifications),
        "urgent_count": sum(1 for n in notifications if n.get("priority") == "Urgent"),
        "pending_sessions": pending,
    }


@frappe.whitelist(methods=["GET"])
def get_announcements() -> dict:
    """Faculty Announcements for this faculty member: Urgent first, then Important, then Normal."""
    from slcm.faculty_portal.announcements import visible_announcements

    rows = visible_announcements(require_faculty())
    return {
        "announcements": rows,
        "types": sorted({r["announcement_type"] for r in rows}),
        "counts": {
            "total": len(rows),
            "urgent": sum(1 for r in rows if r["priority"] == "Urgent"),
            "important": sum(1 for r in rows if r["priority"] == "Important"),
        },
    }


@frappe.whitelist(methods=["GET"])
def get_my_courses() -> dict:
    """My Courses: every class the faculty member teaches, with counts and the next session."""
    from slcm.faculty_portal.courses import my_courses

    return my_courses(require_faculty())


@frappe.whitelist(methods=["GET"])
def get_class_students(class_name: str) -> list:
    """Enrolled students of one of the faculty member's own classes."""
    from slcm.faculty_portal.courses import class_students

    return class_students(require_faculty(), class_name)


def _assert_session_owned_by_faculty(session, faculty_name):
    """Raise PermissionError unless the faculty member may act on this Attendance Session: they
    teach its class, or (a session with no class) they are its instructor. Before, a session with
    no class passed for every faculty member."""
    # The session's own instructor (a substitute, or a class reassigned later) may act on it too
    if session.get("instructor") and str(session.get("instructor")) == str(faculty_name):
        return
    class_name = session.get("class_name")
    if class_name:
        owner = frappe.db.get_value("Classes", class_name, "faculty")
        if owner is not None and str(owner) == str(faculty_name):
            return
    frappe.throw(_("You can only open attendance sessions of your own classes."), frappe.PermissionError)


# Attendance can be recorded as Present or Absent only (the mark dialog's two states)
ATTENDANCE_STATUSES = ("Present", "Absent")


def _assert_session_held(session):
    """Refuse attendance for a session that hasn't happened: Cancelled / Postponed, or a later day.
    The page makes these read-only; this stops a direct API call."""
    from slcm.faculty_portal.attendance import NOT_HELD_STATUSES

    if session.get("session_status") in NOT_HELD_STATUSES:
        frappe.throw(_("This session was {0}: attendance can't be recorded.").format(_(session.session_status).lower()))
    if session.get("session_date") and frappe.utils.getdate(session.session_date) > frappe.utils.getdate():
        frappe.throw(_("This session is on a later day: attendance can be recorded once it has started."))


def _get_owned_session(session_name, faculty_name):
    if not session_name or not frappe.db.exists("Attendance Session", session_name):
        frappe.throw(_("Attendance session not found."), frappe.DoesNotExistError)
    # Read as a system action: ownership is checked right below
    session = frappe.get_doc("Attendance Session", session_name)
    _assert_session_owned_by_faculty(session, faculty_name)
    return session


def _attendance_marking_enabled():
    value = frappe.db.get_single_value("Faculty Portal Settings", "enable_attendance_marking")
    return value is None or bool(int(value))


# Attendance Type shown to faculty: RFID/QR taps are "Biometric", everything
# else (Manual, Auto, or unset) reads as "Class attendance".
def _attendance_type_label(source):
    return "Biometric" if source in ("RFID", "QR") else "Class attendance"


@frappe.whitelist(methods=["GET"])
def get_attendance_page() -> dict:
    """Attendance page: the faculty member's classes, sessions (all terms), terms and today."""
    from slcm.faculty_portal.attendance import build_attendance_page

    return build_attendance_page(require_faculty())


@frappe.whitelist(methods=["GET"])
def get_session_students(session_name: str) -> dict:
    """Roster of an attendance session with each student's current status and the session audit."""
    faculty_name = require_faculty()
    session = _get_owned_session(session_name, faculty_name)
    # OH rosters come from the OH Student Group; refresh in memory so sessions
    # saved before that rule (or before the group changed) list the right students.
    if session.session_type == "Office Hour":
        session.update_attendance_summary()

    att_by_student = {
        r.student: r
        for r in frappe.get_all(
            "Student Attendance",
            filters={"attendance_session": session_name},
            fields=["name", "student", "source", "modified_by", "modified"],
            ignore_permissions=True,  # records of this (owned) session only
        )
    }
    roster = [row for row in session.get("students", []) if row.student]
    masters = {
        m.name: m
        for m in frappe.get_all(
            "Student Master",
            filters={"name": ["in", [r.student for r in roster] or [""]]},
            fields=["name", "first_name", "last_name", "registration_id", "passport_size_photo"],
            ignore_permissions=True,  # students of this (owned) session only
        )
    }
    user_ids = {a.modified_by for a in att_by_student.values() if a.modified_by}
    user_ids |= {u for u in (session.rfid_activated_by, session.modified_by) if u}
    user_names = dict(frappe.get_all("User", filters={"name": ["in", list(user_ids) or [""]]},
                                     fields=["name", "full_name"], as_list=True, ignore_permissions=True))

    show_photos = frappe.db.get_single_value("Faculty Portal Settings", "show_student_photos_attendance")
    show_photos = show_photos is None or bool(int(show_photos))

    students = []
    for row in roster:
        m = masters.get(row.student) or frappe._dict()
        full_name = " ".join(n for n in (m.get("first_name"), m.get("last_name")) if n)
        att = att_by_student.get(row.student)
        students.append({
            "student": row.student,
            "student_name": full_name or row.student,
            "reg_id": m.get("registration_id") or row.student,
            "student_image": (m.get("passport_size_photo") or None) if show_photos else None,
            "status": row.status or "Absent",
            "source": (att.source if att else None) or "—",
            "type_label": _attendance_type_label(att.source) if att else "Not marked",
            "marked_by": (user_names.get(att.modified_by) or att.modified_by) if att else "—",
            "marked_on": frappe.utils.format_datetime(att.modified, "dd MMM yyyy, hh:mm a") if att and att.modified else "—",
            "attendance_record": att.name if att else None,
        })

    # Footer audit: RFID activation, and the last attendance change (latest Student Attendance
    # edit, else the session's own modified time)
    last_updated_by, last_updated_on = session.modified_by, session.modified
    if att_by_student:
        latest = max(att_by_student.values(), key=lambda r: r.modified or "")
        if latest.modified and (not last_updated_on or latest.modified > last_updated_on):
            last_updated_by, last_updated_on = latest.modified_by, latest.modified
    if last_updated_by and last_updated_by not in user_names:
        user_names[last_updated_by] = frappe.db.get_value("User", last_updated_by, "full_name")

    return {
        "students": students,
        "session_name": session_name,
        "session_audit": {
            "rfid_activated_by": user_names.get(session.rfid_activated_by) or session.rfid_activated_by or None,
            "rfid_activated_on": frappe.utils.format_datetime(session.rfid_activation_time, "dd MMM yyyy, hh:mm a")
                if session.rfid_activation_time else None,
            "last_updated_by": user_names.get(last_updated_by) or last_updated_by or "—",
            "last_updated_on": frappe.utils.format_datetime(last_updated_on, "dd MMM yyyy, hh:mm a")
                if last_updated_on else "—",
        },
        "lock": get_lock_info_for_portal(session_name),
        "can_mark": _attendance_marking_enabled(),
    }


@frappe.whitelist(methods=["GET"])
def get_attendance_history(attendance_record: str) -> dict:
    """Change history (status + source over time) of one Student Attendance record of the faculty
    member's own sessions, from Frappe's Version log."""
    faculty_name = require_faculty()
    if not attendance_record or not frappe.db.exists("Student Attendance", attendance_record):
        frappe.throw(_("Attendance record not found."), frappe.DoesNotExistError)
    att = frappe.get_doc("Student Attendance", attendance_record)
    if att.attendance_session:
        _get_owned_session(att.attendance_session, faculty_name)
    else:
        # No session: allowed only for the faculty member's own class
        _assert_session_owned_by_faculty(frappe._dict(class_name=att.get("class_name")), faculty_name)

    versions = frappe.get_all(
        "Version",
        filters={"ref_doctype": "Student Attendance", "docname": attendance_record},
        fields=["name", "data", "owner", "creation"],
        order_by="creation asc",
        ignore_permissions=True,  # history of a record the faculty member owns (checked above)
    )
    owners = {v.owner for v in versions} | {att.modified_by}
    names = dict(frappe.get_all("User", filters={"name": ["in", list(owners)]}, fields=["name", "full_name"],
                                as_list=True, ignore_permissions=True))

    running_status = running_source = None
    raw_entries = []
    for v in versions:
        try:
            data = json.loads(v.data or "{}")
        except (ValueError, TypeError):
            continue
        field_changes = {row[0]: row[2] for row in data.get("changed") or [] if len(row) >= 3}
        if "status" not in field_changes and "source" not in field_changes:
            continue
        running_status = field_changes.get("status", running_status)
        running_source = field_changes.get("source", running_source)
        raw_entries.append({
            "creation": v.creation,
            "status": running_status or "—",
            "by": names.get(v.owner) or v.owner,
            "type_label": _attendance_type_label(running_source),
        })
    raw_entries.append({
        "creation": att.modified,
        "status": att.status or "—",
        "by": names.get(att.modified_by) or att.modified_by or "—",
        "type_label": _attendance_type_label(att.source),
    })

    # Collapse consecutive entries that look the same to the faculty (same status and type)
    entries = []
    for entry in raw_entries:
        if entries and entries[-1]["status"] == entry["status"] and entries[-1]["type_label"] == entry["type_label"]:
            continue
        entries.append(entry)
    for entry in entries:
        entry["date"] = frappe.utils.format_datetime(entry.pop("creation"), "dd MMM yyyy, hh:mm a") \
            if entry.get("creation") else "—"
        entry.pop("creation", None)
    entries.reverse()
    return {"entries": entries, "tracked": bool(versions)}


@frappe.whitelist(methods=["GET"])
def get_class_participation(session_name: str) -> dict:
    """Class / OH Participants tab: the week's group for this session, which hour slot it records
    into, and each student's saved participation and mark for that slot."""
    from slcm.slcm.utils.class_participation import (
        get_participation_context,
        get_participation_roster,
    )

    faculty_name = require_faculty()
    session = _get_owned_session(session_name, faculty_name)
    ctx = get_participation_context(session)
    if not ctx.available:
        return {"context": ctx, "students": [], "slot_recorded": False}
    return {"context": ctx, **get_participation_roster(ctx)}


@frappe.whitelist(methods=["POST"])
def activate_session_rfid(session_name: str) -> dict:
    """Open the RFID window of one of the faculty member's sessions (the Attendance Session rules
    apply: instructor or System Manager, not locked, once only). Returns the seconds left."""
    from slcm.slcm.doctype.attendance_session.attendance_session import open_rfid_window

    faculty_name = require_faculty(write=True)
    session = _get_owned_session(session_name, faculty_name)
    _assert_session_held(session)
    # Ownership is checked above (class faculty or the session's instructor)
    open_rfid_window(session)
    until = frappe.db.get_value("Attendance Session", session_name, "rfid_active_until")
    left = int((until - frappe.utils.now_datetime()).total_seconds()) if until else 0
    return {"rfid_seconds_left": max(left, 0)}


@frappe.whitelist(methods=["POST"])
def save_attendance(session_name: str, attendance: str | list, participation: str | list | None = None) -> dict:
    """Save attendance for an attendance session, plus (optionally) class participation marks for
    the session's week/slot (slcm.slcm.utils.class_participation)."""
    faculty_name = require_faculty(write=True)
    if not _attendance_marking_enabled():
        frappe.throw(_("Attendance marking is turned off in the Faculty Portal."), frappe.PermissionError)
    session = _get_owned_session(session_name, faculty_name)
    _assert_session_held(session)
    # Attendance and class participation both close at the lock time
    assert_session_editable(session)
    # Edits made while AAD has the session reopened carry the reopen reason into the edit log
    edit_reason = None
    lock_state = compute_lock_state(session)
    if lock_state.reopened and lock_state.past_lock:
        edit_reason = "Edited after AAD reopened attendance: {0}".format(lock_state.reopen_reason or "")
    # Same roster the faculty was shown (see get_session_students)
    if session.session_type == "Office Hour":
        session.update_attendance_summary()

    if isinstance(attendance, str):
        attendance = json.loads(attendance or "[]")
    if not isinstance(attendance, list):
        frappe.throw(_("Invalid attendance data."))
    att_map = {}
    for row in attendance:
        if not isinstance(row, dict) or not row.get("student") or row.get("status") not in ATTENDANCE_STATUSES:
            frappe.throw(_("Invalid attendance data."))
        att_map[row["student"]] = row["status"]

    present_count = absent_count = 0
    roster = [row for row in session.get("students", []) if row.student]
    existing_records = dict(frappe.get_all(
        "Student Attendance",
        filters={"attendance_session": session_name, "docstatus": ("<", 2)},
        fields=["student", "name"],
        as_list=True,
        ignore_permissions=True,
    ))
    for row in roster:
        status = att_map.get(row.student, "Absent")
        row.status = status
        if status == "Present":
            present_count += 1
        else:
            absent_count += 1

        # Upsert the real Student Attendance record (who / how / when lives there).
        # System action on the faculty member's own session (ownership checked above).
        existing = existing_records.get(row.student)
        if existing:
            att_doc = frappe.get_doc("Student Attendance", existing)
            att_doc.status = status
            att_doc.source = "Manual"
            if edit_reason:
                att_doc.edit_reason = edit_reason  # read by StudentAttendance.create_edit_log
            att_doc.save(ignore_permissions=True)
        else:
            frappe.get_doc({
                "doctype": "Student Attendance",
                "student": row.student,
                "attendance_session": session_name,
                "class_schedule": session.class_schedule,
                "class_name": session.get("class_name"),
                "course": session.get("course"),
                "attendance_date": session.session_date,
                "date": session.session_date,
                "session_type": session.session_type,
                "status": status,
                "source": "Manual",
                "hours_counted": session.duration_hours or 1.0,
            }).insert(ignore_permissions=True)

    total = len(roster)
    pct = round((present_count / total) * 100, 2) if total else 0

    # Reload before the final save: the Student Attendance upserts can touch the session's
    # `modified` (TimestampMismatchError on the stale doc otherwise)
    session = frappe.get_doc("Attendance Session", session_name)
    for row in session.get("students", []):
        row.status = att_map.get(row.student, "Absent")
    session.present_count = present_count
    session.absent_count = absent_count
    session.total_students = total
    session.attendance_percentage = pct
    session.attendance_marked = 1
    session.flags.ignore_validate = True
    session.save(ignore_permissions=True)

    # Keep the counters in case the controller recomputed them differently
    frappe.db.sql("""
        UPDATE `tabAttendance Session`
        SET present_count=%s, absent_count=%s, total_students=%s,
            attendance_percentage=%s, attendance_marked=1
        WHERE name=%s
    """, (present_count, absent_count, total, pct, session_name))

    # Class participation in the same transaction: a validation error rolls back attendance too
    from slcm.slcm.utils.class_participation import (
        get_participation_context,
        save_class_participation,
    )

    if isinstance(participation, str):
        participation = json.loads(participation) if participation else None

    ctx = get_participation_context(session)
    if ctx.available:
        final_att_map = {row.student: row.status for row in session.get("students", [])}
        save_class_participation(session, ctx, participation, final_att_map)
    elif participation:
        frappe.throw(ctx.reason or _("Class participation cannot be recorded for this session."))

    return {"success": True, "present": present_count, "absent": absent_count, "total": total}


@frappe.whitelist(methods=["GET"])
def get_condonation_requests() -> list:
    """Pending attendance condonation requests of the faculty member's classes."""
    from slcm.faculty_portal.attendance import condonation_requests

    return condonation_requests(require_faculty())


@frappe.whitelist(methods=["POST"])
def save_condonation_recommendation(doc_name: str, recommendation: str, remarks: str | None = None) -> dict:
    """Record the course faculty's recommendation on a pending condonation request."""
    faculty_name = require_faculty(write=True)
    if recommendation not in ("Recommended", "Not Recommended"):
        frappe.throw(_("Choose Recommended or Not Recommended."))
    if not doc_name or not frappe.db.exists("Student Attendance Condonation", doc_name):
        frappe.throw(_("Condonation request not found."), frappe.DoesNotExistError)
    remarks = frappe.utils.strip_html(remarks or "").strip()
    if len(remarks) > 1000:
        frappe.throw(_("Remarks can be at most 1000 characters."))

    doc = frappe.get_doc("Student Attendance Condonation", doc_name)
    owner = frappe.db.get_value("Classes", doc.class_name, "faculty") if doc.class_name else None
    if owner is None or str(owner) != str(faculty_name):
        frappe.throw(_("You can only recommend requests of your own classes."), frappe.PermissionError)
    if doc.docstatus == 2 or doc.final_status != "Pending":
        frappe.throw(_("This request has already been decided."))

    doc.faculty_recommendation = recommendation
    doc.faculty_remarks = remarks
    doc.faculty_recommended_on = frappe.utils.now_datetime()
    # System action on a request of the faculty member's own class (checked above);
    # the fields are allowed on submit
    doc.save(ignore_permissions=True)
    return {"success": True, "recommendation": recommendation}


# ── Venue booking ─────────────────────────────────────────────────────────

@frappe.whitelist(methods=["POST"])
def create_venue_booking(event_name: str, venue_type: str, room: str, start_datetime: str, end_datetime: str,
                         expected_attendees: int = 0, reason: str = "") -> dict:
    """Request a venue for the signed-in faculty member (Venue Booking, Pending Allotment).
    Overlaps, past start times and inactive venues are refused by the Venue Booking controller."""
    faculty_name = require_faculty(write=True)

    event_name = (event_name or "").strip()
    if not event_name or not venue_type or not room or not start_datetime or not end_datetime:
        frappe.throw(_("Event, venue type, venue, start and end date/time are all required."))
    try:
        attendees = int(expected_attendees or 0)
    except (TypeError, ValueError):
        frappe.throw(_("Enter a valid number of attendees."))
    if attendees < 1:
        frappe.throw(_("Enter a valid number of attendees."))
    reason = (reason or "").strip()
    if len(reason) > 500:
        frappe.throw(_("Description can be at most 500 characters."))

    # The same rules as the room picker (venue type, capacity, the venue's allowed roles, free at
    # that time), so a direct call can't book a venue the page would not offer.
    from slcm.slcm.doctype.venue_booking.venue_booking import get_venue_query

    offered = get_venue_query(
        doctype="Venue Master", txt=room, searchfield="name", start=0, page_len=50,
        filters={"venue_type": venue_type, "expected_attendees": attendees, "include_booked": 0,
                 "start_datetime": start_datetime, "end_datetime": end_datetime},
    )
    if room not in {v.get("value") for v in offered or []}:
        frappe.throw(_("This venue can't be booked: it isn't of the chosen type, is too small, isn't open to you, or is taken at that time."))

    faculty_doc = frappe.db.get_value("Faculty", faculty_name, ["first_name", "last_name"], as_dict=True)
    requester_display = " ".join(x for x in (faculty_doc.first_name, faculty_doc.last_name) if x) if faculty_doc else ""

    doc = frappe.new_doc("Venue Booking")
    doc.event_name = event_name
    doc.venue_type = venue_type
    doc.venue = room
    doc.start_datetime = start_datetime
    doc.end_datetime = end_datetime
    doc.expected_attendees = attendees
    doc.reason = reason
    doc.requester_type = "Faculty"
    doc.requester_name = requester_display or str(faculty_name)
    doc.status = "Pending Allotment"
    # System action on the faculty member's behalf: the portal role has no desk create right
    doc.insert(ignore_permissions=True)
    return {"success": True, "name": doc.name}


@frappe.whitelist(methods=["GET"])
def get_my_venue_bookings() -> dict:
    """The signed-in faculty member's venue requests (newest first) with counts per status."""
    from slcm.faculty_portal.venue import my_bookings

    require_faculty()
    return my_bookings()


@frappe.whitelist(methods=["GET"])
def get_venue_types() -> list:
    require_faculty()
    return frappe.get_all("Venue Type", pluck="name", order_by="name asc", ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def cancel_my_venue_booking(name: str) -> dict:
    """Cancel one of the faculty member's own bookings while it is still Pending Allotment."""
    from slcm.faculty_portal.venue import cancel_booking

    require_faculty(write=True)
    return cancel_booking(name)


# ── Profile, password, preferences ────────────────────────────────────────

@frappe.whitelist(methods=["GET"])
def get_profile() -> dict:
    from slcm.faculty_portal.profile import get_profile as build

    return build(require_faculty())


@frappe.whitelist(methods=["POST"])
def update_profile(phone: str | None = None, qualification: str | None = None, specialization: str | None = None,
                   experience_years: int | str | None = None, highlights: str | None = None,
                   institution: str | None = None) -> dict:
    """Update the fields a faculty member may edit on their own Faculty record."""
    from frappe.utils import strip_html

    faculty_name = require_faculty(write=True)
    # System action: faculty have no desk write right on Faculty; only these fields are changed
    doc = frappe.get_doc("Faculty", faculty_name)

    def clean(value, limit):
        value = strip_html(value or "").strip()
        if len(value) > limit:
            frappe.throw(_("Please keep each field under {0} characters.").format(limit))
        return value

    if phone is not None:
        doc.phone = clean(phone, 40)
    if qualification is not None:
        doc.qualification = clean(qualification, 140)
    if specialization is not None:
        doc.specialization = clean(specialization, 140)
    if experience_years is not None and str(experience_years).strip() != "":
        try:
            years = int(experience_years)
        except (ValueError, TypeError):
            frappe.throw(_("Years of experience must be a number."))
        if years < 0 or years > 80:
            frappe.throw(_("Years of experience must be between 0 and 80."))
        doc.experience_years = years
    if highlights is not None:
        doc.highlights = clean(highlights, 2000)
    if institution is not None:
        doc.institution = clean(institution, 140)

    doc.save(ignore_permissions=True)
    return {"success": True}


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=10, seconds=60 * 10)
def change_password(old_password: str, new_password: str) -> dict:
    """Change the signed-in user's password: the current password is checked and the new one must
    pass the System Settings password policy. Other sessions are signed out."""
    from frappe.core.doctype.user.user import test_password_strength
    from frappe.utils.password import check_password, update_password

    require_faculty()
    user = frappe.session.user
    if not old_password or not new_password:
        frappe.throw(_("Enter your current and new password."))
    if old_password == new_password:
        frappe.throw(_("The new password must be different from the current one."))
    if len(new_password) < 8:
        frappe.throw(_("The new password must be at least 8 characters."))

    try:
        check_password(user, old_password, delete_tracker_cache=False)
    except frappe.AuthenticationError:
        frappe.throw(_("Current password is incorrect. Please try again."))

    result = test_password_strength(new_password, user_data=frappe.db.get_value(
        "User", user, ["first_name", "middle_name", "last_name", "email", "birth_date"]))
    feedback = (result or {}).get("feedback") or {}
    if feedback and not feedback.get("password_policy_validation_passed", True):
        frappe.throw(_("This password is too weak. {0}").format(
            " ".join(x for x in [feedback.get("warning"), *(feedback.get("suggestions") or [])] if x)))

    update_password(user, new_password, logout_all_sessions=True)
    return {"success": True}


# Faculty Portal User Preferences the Settings page may change, and the setting that unlocks each
_PREF_GATES = {
    "theme_mode": "allow_theme_override",
    "primary_color_override": "allow_theme_override",
    "font_size_pref": "allow_font_size_override",
    "layout_density_pref": "allow_density_override",
    "hide_today_schedule": "allow_dashboard_customization",
    "hide_pending_evaluations": "allow_dashboard_customization",
    "hide_class_statistics": "allow_dashboard_customization",
}
_PREF_OPTIONS = {
    "theme_mode": ("", "Follow Portal", "Light", "Dark"),
    "font_size_pref": ("", "Small", "Normal", "Large"),
    "layout_density_pref": ("", "Compact", "Normal"),
}


@frappe.whitelist(methods=["POST"])
def save_preferences(**prefs) -> dict:
    """Save the faculty member's own portal preferences (only the ones the admin has unlocked in
    Faculty Portal Settings > Self-Service Permissions). Returns the fresh boot data."""
    import re

    from slcm.faculty_portal.boot import build_boot

    require_faculty(write=True)
    user = frappe.session.user
    settings = frappe.db.get_singles_dict("Faculty Portal Settings")

    values = {}
    for field, gate in _PREF_GATES.items():
        if field not in prefs:
            continue
        if not int(settings.get(gate) if settings.get(gate) is not None else 1):
            continue
        value = prefs[field]
        if field.startswith("hide_"):
            value = 1 if str(value).lower() in ("1", "true") else 0
        elif field == "primary_color_override":
            value = (value or "").strip()
            if value and not re.fullmatch(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})", value):
                frappe.throw(_("Choose a valid colour."))
        else:
            value = value or ""
            if value not in _PREF_OPTIONS[field]:
                frappe.throw(_("Invalid value for {0}.").format(field))
        values[field] = value

    if frappe.db.exists("Faculty Portal User Preferences", user):
        doc = frappe.get_doc("Faculty Portal User Preferences", user)
    else:
        doc = frappe.new_doc("Faculty Portal User Preferences")
        doc.faculty_user = user
    doc.update(values)
    # Own preferences only (the controller enforces the owner); the role has no desk right
    doc.save(ignore_permissions=True) if not doc.is_new() else doc.insert(ignore_permissions=True)
    return build_boot()


# ── Drill-down helpers ─────────────────────────────────────────────────────

def _active_academic_years():
    return frappe.get_all("Academic Year", filters={"status": "Active"}, pluck="name")


def _get_faculty_classes(faculty_name, fields=None, active_only=True):
    """Classes this faculty teaches. With active_only, limited to Active
    academic years (when any year is marked Active)."""
    filters = {"faculty": faculty_name}
    if active_only:
        active_ays = _active_academic_years()
        if active_ays:
            filters["academic_year"] = ["in", active_ays]
    return frappe.get_all(
        "Classes",
        filters=filters,
        fields=fields or ["name"],
        order_by="academic_year desc, academic_term asc, course_name asc",
        ignore_permissions=True,
    )


def _get_faculty_class_names(faculty_name, active_only=True):
    """Return list of (active) class names taught by the faculty."""
    return [c.name for c in _get_faculty_classes(faculty_name, active_only=active_only)]


def _class_label(c):
    """'Course Name · Section A' / 'Course Name · Group G1' for a Classes row."""
    group = c.get("group_name") if c.get("class_type") == "Group" else c.get("section")
    return " · ".join(filter(None, [c.get("course_name") or c.get("course") or c.get("name"), group]))


def _class_label_map(class_names):
    """{class name: display label} for the given Classes."""
    if not class_names:
        return {}
    return {
        c.name: _class_label(c)
        for c in frappe.get_all(
            "Classes",
            filters={"name": ["in", list(class_names)]},
            fields=["name", "course", "course_name", "class_type", "section", "group_name"],
            ignore_permissions=True,
        )
    }


def _class_student_count(class_name):
    """Number of Enrolled students in a class."""
    return frappe.db.count(
        "Class Enrolled Student",
        {"parenttype": "Classes", "parent": class_name, "status": "Enrolled"},
    )


def _faculty_teaches_course(faculty_name, course, academic_term=None):
    """True if the faculty is the faculty of any Classes for `course`
    (in `academic_term`, when given)."""
    filters = {"faculty": faculty_name, "course": course}
    if academic_term:
        filters["academic_term"] = academic_term
    return bool(frappe.db.exists("Classes", filters))


# ── Dashboard ────────────────────────────────────────────────────────────

@frappe.whitelist(methods=["GET"])
def get_dashboard() -> dict:
    """Dashboard: today's and the next 7 days' sessions, key figures and pending tasks."""
    from slcm.faculty_portal.dashboard import build_dashboard

    return build_dashboard(require_faculty())


@frappe.whitelist(methods=["GET"])
def get_announcement_ticker() -> list:
    """The latest 5 announcements for the dashboard ticker (titles only)."""
    from slcm.faculty_portal.announcements import visible_announcements

    return visible_announcements(require_faculty(), limit=5, with_content=False)


def _class_stats(class_names):
    """{class: {students, sessions, avg_attendance}} in two grouped queries."""
    stats = {c: {"students": 0, "sessions": 0, "avg_attendance": 0.0} for c in class_names}
    if not class_names:
        return stats
    for r in frappe.db.sql(
        """SELECT parent, COUNT(*) AS n FROM `tabClass Enrolled Student`
           WHERE parenttype = 'Classes' AND parent IN %(classes)s AND status = 'Enrolled'
           GROUP BY parent""",
        {"classes": tuple(class_names)}, as_dict=True,
    ):
        stats[r.parent]["students"] = r.n
    for r in frappe.db.sql(
        """SELECT class_name, COUNT(*) AS n, AVG(attendance_percentage) AS avg_pct
           FROM `tabAttendance Session`
           WHERE class_name IN %(classes)s AND attendance_marked = 1
           GROUP BY class_name""",
        {"classes": tuple(class_names)}, as_dict=True,
    ):
        stats[r.class_name]["sessions"] = r.n
        stats[r.class_name]["avg_attendance"] = round(float(r.avg_pct or 0), 1)
    return stats


def _filter_options(rows, key):
    return sorted({str(r.get(key)) for r in rows if r.get(key) not in (None, "", "—")})


@frappe.whitelist(methods=["GET"])
def drilldown_subjects() -> dict:
    """Drill-down: the classes this faculty member teaches (Active academic years)."""
    import urllib.parse

    faculty_name = require_faculty()
    classes = _get_faculty_classes(
        faculty_name,
        fields=["name", "course", "course_name", "class_type", "section", "group_name",
                "academic_term", "academic_year", "credit"],
    )
    stats = _class_stats([c.name for c in classes])

    rows = []
    for cls in classes:
        st = stats.get(cls.name, {})
        q = urllib.parse.quote(cls.name)
        rows.append({
            "class_name": cls.name,
            "course_name": _class_label(cls),
            "course_link": f"/faculty-portal/my-classes?class_name={q}",
            "term": cls.academic_term or "—",
            "academic_year": cls.academic_year or "—",
            "credits": cls.credit or 0,
            "students": st.get("students", 0),
            "sessions": st.get("sessions", 0),
            "avg_attendance": st.get("avg_attendance", 0.0) if st.get("sessions") else None,
            "action_btn": _("Attendance"),
            "action_link": f"/faculty-portal/attendance?class_name={q}",
        })

    return {
        "title": _("Courses"),
        "unit": "course",
        "columns": [
            {"key": "course_name",    "label": _("Class"),            "type": "link", "link_key": "course_link"},
            {"key": "term",           "label": _("Term"),             "type": "text"},
            {"key": "academic_year",  "label": _("Academic Year"),    "type": "text"},
            {"key": "credits",        "label": _("Credits"),          "type": "number"},
            {"key": "students",       "label": _("Students"),         "type": "number"},
            {"key": "sessions",       "label": _("Sessions Held"),    "type": "number"},
            {"key": "avg_attendance", "label": _("Avg Attendance"),   "type": "percent"},
            {"key": "action_btn",     "label": _("Action"),           "type": "button", "link_key": "action_link"},
        ],
        "rows": rows,
        "count": len(rows),
        "filters": [
            {"key": "academic_year", "label": _("Academic Year"), "options": _filter_options(rows, "academic_year")},
            {"key": "term", "label": _("Term"), "options": _filter_options(rows, "term")},
        ],
    }


@frappe.whitelist(methods=["GET"])
def drilldown_students() -> dict:
    """Drill-down: the students enrolled in this faculty member's classes, one row per student
    (their classes listed), so the count matches the dashboard's Students figure."""
    faculty_name = require_faculty()
    classes = _get_faculty_classes(
        faculty_name, fields=["name", "course", "course_name", "class_type", "section", "group_name"]
    )
    labels = {c.name: _class_label(c) for c in classes}
    empty = {"title": _("Students"), "unit": "student", "columns": [], "rows": [], "count": 0, "filters": []}
    if not labels:
        return empty

    raw = frappe.db.sql(
        """
        SELECT se.student, sm.first_name, sm.last_name, sm.registration_id, sm.gender,
               sm.passport_size_photo,
               COALESCE(NULLIF(ces.section, ''), sm.section) AS student_section,
               pm.program_name, ces.parent AS class_name
        FROM `tabClass Enrolled Student` ces
        JOIN `tabStudent Enrollment` se ON se.name = ces.student_enrollment
        LEFT JOIN `tabStudent Master` sm ON sm.name = se.student
        LEFT JOIN `tabProgramme` pm ON pm.name = se.program
        WHERE ces.parenttype = 'Classes' AND ces.parent IN %(classes)s AND ces.status = 'Enrolled'
        ORDER BY sm.first_name, sm.last_name
        """,
        {"classes": tuple(labels)},
        as_dict=True,
    )

    by_student = {}
    for r in raw:
        row = by_student.get(r.student)
        if not row:
            row = by_student[r.student] = {
                "student_id": r.registration_id or r.student,
                "student_name": " ".join(n for n in (r.first_name, r.last_name) if n) or r.student,
                "student_image": r.passport_size_photo or "",
                "gender": r.gender or "—",
                "program": r.program_name or "—",
                "section": r.student_section or "—",
                "_courses": [],
            }
        label = labels.get(r.class_name)
        if label and label not in row["_courses"]:
            row["_courses"].append(label)

    rows = []
    for row in by_student.values():
        row["courses"] = ", ".join(row.pop("_courses"))
        rows.append(row)

    return {
        "title": _("Students"),
        "unit": "student",
        "columns": [
            {"key": "student_id",   "label": _("Student ID"), "type": "text"},
            {"key": "student_name", "label": _("Name"),       "type": "person", "image_key": "student_image"},
            {"key": "gender",       "label": _("Gender"),     "type": "text"},
            {"key": "program",      "label": _("Programme"),  "type": "text"},
            {"key": "section",      "label": _("Section"),    "type": "text"},
            {"key": "courses",      "label": _("Courses"),    "type": "text"},
        ],
        "rows": rows,
        "count": len(rows),
        "filters": [
            {"key": "program", "label": _("Programme"), "options": _filter_options(rows, "program")},
            {"key": "section", "label": _("Section"), "options": _filter_options(rows, "section")},
            {"key": "gender", "label": _("Gender"), "options": _filter_options(rows, "gender")},
        ],
    }


@frappe.whitelist(methods=["GET"])
def drilldown_pending_attendance() -> dict:
    """Drill-down: sessions whose attendance is still to be marked — the same rule as the
    dashboard's Attendance Tasks figure and the sidebar pill (slcm.faculty_portal.tasks)."""
    import urllib.parse

    from slcm.slcm.utils.class_participation import get_session_task_flags
    from slcm.utils.faculty_portal import fmt_time

    faculty_name = require_faculty()
    co_names = _get_faculty_class_names(faculty_name)
    today = frappe.utils.getdate()
    empty = {"title": _("Attendance Tasks"), "unit": "session", "columns": [], "rows": [], "count": 0, "filters": []}
    if not co_names:
        return empty

    due = frappe.get_all(
        "Attendance Session",
        filters=[
            ["class_name", "in", co_names],
            ["session_date", "<=", today],
            ["docstatus", "<", 2],
            ["session_status", "not in", ["Cancelled", "Postponed"]],
        ],
        fields=["name", "class_name", "class_schedule", "session_date", "session_start_time",
                "session_end_time", "session_type", "attendance_marked", "room", "total_students"],
        order_by="session_date asc, session_start_time asc",
        ignore_permissions=True,  # scoped to the faculty member's classes
    )
    flags = get_session_task_flags(due)
    pending = [s for s in due if "course_att" in flags.get(s.name, ())]

    from slcm.faculty_portal.dashboard import session_venue_map

    labels = _class_label_map(co_names)
    venues = session_venue_map(pending)
    rows = []
    for s in pending:
        rows.append({
            "session": s.name,
            "course_name": labels.get(s.class_name, s.class_name),
            "date": frappe.utils.formatdate(s.session_date, "dd MMM yyyy"),
            "date_sort": str(s.session_date),
            "start_time": fmt_time(s.session_start_time),
            "venue": venues.get(s.name) or "—",
            "total_students": s.total_students or 0,
            "days_overdue": (today - frappe.utils.getdate(s.session_date)).days,
            "action_link": f"/faculty-portal/attendance?mark={urllib.parse.quote(s.name)}&from=dashboard",
        })

    return {
        "title": _("Attendance Tasks"),
        "unit": "session",
        "columns": [
            {"key": "course_name",    "label": _("Course"),        "type": "text"},
            {"key": "date",           "label": _("Session Date"),  "type": "text", "sort_key": "date_sort"},
            {"key": "start_time",     "label": _("Time"),          "type": "text"},
            {"key": "venue",          "label": _("Venue"),         "type": "text"},
            {"key": "total_students", "label": _("Students"),      "type": "number"},
            {"key": "days_overdue",   "label": _("Overdue"),       "type": "overdue"},
        ],
        "rows": rows,
        "count": len(rows),
        "filters": [{"key": "course_name", "label": _("Course"), "options": _filter_options(rows, "course_name")}],
    }


@frappe.whitelist(methods=["GET"])
def drilldown_condonation() -> dict:
    """Drill-down: pending condonation requests for this faculty's courses."""
    faculty_name = require_faculty()

    co_names = _get_faculty_class_names(faculty_name)
    if not co_names:
        return {"title": "Condonation Requests", "columns": [], "rows": [], "count": 0}

    try:
        raw = frappe.get_all(
            "Student Attendance Condonation",
            filters={
                "class_name": ["in", co_names],
                "final_status": "Pending",
                "faculty_recommendation": ["in", ["", None, "Pending"]],
            },
            fields=["name", "student", "class_name",
                    "reason", "faculty_recommendation", "final_status", "creation"],
            order_by="creation desc",
            ignore_permissions=True,
        )
    except Exception:
        raw = []

    co_map = _class_label_map(co_names)

    rows = []
    for r in raw:
        student_name = frappe.db.get_value(
            "Student Master", r.student,
            "concat(first_name, ' ', last_name)"
        ) or r.student

        rows.append({
            "request_id": r.name,
            "student": r.student,
            "student_name": student_name,
            "course_name": co_map.get(r.class_name, r.class_name),
            "reason": (r.reason or "—")[:80],
            "faculty_recommendation": r.faculty_recommendation or "Pending",
            "status": r.final_status or "Pending",
            "submitted": frappe.utils.formatdate(r.creation, "dd MMM yyyy"),
        })

    return {
        "title": "Condonation Requests",
        "columns": [
            {"key": "request_id",            "label": "Request ID",          "type": "text"},
            {"key": "student_name",          "label": "Student",             "type": "text"},
            {"key": "course_name",           "label": "Course",              "type": "text"},
            {"key": "reason",                "label": "Reason",              "type": "text"},
            {"key": "faculty_recommendation","label": "Your Recommendation", "type": "badge"},
            {"key": "status",                "label": "Final Status",        "type": "badge"},
            {"key": "submitted",             "label": "Submitted",           "type": "text"},
        ],
        "rows": rows,
        "count": len(rows),
    }


@frappe.whitelist(methods=["GET"])
def drilldown_student_groups() -> dict:
    """Drill-down: course-wise student group summary."""
    faculty_name = require_faculty()

    classes = _get_faculty_classes(
        faculty_name,
        fields=["name", "course", "course_name", "class_type", "section", "group_name",
                "academic_term", "academic_year"],
    )
    if not classes:
        return {"title": "Classes", "columns": [], "rows": [], "count": 0}

    rows = []
    for cls in classes:
        try:
            students = _class_student_count(cls.name)
        except Exception:
            students = 0

        if students > 0:
            try:
                att = frappe.db.sql(
                    """SELECT AVG(attendance_percentage) AS avg_pct
                       FROM `tabAttendance Session`
                       WHERE class_name = %s AND attendance_marked = 1""",
                    cls.name, as_dict=True,
                )
                avg_pct = round(float((att[0].avg_pct or 0) if att else 0), 1)
            except Exception:
                avg_pct = 0.0

            rows.append({
                "class_name": cls.name,
                "course_name": _class_label(cls),
                "term": cls.academic_term or "—",
                "academic_year": cls.academic_year or "—",
                "student_count": students,
                "avg_attendance": avg_pct,
            })

    rows.sort(key=lambda x: x["student_count"], reverse=True)

    return {
        "title": "Classes",
        "columns": [
            {"key": "course_name",    "label": "Class",            "type": "text"},
            {"key": "term",           "label": "Term",             "type": "text"},
            {"key": "academic_year",  "label": "Academic Year",    "type": "text"},
            {"key": "student_count",  "label": "Students",         "type": "number"},
            {"key": "avg_attendance", "label": "Avg Attendance %", "type": "percent"},
        ],
        "rows": rows,
        "count": len(rows),
    }


# ── Dashboard calendar ────────────────────────────────────────────────

_CAL_MAX_DAYS = 100
_HOLIDAY_ENTRY_TYPES = ("Holiday", "Weekly Off")


def _hhmm(t):
    """Time/timedelta/str → 'HH:MM' (24h), or '' when empty."""
    if not t:
        return ""
    if hasattr(t, "seconds"):
        h, rem = divmod(int(t.total_seconds()) % 86400, 3600)
        return f"{h:02d}:{rem // 60:02d}"
    parts = str(t).split(":")
    return f"{int(parts[0]):02d}:{int(parts[1]) if len(parts) > 1 else 0:02d}"


_WEEKDAY_FIELDS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


def _faculty_participant_event_names(faculty_name):
    """Events listing this faculty in their Participants table — as a Faculty
    reference, or by one of the faculty's email addresses (e.g. the Contact
    added by "Sync to Google Calendar")."""
    fac = frappe.db.get_value(
        "Faculty", faculty_name, ["user_id", "email", "official_email_id"], as_dict=True
    ) or frappe._dict()
    emails = list({e.strip().lower() for e in (fac.user_id, fac.email, fac.official_email_id) if e and e.strip()})

    conditions = ["(ep.reference_doctype = 'Faculty' AND ep.reference_docname = %(faculty)s)"]
    if emails:
        conditions.append("LOWER(ep.email) IN %(emails)s")
    return frappe.db.sql_list(
        f"""SELECT DISTINCT ep.parent FROM `tabEvent Participants` ep
            WHERE ep.parenttype = 'Event' AND ({' OR '.join(conditions)})""",
        {"faculty": str(faculty_name), "emails": tuple(emails)},
    )


def _event_occurrences(ev, start, end):
    """(start_datetime, end_datetime) of each occurrence of `ev` overlapping
    start..end, expanding Daily / Weekly (on its ticked weekdays) / Monthly /
    Yearly repeats up to repeat_till."""
    from dateutil.relativedelta import relativedelta

    starts_on = frappe.utils.get_datetime(ev.starts_on)
    ends_on = frappe.utils.get_datetime(ev.ends_on) if ev.ends_on else starts_on
    ends_on = max(ends_on, starts_on)
    duration = ends_on - starts_on

    def overlaps(s, e):
        return s.date() <= end and e.date() >= start

    if not ev.repeat_this_event:
        return [(starts_on, ends_on)] if overlaps(starts_on, ends_on) else []

    last = min(end, frappe.utils.getdate(ev.repeat_till)) if ev.repeat_till else end
    out = []
    if ev.repeat_on in ("Daily", "Weekly"):
        weekdays = {i for i, f in enumerate(_WEEKDAY_FIELDS) if ev.get(f)}
        if ev.repeat_on == "Weekly" and not weekdays:
            weekdays = {starts_on.weekday()}
        day = max(starts_on.date(), start - duration - datetime.timedelta(days=1))
        while day <= last:
            if ev.repeat_on == "Daily" or day.weekday() in weekdays:
                s = datetime.datetime.combine(day, starts_on.time())
                if s >= starts_on and overlaps(s, s + duration):
                    out.append((s, s + duration))
            day += datetime.timedelta(days=1)
    elif ev.repeat_on in ("Monthly", "Quarterly", "Half Yearly", "Yearly"):
        months = {"Monthly": 1, "Quarterly": 3, "Half Yearly": 6, "Yearly": 12}[ev.repeat_on]
        n = 0
        while True:
            s = starts_on + relativedelta(months=months * n)
            if s.date() > last:
                break
            if overlaps(s, s + duration):
                out.append((s, s + duration))
            n += 1
    return out


def _cal_events(start, end, timetable_event_names, faculty_name):
    """Events that list this faculty as a participant (see
    _faculty_participant_event_names), with repeating events expanded.
    Events that only mirror a Time Table entry for Google sync are skipped —
    the class shows in the Time Table layer."""
    names = _faculty_participant_event_names(faculty_name)
    if not names:
        return []

    events = frappe.get_all(
        "Event",
        filters={"name": ["in", names], "status": "Open"},
        fields=["name", "subject", "description", "starts_on", "ends_on", "all_day", "event_type",
                "repeat_this_event", "repeat_on", "repeat_till", *_WEEKDAY_FIELDS],
        ignore_permissions=True,
    )

    items = []
    for ev in events:
        # The description marker also catches mirrors whose Time Table lost its link
        if ev.name in timetable_event_names or (ev.description or "").startswith("Synced from Time Table:"):
            continue
        all_day = bool(ev.all_day)
        for s, e in _event_occurrences(ev, start, end):
            items.append({
                "id": f"event::{ev.name}::{s.date()}",
                "layer": "event",
                "title": ev.subject or "Event",
                "start_date": str(s.date()),
                "end_date": str(e.date()),
                "start_time": "" if all_day else s.strftime("%H:%M"),
                "end_time": "" if all_day else e.strftime("%H:%M"),
                "all_day": all_day,
                "subtitle": ev.event_type or "",
                "description": frappe.utils.strip_html(ev.description or "")[:300],
            })
    return items


def _cal_institutional(start, end):
    rows = frappe.get_all(
        "Institutional Calendar",
        filters=[["start_date", "<=", end], ["status", "!=", "Inactive"]],
        or_filters=[["end_date", ">=", start], ["start_date", ">=", start]],
        fields=["name", "name1", "entry_type", "status", "start_date", "end_date",
                "academic_year", "description"],
        order_by="start_date asc",
        ignore_permissions=True,
    )
    rows = [r for r in rows
            if r.status != "Inactive" and frappe.utils.getdate(r.end_date or r.start_date) >= start]
    off_days = {}
    weekly_off = [r.name for r in rows if r.entry_type == "Weekly Off"]
    if weekly_off:
        for d in frappe.get_all(
            "Institutional Calendar Weekly Off Day",
            filters={"parent": ["in", weekly_off], "parenttype": "Institutional Calendar"},
            fields=["parent", "day"],
            ignore_permissions=True,
        ):
            off_days.setdefault(d.parent, set()).add(d.day)

    items = []
    for r in rows:
        r_start = frappe.utils.getdate(r.start_date)
        r_end = frappe.utils.getdate(r.end_date or r.start_date)
        base = {
            "layer": "institutional",
            "title": r.name1 or r.name,
            "start_time": "",
            "end_time": "",
            "all_day": True,
            "subtitle": " · ".join(filter(None, [r.entry_type, r.academic_year])),
            "entry_type": r.entry_type or "",
            "is_holiday": r.entry_type in _HOLIDAY_ENTRY_TYPES,
            "description": frappe.utils.strip_html(r.description or "")[:300],
        }
        if r.entry_type == "Weekly Off" and off_days.get(r.name):
            # One entry per matching weekday inside the visible window
            day = max(r_start, start)
            while day <= min(r_end, end):
                if day.strftime("%A") in off_days[r.name]:
                    items.append({**base, "id": f"inst::{r.name}::{day}",
                                  "start_date": str(day), "end_date": str(day)})
                day = frappe.utils.add_days(day, 1)
        else:
            items.append({**base, "id": f"inst::{r.name}",
                          "start_date": str(r_start), "end_date": str(max(r_end, r_start))})
    return items


def _cal_timetable(faculty_name, start, end, today):
    base_filters = [["schedule_date", "between", [start, end]], ["docstatus", "<", 2]]
    fields = ["name", "title", "course", "class_name", "section", "based_on",
              "schedule_date", "from_time", "to_time", "venue", "linked_google_event"]

    rows = {r.name: r for r in frappe.get_all(
        "Time Table", filters=base_filters + [["instructor", "=", faculty_name]],
        fields=fields, limit_page_length=0, ignore_permissions=True,
    )}
    co_names = _get_faculty_class_names(faculty_name, active_only=False)
    if co_names:
        for r in frappe.get_all(
            "Time Table", filters=base_filters + [["class_name", "in", co_names]],
            fields=fields, limit_page_length=0, ignore_permissions=True,
        ):
            rows.setdefault(r.name, r)
    if not rows:
        return [], set()

    co_titles = {}
    class_names = list({r.class_name for r in rows.values() if r.class_name})
    if class_names:
        co_titles = dict(frappe.get_all(
            "Classes", filters={"name": ["in", class_names]},
            fields=["name", "course_name"], as_list=True, ignore_permissions=True,
        ))

    sessions = {}
    for s in frappe.get_all(
        "Attendance Session",
        filters={"class_schedule": ["in", list(rows)]},
        fields=["name", "class_schedule", "attendance_marked", "session_status", "session_type"],
        ignore_permissions=True,
    ):
        sessions[s.class_schedule] = s

    items = []
    for r in rows.values():
        sess = sessions.get(r.name)
        date = frappe.utils.getdate(r.schedule_date)
        # Same status rules as the attendance page's sessions list
        if sess and sess.session_status == "Cancelled":
            status = "Cancelled"
        elif sess and sess.attendance_marked:
            status = "Marked"
        elif date > today:
            status = "Upcoming"
        elif date == today:
            status = "Active"
        else:
            status = "Pending"
        is_oh = (sess.session_type == "Office Hour") if sess else r.based_on == "Office Hours"
        items.append({
            "id": f"tt::{r.name}",
            "layer": "timetable",
            "title": co_titles.get(r.class_name) or r.title or r.course or "Class",
            "start_date": str(date),
            "end_date": str(date),
            "start_time": _hhmm(r.from_time),
            "end_time": _hhmm(r.to_time),
            "all_day": not r.from_time,
            "subtitle": " · ".join(filter(None, ["OH" if is_oh else "Class", r.section])),
            "venue": r.venue or "",
            "status": status,
            # Opens this session in the attendance page's Student Attendance Tool
            "session": sess.name if sess else "",
            "kind": "oh" if is_oh else "class",
        })
    linked_events = {r.linked_google_event for r in rows.values() if r.linked_google_event}
    return items, linked_events


@frappe.whitelist(methods=["GET"])
def get_faculty_calendar(start: str, end: str) -> dict:
    """Calendar items for the dashboard between `start` and `end` (inclusive):
    Events, Institutional Calendar entries and the faculty's Time Table classes."""
    faculty_name = require_faculty()

    start, end = frappe.utils.getdate(start), frappe.utils.getdate(end)
    if end < start:
        start, end = end, start
    if frappe.utils.date_diff(end, start) > _CAL_MAX_DAYS:
        end = frappe.utils.getdate(frappe.utils.add_days(start, _CAL_MAX_DAYS))

    today = frappe.utils.getdate()
    items, errors = [], []

    linked_events = set()
    try:
        tt_items, linked_events = _cal_timetable(faculty_name, start, end, today)
        items += tt_items
    except Exception:
        errors.append("timetable")
        frappe.log_error(frappe.get_traceback(), "Faculty Calendar – Time Table")
    try:
        items += _cal_institutional(start, end)
    except Exception:
        errors.append("institutional")
        frappe.log_error(frappe.get_traceback(), "Faculty Calendar – Institutional Calendar")
    try:
        items += _cal_events(start, end, linked_events, faculty_name)
    except Exception:
        errors.append("event")
        frappe.log_error(frappe.get_traceback(), "Faculty Calendar – Event")

    items.sort(key=lambda i: (i["start_date"], not i["all_day"], i["start_time"]))
    return {"start": str(start), "end": str(end), "today": str(today), "items": items, "errors": errors}


@frappe.whitelist(methods=["GET"])
def drilldown_weekly_hours() -> dict:
    """Drill-down: this week's teaching sessions with duration."""
    faculty_name = require_faculty()

    co_names = _get_faculty_class_names(faculty_name)
    today = frappe.utils.today()
    week_start = frappe.utils.get_first_day_of_week(today)

    if not co_names:
        return {"title": "This Week's Teaching Hours", "columns": [], "rows": [], "count": 0}

    raw = frappe.get_all(
        "Attendance Session",
        filters=[
            ["class_name", "in", co_names],
            ["session_date", ">=", week_start],
            ["session_date", "<=", today],
        ],
        fields=["name", "class_name", "session_date",
                "session_start_time", "session_end_time",
                "room", "total_students", "present_count", "attendance_percentage"],
        order_by="session_date asc, session_start_time asc",
        ignore_permissions=True,
    )

    co_map = _class_label_map(co_names)

    from slcm.utils.faculty_portal import fmt_time

    rows = []
    for s in raw:
        duration_hrs = 0.0
        if s.session_start_time and s.session_end_time:
            secs = frappe.utils.time_diff_in_seconds(s.session_end_time, s.session_start_time)
            if secs > 0:
                duration_hrs = round(secs / 3600, 2)
        rows.append({
            "course_name": co_map.get(s.class_name, s.class_name),
            "date": frappe.utils.formatdate(s.session_date, "dd MMM yyyy"),
            "start_time": fmt_time(s.session_start_time),
            "end_time": fmt_time(s.session_end_time),
            "duration_hrs": duration_hrs,
            "venue": s.room or "—",
            "students": s.total_students or 0,
            "present": s.present_count or 0,
            "attendance_pct": round(float(s.attendance_percentage or 0), 1),
        })

    return {
        "title": "This Week's Teaching Sessions",
        "columns": [
            {"key": "course_name",    "label": "Course",       "type": "text"},
            {"key": "date",           "label": "Date",         "type": "text"},
            {"key": "start_time",     "label": "Start",        "type": "text"},
            {"key": "end_time",       "label": "End",          "type": "text"},
            {"key": "duration_hrs",   "label": "Duration (h)", "type": "number"},
            {"key": "venue",          "label": "Venue",        "type": "text"},
            {"key": "students",       "label": "Students",     "type": "number"},
            {"key": "present",        "label": "Present",      "type": "number"},
            {"key": "attendance_pct", "label": "Att. %",       "type": "percent"},
        ],
        "rows": rows,
        "count": len(rows),
    }
