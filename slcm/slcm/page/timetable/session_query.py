"""Time Table page filters applied in the database.

The class filters (programme, year, section, course), the faculty filter and
the series filter (sessions just created) become a list of matching session
names, so a filtered search reads only those sessions instead of the whole
term. The final read still goes through frappe.get_list, which applies the
user's permissions.
"""

import frappe
from frappe import _
from frappe.utils import cint

COMBINED = "Combined Class"
CLASS_KEYS = ("programme", "year_no", "section", "course")
MAX_SERIES = 200


class SessionQuery:
	"""frappe.get_list filters for one term's sessions matching the page filters."""

	def __init__(self, f: frappe._dict):
		self.f = f

	def list_filters(self, from_date=None, to_date=None) -> dict | None:
		"""Filters for sessions in the dates (the whole term when omitted), or
		None when the class or faculty filter matches nothing."""
		filters = {"academic_term": self.f.academic_term, "docstatus": ["<", 2]}
		if cint(self.f.combined_only):
			filters["based_on"] = COMBINED
		if from_date and to_date:
			filters["schedule_date"] = ["between", [from_date, to_date]]
		names = self._matching_names(from_date, to_date)
		if names is None:
			return filters
		if not names:
			return None
		filters["name"] = ["in", sorted(names)]
		return filters

	def _matching_names(self, from_date, to_date) -> set | None:
		"""Sessions in the chosen series, taught to a matching class and by the
		chosen faculty; None when none of these filters is set."""
		sets = []
		roots = series_roots(self.f)
		if roots:
			sets.append(self._by_series(roots, from_date, to_date))
		classes = matching_classes(self.f)
		if classes is not None:
			sets.append(self._by_class(classes, from_date, to_date) if classes else set())
		if self.f.faculty:
			sets.append(self._by_faculty(str(self.f.faculty), from_date, to_date))
		if not sets:
			return None
		return set.intersection(*sets)

	def _by_class(self, classes, from_date, to_date) -> set:
		tt = frappe.qb.DocType("Time Table")
		cc = frappe.qb.DocType("Time Table Combined Class")
		own = self._in_scope(frappe.qb.from_(tt).select(tt.name), tt, from_date, to_date)
		own = own.where(tt.class_name.isin(list(classes)))
		combined = self._in_scope(
			frappe.qb.from_(cc).join(tt).on(cc.parent == tt.name).select(tt.name), tt, from_date, to_date
		)
		combined = combined.where(cc.parenttype == "Time Table").where(cc.class_name.isin(list(classes)))
		return set(own.run(pluck=True)) | set(combined.run(pluck=True))

	def _by_series(self, roots, from_date, to_date) -> set:
		"""The series' first sessions and every session generated from them."""
		tt = frappe.qb.DocType("Time Table")
		query = self._in_scope(frappe.qb.from_(tt).select(tt.name), tt, from_date, to_date)
		query = query.where(tt.name.isin(roots) | tt.parent_schedule.isin(roots))
		return set(query.run(pluck=True))

	def _by_faculty(self, faculty, from_date, to_date) -> set:
		tt = frappe.qb.DocType("Time Table")
		cf = frappe.qb.DocType("Class Faculty")
		lead = self._in_scope(frappe.qb.from_(tt).select(tt.name), tt, from_date, to_date)
		lead = lead.where(tt.instructor == faculty)
		rows = self._in_scope(
			frappe.qb.from_(cf).join(tt).on(cf.parent == tt.name).select(tt.name), tt, from_date, to_date
		)
		rows = rows.where(cf.parenttype == "Time Table").where(cf.faculty == faculty)
		return set(lead.run(pluck=True)) | set(rows.run(pluck=True))

	def _in_scope(self, query, tt, from_date, to_date):
		query = query.where(tt.academic_term == self.f.academic_term).where(tt.docstatus < 2)
		if from_date and to_date:
			query = query.where(tt.schedule_date.between(from_date, to_date))
		return query


def series_roots(f) -> list[str]:
	"""The `series` filter: names of the first sessions of the series to show
	(the ones Time Table Creation or Combine Class just made)."""
	roots = f.get("series") or []
	if isinstance(roots, str):
		roots = [roots]
	if not isinstance(roots, list) or len(roots) > MAX_SERIES:
		frappe.throw(_("Show at most {0} series at once.").format(MAX_SERIES))
	return [str(r) for r in roots if r]


def matching_classes(f) -> set | None:
	"""Names of the term's classes that match the class filters, or None when
	no class filter is set (every session counts)."""
	if not any(f.get(k) for k in CLASS_KEYS):
		return None
	filters = {"academic_term": f.academic_term, **{k: f.get(k) for k in CLASS_KEYS if f.get(k)}}
	return set(frappe.get_all("Classes", filters=filters, pluck="name"))
