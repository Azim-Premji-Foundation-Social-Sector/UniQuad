# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Who can see and change which Exam Plan.

Examination Settings > Exam Planner Access:
  restrict_exam_plans_to_team  on: a person works only on the plans whose Team
                               (Exam Plan > team, Exam Plan Member rows) lists them
  exam_plan_admin_roles        roles that see and manage every plan
  exam_plan_team_editors       "Plan team" or "Plan admins only": who may change a team

Each team row has
  access       "Read & write" or "Read only"
  programmes   one Programme per line; empty = every programme of the plan. With
               programmes, the person works only on the courses taught in those
               programmes (Classes of the plan's Academic Term).

This only narrows access. The roles that open the exam pages and the DocPerms
of Exam Plan still apply first. Enforced in:
  - gate(), a before_request hook: every exam page API is checked against the
    plan it names (team, read/write, programmes), whether or not the method
    calls its module's _check_access()
  - the Exam Plan has_permission / permission_query_conditions hooks (desk
    list, form, Link fields, frappe.get_list)
  - scope_plan_filters(), used by the plan pickers of the exam pages, and
    course_scope(), used by the planner's lists
"""

import re

import frappe
from frappe import _
from frappe.utils import cint

# Safety guard: a System Manager always reaches every plan, so a plan whose
# team was emptied can still be found and given a team again.
ALWAYS_ALL_ROLES = frozenset({"System Manager"})
TEAM_EDITORS_ADMINS = "Plan admins only"
READ_WRITE = "Read & write"
READ_ONLY = "Read only"
ACCESS_LEVELS = (READ_WRITE, READ_ONLY)


def _settings():
	s = frappe.get_cached_doc("Examination Settings")
	return frappe._dict(
		restricted=bool(cint(s.get("restrict_exam_plans_to_team"))),
		admin_roles={r.role for r in (s.get("exam_plan_admin_roles") or []) if r.role},
		team_editors=s.get("exam_plan_team_editors") or "Plan team",
	)


def is_restricted() -> bool:
	return _settings().restricted


def is_plan_admin(user: str | None = None) -> bool:
	"""System Manager, Administrator, or one of the roles that see every plan."""
	user = user or frappe.session.user
	if user == "Administrator":
		return True
	roles = set(frappe.get_roles(user))
	return bool(roles & ALWAYS_ALL_ROLES or roles & _settings().admin_roles)


def sees_all_plans(user: str | None = None) -> bool:
	return not is_restricted() or is_plan_admin(user)


def parse_programmes(value) -> list:
	"""Programmes of a team row: one per line (names may contain commas)."""
	if isinstance(value, list | tuple):
		items = value
	else:
		items = (value or "").splitlines()
	return list(dict.fromkeys(p.strip() for p in items if p and str(p).strip()))


def member_row(exam_plan: str, user: str | None = None):
	rows = frappe.get_all(
		"Exam Plan Member",
		filters={"parenttype": "Exam Plan", "parentfield": "team", "parent": exam_plan, "user": user or frappe.session.user},
		fields=["user", "access", "programmes"],
		order_by="idx asc",
		limit=1,
	)
	return rows[0] if rows else None


def is_member(exam_plan: str, user: str | None = None) -> bool:
	return bool(member_row(exam_plan, user))


def programme_courses(exam_plan: str, programmes: list) -> set:
	"""Courses taught in these programmes in the plan's Academic Term."""
	term = frappe.db.get_value("Exam Plan", exam_plan, "term")
	if not term or not programmes:
		return set()
	return set(frappe.get_all(
		"Classes", filters={"academic_term": term, "programme": ["in", programmes]}, pluck="course", distinct=True
	)) - {None, ""}


def clear_cache() -> None:
	"""Forget the scopes worked out in this request (after a team or settings change)."""
	frappe.local.exam_plan_scope = {}


def plan_scope(exam_plan: str, user: str | None = None):
	"""What the user may do on the plan:
	member: may open it; write: may change it;
	programmes: [] = every programme; courses: None = every course, else the allowed set."""
	user = user or frappe.session.user
	# per request (frappe.local is cleared when the request ends)
	cache = getattr(frappe.local, "exam_plan_scope", None)
	if cache is None:
		cache = frappe.local.exam_plan_scope = {}
	key = (exam_plan, user)
	if key in cache:
		return cache[key]
	if sees_all_plans(user):
		scope = frappe._dict(member=True, write=True, programmes=[], courses=None)
	else:
		row = member_row(exam_plan, user)
		if not row:
			scope = frappe._dict(member=False, write=False, programmes=[], courses=set())
		else:
			programmes = parse_programmes(row.programmes)
			scope = frappe._dict(
				member=True,
				write=(row.access or READ_WRITE) != READ_ONLY,
				programmes=programmes,
				courses=programme_courses(exam_plan, programmes) if programmes else None,
			)
	cache[key] = scope
	return scope


def course_scope(exam_plan: str) -> set | None:
	"""None when the session user works on every course of the plan, else the allowed courses."""
	return plan_scope(exam_plan).courses


def allowed_plan_names(user: str | None = None) -> list | None:
	"""None when the user sees every plan, else the plans whose team lists them."""
	user = user or frappe.session.user
	if sees_all_plans(user):
		return None
	return frappe.get_all(
		"Exam Plan Member",
		filters={"parenttype": "Exam Plan", "parentfield": "team", "user": user},
		pluck="parent",
		distinct=True,
	)


def can_access_plan(exam_plan: str, user: str | None = None) -> bool:
	return plan_scope(exam_plan, user).member


def check_plan_access(exam_plan: str | None) -> None:
	"""Throw PermissionError unless the session user may see the plan."""
	if not exam_plan or not isinstance(exam_plan, str):
		return
	if not can_access_plan(exam_plan):
		frappe.throw(
			_("You are not in the team of the exam plan {0}. Ask someone in its team to add you.").format(
				frappe.bold(exam_plan)
			),
			frappe.PermissionError,
		)


def check_request_plan() -> None:
	"""For the exam pages' _check_access(): the exam_plan the API call names
	(if any) must be one the user may see."""
	form = getattr(frappe.local, "form_dict", None) or {}
	check_plan_access(form.get("exam_plan"))


def scope_plan_filters(filters: dict | None = None) -> dict:
	"""Add the user's plans to Exam Plan filters (for plan pickers that use
	frappe.get_all). Filters on name are replaced."""
	filters = dict(filters or {})
	names = allowed_plan_names()
	if names is not None:
		filters["name"] = ["in", names or ["__no_plan__"]]
	return filters


def can_edit_team(exam_plan: str | None = None, user: str | None = None) -> bool:
	"""May the user change the plan's team? Plan admins always; otherwise, with
	"Plan team", a member with Read & write on every programme (a member limited
	to some programmes or read only could otherwise widen their own access)."""
	if is_plan_admin(user):
		return True
	s = _settings()
	if not s.restricted:
		return True
	if s.team_editors == TEAM_EDITORS_ADMINS:
		return False
	if not exam_plan:
		return False
	scope = plan_scope(exam_plan, user)
	return scope.member and scope.write and scope.courses is None


def access_flags(exam_plan: str) -> dict:
	scope = plan_scope(exam_plan)
	return {
		"restricted": is_restricted(),
		"plan_admin": is_plan_admin(),
		"can_edit_team": can_edit_team(exam_plan),
		"member": is_member(exam_plan),
		"write": scope.write,
		"all_programmes": scope.courses is None,
		"programmes": scope.programmes,
	}


# ── Request gate (hooks.py before_request) ─────────────────────────────────────

EXAM_API_PREFIXES = (
	"slcm.slcm.page.examination_planner.examination_planner.",
	"slcm.slcm.page.examination_result.examination_result.",
	"slcm.slcm.page.term_result.term_result.",
	"slcm.slcm.page.publish_result.publish_result.",
	"slcm.slcm.page.result_settings.result_settings.",
	"slcm.slcm.page.re_exam.re_exam.",
	"slcm.slcm.page.improvement_exam.improvement_exam.",
	"slcm.slcm.page.exam_barcode_sheet.exam_barcode_sheet.",
	"slcm.slcm.page.exam_dashboard.exam_dashboard.",
	"slcm.slcm.doctype.exam_plan.exam_plan_api.",
)
# Methods that only read: everything else counts as a change (so a new method is
# refused to Read only members until it is named like a read).
READ_PREFIXES = ("get_", "download_", "export_", "check_", "preview_", "search_")
# Plan-level methods a member limited to some programmes may call without naming a
# course: the planner's lists (filtered to their courses in the method) and pickers
# that list only course or programme names.
PROGRAMME_SCOPED_METHODS = frozenset({
	"slcm.slcm.page.examination_planner.examination_planner.get_workspace",
	"slcm.slcm.page.examination_planner.examination_planner.get_mapping",
	"slcm.slcm.page.examination_planner.examination_planner.get_timetable",
	"slcm.slcm.page.examination_planner.examination_planner.get_students",
	"slcm.slcm.page.examination_planner.examination_planner.get_marks_progress",
	# the team and its change log: every member sees who works on the plan (no course data)
	"slcm.slcm.page.examination_planner.examination_planner.get_team_log",
	"slcm.slcm.page.examination_result.examination_result.get_programmes",
	"slcm.slcm.page.examination_result.examination_result.get_courses_by_programme",
})
# Methods that name their plan through another record
PLAN_FROM_RECORD = {
	"mark_registration_paid": ("registration", ("Re Exam Registration", "Improvement Exam Registration")),
	"mark_re_exam_paid": ("registration_name", ("Re Exam Registration",)),
	"mark_improvement_paid": ("registration_name", ("Improvement Exam Registration",)),
	"download_log_issues": ("log", ("Exam Sheet Import Log",)),
}
COURSE_LIST_KEYS = ("courses", "selected_courses")
_METHOD_PATH = re.compile(r"^/api/(?:v1/|v2/)?method/(.+?)/?$")


def _called_method() -> str:
	request = getattr(frappe.local, "request", None)
	if not request:
		return ""
	method = (frappe.form_dict.get("cmd") or "").strip()
	if not method:
		m = _METHOD_PATH.match(request.path or "")
		method = m.group(1) if m else ""
	return method


def _request_plans(method_name: str) -> list:
	form = frappe.form_dict
	plans = [form.get(k) for k in ("exam_plan", "target_exam_plan", "source_exam_plan")]
	if method_name in PLAN_FROM_RECORD:
		key, doctypes = PLAN_FROM_RECORD[method_name]
		name = form.get(key)
		for doctype in doctypes:
			if isinstance(name, str) and name and frappe.db.exists(doctype, name):
				plans.append(frappe.db.get_value(doctype, name, "exam_plan"))
				break
	return [p for p in dict.fromkeys(plans) if isinstance(p, str) and p]


def _json_list(value):
	if isinstance(value, str):
		try:
			value = frappe.parse_json(value)
		except Exception:
			return None
	return value if isinstance(value, list) else None


def _request_courses() -> set | None:
	"""Courses the call names (course, courses, selected_courses, assignments);
	None when a course list can't be read (treated as not naming courses)."""
	form = frappe.form_dict
	found = set()
	if isinstance(form.get("course"), str) and form.get("course"):
		found.add(form.get("course"))
	for key in COURSE_LIST_KEYS:
		if form.get(key) in (None, ""):
			continue
		items = _json_list(form.get(key))
		if items is None or not all(isinstance(c, str) for c in items):
			return None
		found |= {c for c in items if c}
	if form.get("assignments") not in (None, ""):
		items = _json_list(form.get("assignments"))
		if items is None or not all(isinstance(a, dict) for a in items):
			return None
		found |= {a.get("course") for a in items if a.get("course")}
	return found


def gate() -> None:
	"""before_request: exam page APIs follow the plan's team rules."""
	method = _called_method()
	if not method.startswith(EXAM_API_PREFIXES):
		return
	user = frappe.session.user
	if not user or user == "Guest" or sees_all_plans(user):
		return
	name = method.rsplit(".", 1)[-1]
	plans = _request_plans(name)
	if not plans:
		return   # lookups and shared setup that belong to no plan
	is_read = name.startswith(READ_PREFIXES) or name.endswith("_link_query")
	for plan in plans:
		scope = plan_scope(plan, user)
		if not scope.member:
			frappe.throw(
				_("You are not in the team of the exam plan {0}. Ask someone in its team to add you.").format(frappe.bold(plan)),
				frappe.PermissionError,
			)
		if not is_read and not scope.write:
			frappe.throw(_("You have read-only access to the exam plan {0}.").format(frappe.bold(plan)), frappe.PermissionError)
		if scope.courses is None:
			continue
		named = _request_courses()
		if named:
			outside = sorted(named - scope.courses)
			if outside:
				frappe.throw(
					_("{0} is not in your programmes for this exam plan ({1}).").format(
						frappe.bold(", ".join(outside)), ", ".join(scope.programmes)
					),
					frappe.PermissionError,
				)
		elif method not in PROGRAMME_SCOPED_METHODS:
			frappe.throw(
				_("This covers the whole exam plan, and your access is limited to {0}. Ask someone with access to every programme.").format(
					", ".join(scope.programmes)
				),
				frappe.PermissionError,
			)


# ── Permission hooks (hooks.py) ────────────────────────────────────────────────

def exam_plan_query_conditions(user: str | None = None, doctype: str | None = None) -> str:
	user = user or frappe.session.user
	if sees_all_plans(user):
		return ""
	return (
		"`tabExam Plan`.`name` in (select `parent` from `tabExam Plan Member`"
		" where `parenttype` = 'Exam Plan' and `parentfield` = 'team'"
		f" and `user` = {frappe.db.escape(user)})"
	)


def exam_plan_has_permission(doc, ptype=None, user=None, debug=False) -> bool:
	user = user or frappe.session.user
	if sees_all_plans(user):
		return True
	name = doc if isinstance(doc, str) else doc.get("name")
	if not name or (hasattr(doc, "is_new") and doc.is_new()):
		# a new plan gets its creator as the first team member (Exam Plan.before_insert)
		return True
	scope = plan_scope(name, user)
	if not scope.member:
		return False
	if ptype in ("write", "submit", "cancel", "delete", "amend") and not (scope.write and scope.courses is None):
		# the Exam Plan document holds the whole timetable: only full Read & write members change it
		return False
	return True
