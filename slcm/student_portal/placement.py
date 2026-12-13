"""Placements page: the student's placement profile, open opportunities, their applications and an
offer. Ported from the old www/student-portal/placement.py; `apply` moved here from that page's
`apply_for_opportunity` (which slcm/security/api_guard.py blocks for website users).
"""

import frappe
from frappe import _
from frappe.utils import cstr, fmt_money, get_datetime, now_datetime

from slcm.student_portal.access import viewable_file_url


def build(student: str) -> dict:
	now = now_datetime()

	profile = None
	if frappe.db.exists("Student Placement Profile", student):
		p = frappe.get_doc("Student Placement Profile", student)
		linkedin = cstr(p.linkedin_url).strip()
		profile = {
			"cgpa": p.cgpa or None,
			"internships": len(p.internships or []),
			# Only real web addresses become a link
			"linkedin_url": linkedin if linkedin.lower().startswith(("http://", "https://")) else "",
			"status": p.profile_status or "Draft",
			"resume": viewable_file_url(p.resume),
		}

	opps = frappe.get_all(
		"Placement Opportunity",
		filters={"status": "Open"},
		fields=["name", "company", "opportunity_type", "compensation", "location",
				"application_start", "application_end", "eligibility_criteria"],
		order_by="application_end asc",
		ignore_permissions=True,  # open opportunities are for every student
	)
	apps = frappe.get_all(
		"Placement Application",
		filters={"student": student},
		fields=["name", "opportunity", "applied_on", "status", "remarks"],
		order_by="applied_on desc",
		ignore_permissions=True,  # the student's own applications (student filter)
	)
	applied = {a.opportunity for a in apps}

	# Opportunities behind the applications (closed ones too), then their company names
	opp_meta = {o.name: o for o in opps}
	missing = [a.opportunity for a in apps if a.opportunity and a.opportunity not in opp_meta]
	if missing:
		for o in frappe.get_all(
			"Placement Opportunity",
			filters={"name": ["in", missing]},
			fields=["name", "company", "opportunity_type"],
			ignore_permissions=True,
		):
			opp_meta[o.name] = o
	companies = {o.company for o in opp_meta.values() if o.company}
	company_names = dict(
		frappe.get_all("SLCM Company", filters={"name": ["in", list(companies)]}, fields=["name", "company_name"],
					   as_list=True, ignore_permissions=True)
	) if companies else {}

	opportunities = []
	for o in opps:
		start = get_datetime(o.application_start) if o.application_start else None
		end = get_datetime(o.application_end) if o.application_end else None
		opportunities.append({
			"name": o.name,
			"company_name": company_names.get(o.company) or o.company or o.name,
			"type": o.opportunity_type or "",
			"compensation": fmt_money(o.compensation) if o.compensation else "",
			"location": o.location or "",
			"opens": cstr(start) if start else "",
			"deadline": cstr(end) if end else "",
			"eligibility": o.eligibility_criteria or "",
			"already_applied": o.name in applied,
			"is_closed": bool(end and end < now),
			# Placement Application refuses applications before application_start
			"not_open_yet": bool(start and start > now),
		})

	applications = []
	for a in apps:
		o = opp_meta.get(a.opportunity) or frappe._dict()
		applications.append({
			"name": cstr(a.name),
			"company_name": company_names.get(o.company) or o.company or a.opportunity or "",
			"type": o.opportunity_type or "",
			"applied_on": cstr(a.applied_on or ""),
			"status": a.status or "Applied",
			"remarks": a.remarks or "",
		})

	offer = frappe.db.get_value(
		"Placement Offer",
		{"student": student},
		["offered_role", "compensation", "offer_status", "decision_date"],
		as_dict=True,
		order_by="creation desc",
	)

	return {
		"profile": profile,
		"opportunities": opportunities,
		"applications": applications,
		"counts": {
			"open": sum(1 for o in opportunities if not o["is_closed"]),
			"applied": len(applications),
			"shortlisted": sum(1 for a in applications if a["status"] == "Shortlisted"),
		},
		"offer": {
			"role": offer.offered_role or "",
			"compensation": fmt_money(offer.compensation) if offer.compensation else "",
			"status": offer.offer_status or "Offered",
		} if offer else None,
	}


def apply(student: str, opportunity: str) -> dict:
	opportunity = cstr(opportunity).strip()
	if not opportunity:
		frappe.throw(_("Please choose an opportunity."))
	if frappe.db.exists("Placement Application", {"student": student, "opportunity": opportunity}):
		frappe.throw(_("You have already applied for this opportunity."))

	opp = frappe.db.get_value(
		"Placement Opportunity", opportunity, ["status", "application_start", "application_end"], as_dict=True
	)
	if not opp or opp.status != "Open":
		frappe.throw(_("This opportunity is no longer accepting applications."))
	now = now_datetime()
	if opp.application_end and get_datetime(opp.application_end) < now:
		frappe.throw(_("The application deadline for this opportunity has passed."))
	if opp.application_start and get_datetime(opp.application_start) > now:
		frappe.throw(_("Applications for this opportunity are not open yet."))

	# Placement Application needs a resume: the one on the student's placement profile (the old
	# page sent none, so every application failed on the mandatory check)
	resume = frappe.db.get_value("Student Placement Profile", student, "resume")
	if not resume:
		frappe.throw(_("Your placement profile has no resume yet. Please contact the Placement Cell to add it before applying."))

	doc = frappe.get_doc({
		"doctype": "Placement Application",
		"student": student,
		"opportunity": opportunity,
		"applied_on": now,
		"resume_used": resume,
		"status": "Applied",
	})
	# The student's own application; every field is set here, none from the client
	doc.insert(ignore_permissions=True)
	return {"name": cstr(doc.name), "status": "Applied"}
