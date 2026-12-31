# Copyright (c) 2026, Nishanth and contributors
# For license information, please see license.txt

"""Faculty Portal Grades page (/faculty-portal/marks, frontend/src/faculty_portal/pages/Grades.vue).

A faculty version of the desk Course Results page, limited to:
  * courses the faculty teaches in a term (Classes.faculty),
  * the Enrolled students of the faculty's Classes of that course + term,
  * what Access Result Settings allows for the exam plan + course
    (view / edit access and deadlines, the course lock, masking, grade
    override, auto-generate, grade report, visible exam types),
  * the student's marks status (Submitted / Locked rows are read-only).

Marks are stored and graded by the desk module's own functions
(write_marks_entry, write_improvement_marks, _recalculate_student_marks), so
both pages calculate identically.

Access: every method goes through slcm.faculty_portal.access (Faculty Portal role + linked Faculty
record); writes are POST only and refused in an administrator's read-only preview and when Faculty
Portal Settings > Enable Marks Entry is off. Submitted marks go back to Draft only when
"Allow Marks Edit After Submission" is on (Locked rows never). Writes don't commit themselves:
Frappe commits a successful POST, so an upload is saved all or nothing.
"""

import base64
import io
import json

import frappe
from frappe import _
from frappe.utils import cint, escape_html, flt

from slcm.faculty_portal.access import PREVIEW_READ_ONLY, require_faculty, require_write
from slcm.slcm.page.examination_result.examination_result import (
	_get_marks_columns,
	_get_reexam_columns,
	compute_student_result,
	store_marks_entry,
	write_improvement_marks,
)
from slcm.slcm.utils.result_access import (
	PAID_STATUSES,
	STATUS_DRAFT,
	STATUS_LOCKED,
	STATUS_SUBMITTED,
	apply_grade_marks,
	assert_course_editable,
	assert_student_editable,
	edit_block_reason,
	get_access,
	get_max_marks,
	get_valid_grades,
	grade_markers,
	parse_marks,
	validate_grade,
	view_block_reason,
)
from slcm.faculty_portal.identity import is_admin_preview

# ---------------------------------------------------------------------------
# Context: course + term + exam plan + access, all checked
# ---------------------------------------------------------------------------

def _require_faculty():
	"""Signed-in faculty member with the Faculty Portal role (slcm.faculty_portal.access), and the
	Grades page switched on (Faculty Portal Settings > Navigation Menus > Grades)."""
	faculty = require_faculty()
	if not portal_settings()["menu_grades"]:
		frappe.throw(_(GRADES_OFF), frappe.PermissionError)
	return faculty


# Faculty Portal Settings switches for the Grades page (defaults = the DocType's)
_SETTING_DEFAULTS = {
	"menu_grades": 1,
	"enable_marks_entry": 1,
	"enable_grade_remarks": 1,
	"show_class_grade_statistics": 1,
	"allow_marks_edit_after_submission": 0,
}


def portal_settings():
	saved = frappe.db.get_singles_dict("Faculty Portal Settings")
	return {k: cint(saved.get(k) if saved.get(k) is not None else d) for k, d in _SETTING_DEFAULTS.items()}


MARKS_ENTRY_OFF = "Marks entry is turned off in the Faculty Portal."
GRADES_OFF = "The Grades page is turned off in the Faculty Portal."


def _portal_edit_block():
	"""Why the portal itself doesn't allow saving (admin preview, Enable Marks Entry off), or None."""
	if is_admin_preview():
		return _(PREVIEW_READ_ONLY)
	if not portal_settings()["enable_marks_entry"]:
		return _(MARKS_ENTRY_OFF)
	return None


def get_faculty_courses(faculty):
	"""(course, academic_term) pairs this faculty teaches (Classes.faculty),
	for the course selector — one row per course in a term across the
	faculty's sections. `classes` lists the faculty's Classes for it."""
	from slcm.slcm.doctype.classes.class_faculty import faculty_class_names

	classes = frappe.get_all(
		"Classes",
		filters={"name": ["in", faculty_class_names(faculty) or [""]]},
		fields=["name", "course", "course_name", "programme", "academic_term", "academic_year"],
		order_by="academic_year desc, course_name asc",
		ignore_permissions=True,
	)
	programmes = {
		p.name: p.program_name or p.name
		for p in frappe.get_all(
			"Programme",
			filters={"name": ["in", list({c.programme for c in classes if c.programme})]},
			fields=["name", "program_name"],
			ignore_permissions=True,
		)
	} if classes else {}
	out = {}
	for c in classes:
		key = (c.course, c.academic_term)
		row = out.get(key)
		if not row:
			row = out[key] = frappe._dict(
				course=c.course,
				course_name=c.course_name or c.course,
				academic_term=c.academic_term,
				academic_year=c.academic_year,
				programme=c.programme or "",
				programme_name=programmes.get(c.programme) or c.programme or "",
				classes=[],
				programmes=[],
			)
		row.classes.append(c.name)
		if c.programme and c.programme not in row.programmes:
			row.programmes.append(c.programme)
	return list(out.values())


def _exam_plans_for(course, academic_term):
	"""Exam plans with a Course Schema Assignment for this course in the
	term the faculty teaches it (plans of other terms belong to other
	classes). Active before Inactive, newest first; one row per plan."""
	rows = frappe.db.sql(
		"""
		SELECT csa.exam_plan, csa.evaluation_schema, csa.grade_schema,
		       ep.exam_name, ep.status AS plan_status, ep.term
		FROM `tabCourse Schema Assignment` csa
		JOIN `tabExam Plan` ep ON ep.name = csa.exam_plan
		WHERE csa.course = %(course)s
		  AND ep.term = %(term)s
		ORDER BY FIELD(ep.status, 'Active', 'Inactive') ASC, ep.creation DESC
		""",
		{"course": course, "term": academic_term or ""},
		as_dict=True,
	)
	seen, out = set(), []
	for r in rows:
		if r.exam_plan not in seen:
			seen.add(r.exam_plan)
			out.append(r)
	return out


def _context(course, academic_term, exam_plan=None):
	"""Everything an endpoint needs, after checking the logged-in faculty
	teaches a Class of this course in this term. Throws PermissionError
	otherwise."""
	faculty = _require_faculty()
	co = next(
		(c for c in get_faculty_courses(faculty) if c.course == course and c.academic_term == academic_term),
		None,
	)
	if not co:
		frappe.throw(_("You are not assigned to a class of this course in this term."), frappe.PermissionError)

	plans = _exam_plans_for(co.course, co.academic_term)
	plan = None
	if exam_plan:
		plan = next((p for p in plans if p.exam_plan == exam_plan), None)
		if not plan:
			frappe.throw(_("Exam plan {0} is not set up for this course.").format(escape_html(exam_plan)))
	elif plans:
		plan = plans[0]

	ctx = frappe._dict(
		faculty=faculty,
		teaching=co,
		course=co.course,
		academic_term=co.academic_term,
		plans=plans,
		plan=plan,
		exam_plan=plan.exam_plan if plan else None,
		evaluation_schema=plan.evaluation_schema if plan else None,
		grade_schema=plan.grade_schema if plan else None,
	)
	ctx.access = get_access(ctx.exam_plan, ctx.course)
	return ctx


def _require_plan(ctx):
	if not ctx.exam_plan:
		frappe.throw(_("No exam plan is set up for this course yet. Please contact the examination office."))


def _require_view(ctx):
	_require_plan(ctx)
	reason = view_block_reason(ctx.access)
	if reason:
		frappe.throw(reason, frappe.PermissionError)


def _require_edit(ctx):
	_require_view(ctx)
	require_write()
	if not portal_settings()["enable_marks_entry"]:
		frappe.throw(_(MARKS_ENTRY_OFF), frappe.PermissionError)
	assert_course_editable(ctx.exam_plan, ctx.course, for_faculty=True, access=ctx.access)


def _recalc(scm_name, ctx):
	"""_recalculate_student_marks without its commit: Frappe commits the POST request once, so a
	failed upload or bulk save leaves nothing half-saved."""
	scm = frappe.db.get_value(
		"Student Course Marks", scm_name, ["attendance_status", "total_marks", "improvement_marks"], as_dict=True
	) or frappe._dict()
	entries = frappe.db.sql(
		"""
		SELECT component, assessment_type, marks, moderated_marks, revaluation_marks
		FROM `tabStudent Marks Entry` WHERE parent = %(scm)s
		""",
		{"scm": scm_name},
		as_dict=True,
	)
	values, result = compute_student_result(
		ctx.course, ctx.exam_plan, entries,
		attendance_status=scm.attendance_status,
		improvement_marks=scm.improvement_marks,
		stored_total=scm.total_marks,
	)
	if values:
		frappe.db.set_value("Student Course Marks", scm_name, values)
	return result


def course_max_total(evaluation_schema):
	"""Highest total the course can have: Σ effective marks (maximum marks when no effective marks
	are set), as compute_student_result weighs them. Improvement marks may not exceed it."""
	if not evaluation_schema:
		return None
	rows = frappe.db.sql(
		"SELECT maximum_marks, effective_marks FROM `tabSchema Assessment Config` WHERE parent = %s",
		evaluation_schema,
		as_dict=True,
	)
	total = 0.0
	for r in rows:
		mx, eff = flt(r.maximum_marks), flt(r.effective_marks)
		total += eff if mx > 0 and eff > 0 else mx
	return round(total, 2) or None


def _enrolled_students(ctx):
	"""Enrolled students of the faculty's Classes of this course in this term."""
	return frappe.db.sql_list(
		"""
		SELECT DISTINCT se.student
		FROM `tabClass Enrolled Student` ces
		JOIN `tabStudent Enrollment` se ON se.name = ces.student_enrollment
		WHERE ces.parenttype = 'Classes'
		  AND ces.parent IN %(classes)s
		  AND ces.status = 'Enrolled'
		  AND se.docstatus < 2 AND IFNULL(se.student, '') != ''
		""",
		{"classes": tuple(ctx.teaching.classes) or ("__none__",)},
	)


def _scm(ctx, student, create=False):
	"""The student's Student Course Marks for this course + exam plan;
	created on first save (faculty never need a manual sync)."""
	name = frappe.db.get_value(
		"Student Course Marks",
		{"course": ctx.course, "exam_plan": ctx.exam_plan, "student": student},
		"name",
	)
	if name or not create:
		return name
	doc = frappe.new_doc("Student Course Marks")
	doc.course = ctx.course
	doc.academic_term = ctx.academic_term
	doc.exam_plan = ctx.exam_plan
	doc.student = student
	doc.evaluation_schema = ctx.evaluation_schema or ""
	doc.status = STATUS_DRAFT
	doc.consider_for_sgpa = 1
	doc.insert(ignore_permissions=True)
	return doc.name


def _visible_columns(ctx):
	"""Regular assessment columns, limited to the exam types Access Result
	Settings makes visible (all, when none are set)."""
	if not ctx.evaluation_schema:
		return []
	cols = _get_marks_columns(ctx.evaluation_schema)
	visible = set(ctx.access.visible_exams or [])
	if visible:
		cols = [c for c in cols if c.assessment_type in visible]
	return cols


def _column_key(col):
	return f"{col.get('component') or ''}|{col.get('assessment_type') or ''}"


def _is_project(col):
	return (col.get("type_name") or col.get("label") or "").lower() == "project"


def _student_rows(students, masked):
	"""Display info per student, masked when Access Result Settings says so."""
	info = {
		s.name: s
		for s in frappe.get_all(
			"Student Master",
			filters={"name": ["in", students]},
			fields=["name", "first_name", "last_name", "registration_id", "passport_size_photo"],
			ignore_permissions=True,
		)
	} if students else {}
	ordered = sorted(students, key=lambda s: (info.get(s) or frappe._dict()).get("registration_id") or s)
	rows = []
	for idx, sid in enumerate(ordered, start=1):
		s = info.get(sid) or frappe._dict()
		if masked:
			rows.append({"student": sid, "student_name": f"Student {idx}", "reg_id": "—", "photo": ""})
		else:
			rows.append({
				"student": sid,
				"student_name": " ".join(filter(None, [s.get("first_name"), s.get("last_name")])) or sid,
				"reg_id": s.get("registration_id") or sid,
				"photo": s.get("passport_size_photo") or "",
			})
	return rows


def _marks_by_student(ctx, students):
	"""{student: {scm, status, total, grade, ..., entries: {comp|atype: {marks, revaluation_marks}}}}"""
	if not students or not ctx.exam_plan:
		return {}
	rows = frappe.db.sql(
		"""
		SELECT name, student, status, total_marks, grade, updated_final_marks, updated_grade,
		       re_exam_grade, improvement_marks, improvement_grade, improvement_applied,
		       attendance_status, remark
		FROM `tabStudent Course Marks`
		WHERE course = %(course)s AND exam_plan = %(plan)s AND student IN %(students)s
		""",
		{"course": ctx.course, "plan": ctx.exam_plan, "students": tuple(students)},
		as_dict=True,
	)
	out = {r.student: r for r in rows}
	markers = grade_markers(ctx.course, ctx.exam_plan, students)
	mfa = dict(frappe.get_all("Student Course Marks", filters={"name": ["in", [r.name for r in rows] or [""]]}, fields=["name", "mfa"], as_list=True))
	for r in rows:
		r.entries = {}
		r.mfa = mfa.get(r.name)
		apply_grade_marks(r, markers.get(r.student, ""))
		r.status = r.status or STATUS_DRAFT
	if rows:
		for e in frappe.db.sql(
			"""
			SELECT parent, component, assessment_type, marks, revaluation_marks
			FROM `tabStudent Marks Entry`
			WHERE parent IN %(names)s
			""",
			{"names": tuple(r.name for r in rows)},
			as_dict=True,
		):
			owner = next((r for r in rows if r.name == e.parent), None)
			if owner is not None:
				owner.entries[f"{e.component or ''}|{e.assessment_type or ''}"] = {
					"marks": e.marks, "revaluation_marks": e.revaluation_marks,
				}
	return out


def _failed_grades(grade_schema):
	if not grade_schema:
		return set()
	return set(frappe.db.sql_list(
		"SELECT grade FROM `tabGrading Schema Component` WHERE parent = %s AND failed = 1",
		grade_schema,
	))


def _stats(marks, students, failed):
	graded = passed = failed_n = 0
	dist = {}
	totals = []
	for sid in students:
		m = marks.get(sid)
		grade = (m.grade or "").strip() if m and m.entries else ""
		if grade:
			graded += 1
			dist[grade] = dist.get(grade, 0) + 1
			if grade in failed:
				failed_n += 1
			else:
				passed += 1
		if m and m.total_marks is not None and m.entries:
			totals.append(flt(m.total_marks))
	submitted = sum(1 for sid in students if marks.get(sid) and marks[sid].status == STATUS_SUBMITTED)
	return {
		"total": len(students),
		"graded": graded,
		"not_graded": len(students) - graded,
		"passed": passed,
		"failed": failed_n,
		"submitted": submitted,
		"avg_marks": round(sum(totals) / len(totals), 2) if totals else None,
		"grade_dist": [{"grade": g, "count": c} for g, c in sorted(dist.items(), key=lambda x: -x[1])],
	}


# ---------------------------------------------------------------------------
# Grade sheet (main tab)
# ---------------------------------------------------------------------------

@frappe.whitelist(methods=["GET"])
def get_courses() -> list:
	"""Courses (one per course + term) the faculty member teaches, for the course selector."""
	faculty = _require_faculty()
	return [
		{
			"key": f"{c.course}::{c.academic_term or ''}",
			"course": c.course,
			"course_name": c.course_name,
			"academic_term": c.academic_term or "",
			"academic_year": c.academic_year or "",
			"programme_name": c.programme_name,
		}
		for c in get_faculty_courses(faculty)
	]


@frappe.whitelist(methods=["GET"])
def get_grade_sheet(course: str, academic_term: str, exam_plan: str | None = None) -> dict:
	ctx = _context(course, academic_term, exam_plan)
	access = ctx.access
	fps = portal_settings()
	info = {
		"course": ctx.course,
		"academic_term": ctx.academic_term,
		"course_name": ctx.teaching.course_name or ctx.course,
		"term": ctx.academic_term or "",
		"academic_year": ctx.teaching.academic_year or "",
		"exam_plans": [
			{"name": p.exam_plan, "label": p.exam_name or p.exam_plan, "status": p.plan_status}
			for p in ctx.plans
		],
		"exam_plan": ctx.exam_plan,
		"evaluation_schema": ctx.evaluation_schema or "",
		"grade_schema": ctx.grade_schema or "",
		"view_block": view_block_reason(access) if ctx.exam_plan else None,
		"edit_block": (_portal_edit_block() or edit_block_reason(access, for_faculty=True)) if ctx.exam_plan else None,
		"edit_deadline": frappe.utils.format_datetime(access.edit_deadline, "dd MMM yyyy, hh:mm a") if access.edit_deadline else "",
		"masked": bool(access.mask_student_info),
		"can_override_grade": bool(access.edit_grade_access),
		"can_auto_generate": bool(access.auto_generate_grade_access),
		"can_grade_report": bool(access.generate_grade_report) and bool(fps["show_class_grade_statistics"]),
		"remarks_enabled": bool(fps["enable_grade_remarks"]),
		"can_reopen": bool(fps["allow_marks_edit_after_submission"]),
		"max_total": course_max_total(ctx.evaluation_schema),
		"visible_exams": access.visible_exams,
		"grades": sorted(get_valid_grades(ctx.grade_schema)),
		"failed_grades": sorted(_failed_grades(ctx.grade_schema)),
	}
	if not ctx.exam_plan or info["view_block"]:
		return {"info": info, "columns": [], "students": [], "stats": None}

	columns = [
		{
			"key": _column_key(c),
			"component": c.component,
			"assessment_type": c.assessment_type,
			"label": c.label or c.component_name or c.component,
			"type_name": c.type_name or "",
			"max_marks": flt(c.maximum_marks),
			"is_project": _is_project(c),
		}
		for c in _visible_columns(ctx)
	]

	students = _enrolled_students(ctx)
	marks = _marks_by_student(ctx, students)
	rows = []
	for r in _student_rows(students, info["masked"]):
		m = marks.get(r["student"])
		r.update({
			"status": m.status if m else STATUS_DRAFT,
			# No marks entered yet → not graded (the recalculation would say 0 / F)
			"total": m.total_marks if m and m.entries else None,
			"grade": (m.grade or "") if m and m.entries else "",
			"updated_final_marks": m.updated_final_marks if m else None,
			"updated_grade": (m.updated_grade or "") if m else "",
			"attendance_status": (m.attendance_status or "") if m else "",
			"remark": (m.remark or "") if m else "",
			"arrear_marker": m.arrear_marker if m else "",
			"improved": bool(m.improved) if m else False,
			"entries": m.entries if m else {},
		})
		rows.append(r)

	stats = _stats(marks, students, set(info["failed_grades"])) if info["can_grade_report"] else None
	return {"info": info, "columns": columns, "students": rows, "stats": stats}


REMARKS_OFF = "Grade remarks are turned off in the Faculty Portal."


@frappe.whitelist(methods=["POST"])
def auto_generate_grades(course: str, academic_term: str, exam_plan: str) -> dict:
	"""Recalculate total + grade for every Draft student of the course —
	only when Access Result Settings has Auto Generate Grade Access."""
	ctx = _context(course, academic_term, exam_plan)
	_require_edit(ctx)
	if not ctx.access.auto_generate_grade_access:
		frappe.throw(_("Auto grade generation is not enabled for this course."), frappe.PermissionError)
	students = _enrolled_students(ctx)
	done = 0
	for row in frappe.get_all(
		"Student Course Marks",
		filters={"course": ctx.course, "exam_plan": ctx.exam_plan, "student": ["in", students or ["__none__"]]},
		fields=["name", "status"],
		ignore_permissions=True,
	):
		if (row.status or STATUS_DRAFT) != STATUS_DRAFT:
			continue
		_recalc(row.name, ctx)
		done += 1
	return {"updated": done}


@frappe.whitelist(methods=["POST"])
def set_status(course: str, academic_term: str, exam_plan: str, status: str, students: str | list) -> dict:
	"""Mark as Submitted / Mark as Draft for the faculty's own students.
	Locked rows belong to the examination office and are skipped. Submitted marks go back to Draft
	only when Faculty Portal Settings > Allow Marks Edit After Submission is on; otherwise the
	examination office reopens them."""
	ctx = _context(course, academic_term, exam_plan)
	_require_edit(ctx)
	if status not in (STATUS_SUBMITTED, STATUS_DRAFT):
		frappe.throw(_("Faculty can only set Submitted or Draft."))
	if status == STATUS_DRAFT and not portal_settings()["allow_marks_edit_after_submission"]:
		frappe.throw(
			_("Submitted marks can't be reopened from the portal. Please ask the examination office to set them back to Draft."),
			frappe.PermissionError,
		)
	if isinstance(students, str):
		students = json.loads(students or "[]")
	enrolled = set(_enrolled_students(ctx))
	students = [s for s in (students or []) if s in enrolled]
	if not students:
		frappe.throw(_("Select at least one student."))

	updated = skipped = 0
	for sid in students:
		scm = _scm(ctx, sid, create=True)
		current = frappe.db.get_value("Student Course Marks", scm, "status") or STATUS_DRAFT
		if current == STATUS_LOCKED:
			skipped += 1
			continue
		if current != status:
			frappe.db.set_value("Student Course Marks", scm, "status", status)
			updated += 1
	return {"updated": updated, "skipped_locked": skipped, "status": status}


# ---------------------------------------------------------------------------
# Excel template / import
# ---------------------------------------------------------------------------

def _template_columns(ctx):
	"""[(header, key, field, max)] — Project components get Marks + Deduction."""
	out = []
	for c in _visible_columns(ctx):
		label = c.label or c.component_name or c.component
		key = _column_key(c)
		mx = flt(c.maximum_marks)
		if _is_project(c):
			out.append((f"{label} - Marks (Max: {mx:g})", key, "marks", mx))
			out.append((f"{label} - Deduction (Max: {mx:g})", key, "revaluation_marks", mx))
		else:
			out.append((f"{label} (Max: {mx:g})", key, "marks", mx))
	return out


@frappe.whitelist(methods=["GET"])
def download_template(course: str, academic_term: str, exam_plan: str):
	"""Excel template for the course: one row per enrolled student with
	their current marks. Column A (hidden) is the row key used on import."""
	import openpyxl
	from openpyxl.styles import Alignment, Font, PatternFill

	ctx = _context(course, academic_term, exam_plan)
	_require_view(ctx)
	cols = _template_columns(ctx)
	with_grade = bool(ctx.access.edit_grade_access)

	students = _enrolled_students(ctx)
	marks = _marks_by_student(ctx, students)
	rows = _student_rows(students, bool(ctx.access.mask_student_info))

	wb = openpyxl.Workbook()
	ws = wb.active
	ws.title = "Marks"
	# The grade column starts blank: only a grade typed in is an override. A
	# pre-filled current grade would re-apply a stale grade over the one
	# recalculated from the uploaded marks.
	headers = ["Key", "Registration ID", "Student Name"] + [c[0] for c in cols] + (["Grade Override (optional)"] if with_grade else [])
	# Row 2 carries machine keys for each column (hidden) so renamed headers
	# can't silently map marks to the wrong component.
	keys = ["key", "reg", "name"] + [f"{c[1]}#{c[2]}" for c in cols] + (["grade"] if with_grade else [])
	for i, h in enumerate(headers, start=1):
		cell = ws.cell(row=1, column=i, value=h)
		cell.font = Font(bold=True, color="FFFFFF")
		cell.fill = PatternFill("solid", fgColor="920C24")
		cell.alignment = Alignment(horizontal="center", wrap_text=True)
		ws.cell(row=2, column=i, value=keys[i - 1])
	ws.row_dimensions[2].hidden = True
	ws.column_dimensions["A"].hidden = True
	ws.column_dimensions["B"].width = 18
	ws.column_dimensions["C"].width = 30
	for i in range(4, len(headers) + 1):
		ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = 18
	ws.freeze_panes = "D3"

	for r_idx, r in enumerate(rows, start=3):
		m = marks.get(r["student"])
		ws.cell(row=r_idx, column=1, value=r["student"])
		ws.cell(row=r_idx, column=2, value=r["reg_id"])
		ws.cell(row=r_idx, column=3, value=r["student_name"])
		for c_idx, (_h, key, field, _mx) in enumerate(cols, start=4):
			val = ((m.entries.get(key) or {}).get(field)) if m else None
			ws.cell(row=r_idx, column=c_idx, value=val)

	buf = io.BytesIO()
	wb.save(buf)
	frappe.response.filename = f"marks_{ctx.course}_{ctx.academic_term}_{ctx.exam_plan}.xlsx".replace(" ", "_")
	frappe.response.filecontent = buf.getvalue()
	frappe.response.type = "binary"


@frappe.whitelist(methods=["POST"])
def import_marks(course: str, academic_term: str, exam_plan: str, filedata: str, filename: str = "", apply: int = 0) -> dict:
	"""Validate an uploaded template (base64) and, with apply=1, save it.

	Checks: file type and template format, every student is enrolled in the
	faculty's classes and not Submitted/Locked, marks are numbers within 0..max,
	grades are in the grading schema. Nothing is saved unless every row is
	valid. Returns {ok, errors: [{row, student, column, message}], summary}."""
	ctx = _context(course, academic_term, exam_plan)
	_require_edit(ctx)
	if not (filename or "").lower().endswith(".xlsx"):
		frappe.throw(_("Please upload the .xlsx template downloaded from this page."))

	import openpyxl

	try:
		raw = base64.b64decode((filedata or "").split(",")[-1])
		ws = openpyxl.load_workbook(io.BytesIO(raw), data_only=True).active
	except Exception:
		frappe.throw(_("The file could not be read as an Excel (.xlsx) workbook."))

	keys = [str(ws.cell(row=2, column=c).value or "").strip() for c in range(1, ws.max_column + 1)]
	headers = [str(ws.cell(row=1, column=c).value or "").strip() for c in range(1, ws.max_column + 1)]
	if not keys or keys[0] != "key":
		frappe.throw(_("This is not the marks template from this page. Download the template and fill that in."))

	allowed = {f"{k}#{f}": mx for (_h, k, f, mx) in _template_columns(ctx)}
	grade_col = keys.index("grade") if "grade" in keys else None
	if grade_col is not None and not ctx.access.edit_grade_access:
		grade_col = None  # template from before access was removed — ignore grades
	mark_cols = [(i, k) for i, k in enumerate(keys) if "#" in k]
	unknown = [headers[i] or k for i, k in mark_cols if k not in allowed]
	if unknown:
		frappe.throw(_("These columns are not open for entry: {0}").format(", ".join(unknown)))

	enrolled = set(_enrolled_students(ctx))
	statuses = {
		r.student: (r.status or STATUS_DRAFT)
		for r in frappe.get_all(
			"Student Course Marks",
			filters={"course": ctx.course, "exam_plan": ctx.exam_plan},
			fields=["student", "status"],
			ignore_permissions=True,
		)
	}
	reg_to_student = {
		r.registration_id: r.name
		for r in frappe.get_all(
			"Student Master",
			filters={"name": ["in", list(enrolled) or ["__none__"]]},
			fields=["name", "registration_id"],
			ignore_permissions=True,
		) if r.registration_id
	}

	errors, pending, seen = [], {}, set()
	for row_no in range(3, ws.max_row + 1):
		row = [ws.cell(row=row_no, column=c + 1).value for c in range(len(keys))]
		if all(v is None or str(v).strip() == "" for v in row):
			continue
		sid = str(row[0] or "").strip()
		reg = str(row[1] or "").strip()
		who = reg if reg and reg != "—" else (row[2] or sid)
		if sid not in enrolled:
			sid = reg_to_student.get(reg, sid)
		if sid not in enrolled:
			errors.append({"row": row_no, "student": who, "column": "", "message": _("Student is not enrolled in your class.")})
			continue
		if sid in seen:
			errors.append({"row": row_no, "student": who, "column": "", "message": _("Student appears more than once in the file.")})
			continue
		seen.add(sid)
		if statuses.get(sid, STATUS_DRAFT) != STATUS_DRAFT:
			errors.append({"row": row_no, "student": who, "column": "", "message": _("Marks are {0} and can't be changed.").format(statuses[sid])})
			continue

		values = []
		for i, k in mark_cols:
			cell = row[i]
			if cell is None or str(cell).strip() == "":
				continue
			try:
				values.append((k, parse_marks(cell, allowed[k], label=headers[i] or k)))
			except frappe.ValidationError as e:
				errors.append({"row": row_no, "student": who, "column": headers[i], "message": frappe.utils.strip_html(str(e))})
				frappe.clear_messages()
		grade = None
		if grade_col is not None and row[grade_col] not in (None, ""):
			try:
				grade = validate_grade(str(row[grade_col]), ctx.grade_schema)
			except frappe.ValidationError as e:
				errors.append({"row": row_no, "student": who, "column": "Grade", "message": frappe.utils.strip_html(str(e))})
				frappe.clear_messages()
		if values or grade:
			pending[sid] = (values, grade)

	summary = {"students": len(pending), "values": sum(len(v[0]) for v in pending.values())}
	if errors or not cint(apply):
		return {"ok": not errors, "errors": errors, "summary": summary, "applied": False}

	for sid, (values, grade) in pending.items():
		scm = _scm(ctx, sid, create=True)
		for k, val in values:
			comp_atype, field = k.split("#")
			component, assessment_type = comp_atype.split("|")
			store_marks_entry(scm, component, assessment_type, field, val)
		_recalc(scm, ctx)
		if grade:
			frappe.db.set_value("Student Course Marks", scm, "grade", grade)
	# No commit here: Frappe commits the request, so a failure saves nothing
	return {"ok": True, "errors": [], "summary": summary, "applied": True}


# ---------------------------------------------------------------------------
# Re-exam / improvement exam tab
# ---------------------------------------------------------------------------

def _paid_registrations(ctx, doctype):
	"""Paid registrations of this course + exam plan for students enrolled in
	the faculty's classes of the course. Class enrolment decides which
	section's faculty sees the registration."""
	enrolled = set(_enrolled_students(ctx))
	rows = frappe.get_all(
		doctype,
		filters={
			"course": ctx.course,
			"exam_plan": ctx.exam_plan,
			"status": "Registered",
			"payment_status": ["in", PAID_STATUSES],
		},
		fields=["name", "student"],
		ignore_permissions=True,
	)
	return {r.student: r.name for r in rows if r.student in enrolled}


@frappe.whitelist(methods=["GET"])
def get_reexam_sheet(course: str, academic_term: str, exam_plan: str | None = None) -> dict:
	"""Students with a paid Re Exam / Improvement Exam registration, with
	their previous result next to the new marks inputs."""
	ctx = _context(course, academic_term, exam_plan)
	_require_view(ctx)
	reexam_regs = _paid_registrations(ctx, "Re Exam Registration")
	improvement_regs = _paid_registrations(ctx, "Improvement Exam Registration")
	students = sorted(set(reexam_regs) | set(improvement_regs))

	reexam_cols = [
		{
			"key": _column_key(c),
			"component": c.component,
			"assessment_type": c.assessment_type,
			"label": c.label or c.component_name or c.component,
			"max_marks": flt(c.maximum_marks),
		}
		for c in (_get_reexam_columns(ctx.evaluation_schema) if ctx.evaluation_schema else [])
	]

	marks = _marks_by_student(ctx, students)
	rows = []
	for r in _student_rows(students, bool(ctx.access.mask_student_info)):
		sid = r["student"]
		m = marks.get(sid)
		r.update({
			"reexam": sid in reexam_regs,
			"improvement": sid in improvement_regs,
			"previous_total": m.total_marks if m else None,
			"previous_grade": (m.grade or "") if m else "",
			"re_exam_grade": (m.re_exam_grade or "") if m else "",
			"improvement_marks": m.improvement_marks if m and flt(m.improvement_marks) > 0 else None,
			"improvement_grade": (m.improvement_grade or "") if m else "",
			"updated_final_marks": m.updated_final_marks if m else None,
			"updated_grade": (m.updated_grade or "") if m else "",
			"arrear_marker": m.arrear_marker if m else "",
			"improved": bool(m.improved) if m else False,
			"entries": m.entries if m else {},
		})
		rows.append(r)
	return {
		"columns": reexam_cols,
		"students": rows,
		"edit_block": _portal_edit_block() or edit_block_reason(ctx.access, for_faculty=True),
		"max_total": course_max_total(ctx.evaluation_schema),
	}


def _capped_improvement(ctx, value):
	"""Improvement marks: a number from 0 to the course's maximum total (before, any number was
	taken, so 999 became the final mark and grade)."""
	return parse_marks(value, course_max_total(ctx.evaluation_schema), label=_("Improvement marks"))


# ---------------------------------------------------------------------------
# Bulk save (the Vue page's Save Changes): one request for every edited cell
# ---------------------------------------------------------------------------

# Per student: marks first, then one recalculation, then improvement, grade override and remark
# (an override typed in the same save is applied after the recalculation, not wiped by it).
_KIND_ORDER = {"mark": 0, "deduction": 0, "reexam": 0, "improvement": 1, "grade": 2, "remark": 3}
MAX_CHANGES = 3000


@frappe.whitelist(methods=["POST"])
def save_changes(course: str, academic_term: str, exam_plan: str, changes: str | list) -> dict:
	"""Save edited cells of the Grade Sheet and Re-Exam tabs in one go.

	changes: [{kind, student, component?, assessment_type?, value}], kind one of mark, deduction
	(Project deduction), grade (override), remark, reexam, improvement. Every cell gets the same
	checks as the single-cell endpoints above; a refused cell doesn't stop the others.
	Returns {results: [{ok, error?}] in the order sent, rows: {student: fresh row values}}."""
	ctx = _context(course, academic_term, exam_plan)
	_require_edit(ctx)
	if isinstance(changes, str):
		changes = json.loads(changes or "[]")
	if not isinstance(changes, list) or not changes:
		frappe.throw(_("Nothing to save."))
	if len(changes) > MAX_CHANGES:
		frappe.throw(_("Too many changes in one save. Please save in smaller parts."))

	settings = portal_settings()
	enrolled = set(_enrolled_students(ctx))
	visible = {_column_key(c) for c in _visible_columns(ctx)}
	reexam_keys = {_column_key(c) for c in (_get_reexam_columns(ctx.evaluation_schema) if ctx.evaluation_schema else [])}
	max_marks = get_max_marks(ctx.evaluation_schema)
	regs = {}

	def paid(doctype):
		if doctype not in regs:
			regs[doctype] = _paid_registrations(ctx, doctype)
		return regs[doctype]

	results = [None] * len(changes)
	by_student = {}
	for i, ch in enumerate(changes):
		if not isinstance(ch, dict) or ch.get("kind") not in _KIND_ORDER or not ch.get("student"):
			results[i] = {"ok": False, "error": _("Invalid change.")}
			continue
		by_student.setdefault(ch["student"], []).append(i)

	touched = []
	for student, idxs in by_student.items():
		if student not in enrolled:
			for i in idxs:
				results[i] = {"ok": False, "error": _("This student is not enrolled in your class.")}
			continue
		touched.append(student)
		recalc_needed = False
		recalculated = False
		for i in sorted(idxs, key=lambda i: _KIND_ORDER[changes[i]["kind"]]):
			ch = changes[i]
			kind = ch["kind"]
			if recalc_needed and not recalculated and _KIND_ORDER[kind] > 0:
				_recalc_if_any(ctx, student)
				recalculated = True
			frappe.db.savepoint("fg_cell")
			try:
				if _save_one(ctx, student, ch, settings, visible, reexam_keys, max_marks, paid):
					recalc_needed = True
				results[i] = {"ok": True}
			except Exception as e:
				frappe.db.rollback(save_point="fg_cell")
				results[i] = {"ok": False, "error": frappe.utils.strip_html(str(e)) or _("Not saved.")}
				frappe.clear_messages()
		if recalc_needed and not recalculated:
			_recalc_if_any(ctx, student)

	marks = _marks_by_student(ctx, touched)
	rows = {sid: _row_values(marks.get(sid)) for sid in touched}
	return {"results": results, "rows": rows}


def _recalc_if_any(ctx, student):
	scm = _scm(ctx, student)
	if scm:
		_recalc(scm, ctx)


def _save_one(ctx, student, ch, settings, visible, reexam_keys, max_marks, paid):
	"""Save one cell. Returns True when total/grade need recalculating."""
	kind = ch["kind"]
	value = ch.get("value")
	key = f"{ch.get('component') or ''}|{ch.get('assessment_type') or ''}"

	if kind in ("mark", "deduction"):
		if key not in visible:
			frappe.throw(_("This assessment is not open for entry."))
		scm = _scm(ctx, student, create=True)
		assert_student_editable(scm, for_faculty=True)
		field = "marks" if kind == "mark" else "revaluation_marks"
		fvalue = parse_marks(value, max_marks.get((ch.get("component") or "", ch.get("assessment_type") or "")))
		store_marks_entry(scm, ch.get("component"), ch.get("assessment_type"), field, fvalue)
		return True

	if kind == "reexam":
		if student not in paid("Re Exam Registration"):
			frappe.throw(_("This student has no paid re-exam registration for this course."))
		if key not in reexam_keys:
			frappe.throw(_("This is not a re-exam component of the course."))
		scm = _locked_check(ctx, student)
		fvalue = parse_marks(value, max_marks.get((ch.get("component") or "", ch.get("assessment_type") or "")))
		store_marks_entry(scm, ch.get("component"), ch.get("assessment_type"), "marks", fvalue)
		return True

	if kind == "improvement":
		if student not in paid("Improvement Exam Registration"):
			frappe.throw(_("This student has no paid improvement exam registration for this course."))
		scm = _locked_check(ctx, student)
		_write_improvement(scm, ctx, _capped_improvement(ctx, value))
		return False

	if kind == "grade":
		if not ctx.access.edit_grade_access:
			frappe.throw(_("Grade override is not enabled for this course."))
		scm = _scm(ctx, student, create=True)
		assert_student_editable(scm, for_faculty=True)
		frappe.db.set_value("Student Course Marks", scm, "grade", validate_grade(value, ctx.grade_schema))
		return False

	# remark
	if not settings["enable_grade_remarks"]:
		frappe.throw(_(REMARKS_OFF))
	scm = _scm(ctx, student, create=True)
	assert_student_editable(scm, for_faculty=True)
	frappe.db.set_value("Student Course Marks", scm, "remark", str(value or "").strip()[:500])
	return False


def _locked_check(ctx, student):
	scm = _scm(ctx, student)
	if not scm:
		frappe.throw(_("No previous result exists for this student."))
	if (frappe.db.get_value("Student Course Marks", scm, "status") or "") == STATUS_LOCKED:
		frappe.throw(_("This student's marks are locked."))
	return scm


def _write_improvement(scm, ctx, value):
	"""write_improvement_marks commits; run it with commits held back so a bulk save stays one
	transaction (Frappe commits the request)."""
	commit = frappe.db.commit
	frappe.db.commit = lambda *a, **k: None
	try:
		write_improvement_marks(scm, ctx.course, ctx.exam_plan, value)
	finally:
		frappe.db.commit = commit


def _row_values(m):
	"""The values a sheet row shows, as stored (server-rounded)."""
	if not m:
		return {"status": STATUS_DRAFT, "total": None, "grade": "", "entries": {}}
	return {
		"status": m.status or STATUS_DRAFT,
		"total": m.total_marks if m.entries else None,
		"grade": (m.grade or "") if m.entries else "",
		"previous_total": m.total_marks,
		"previous_grade": m.grade or "",
		"updated_final_marks": m.updated_final_marks,
		"updated_grade": m.updated_grade or "",
		"re_exam_grade": m.re_exam_grade or "",
		"improvement_marks": m.improvement_marks if flt(m.improvement_marks) > 0 else None,
		"improvement_grade": m.improvement_grade or "",
		"attendance_status": m.attendance_status or "",
		"remark": m.remark or "",
		"arrear_marker": m.arrear_marker or "",
		"improved": bool(m.improved),
		"entries": m.entries,
	}
