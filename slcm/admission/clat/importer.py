# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt
"""Import a Consortium allotment list (CSV / XLSX) into a CLAT Admission Round.

The header row is found by its 'Admit Card Number' column, and the column names used in
the office's master sheets are recognised (Rank, Alloted Category, candidate Status, ...).
Rows are matched on Admit Card Number within the round: new ones are created as Allotted,
existing ones get the non-empty allotment columns updated (status is never touched).
"""

import re

import frappe
from frappe import _
from frappe.utils import cint, flt, getdate

from slcm.admission.clat import CANDIDATE, mark_consortium_fields

ALIASES = {
	"admit_card_number": [
		"admit card number",
		"admit card no",
		"clat admit card number",
		"roll number",
		"roll no",
	],
	"application_number": ["application no", "application number", "clat application number"],
	"candidate_name": [
		"name",
		"student name",
		"candidate name",
		"full name",
		"full name (as indicated in the admit card)",
	],
	"gender": ["gender"],
	"date_of_birth": ["date of birth", "dob", "date of birth (dd-mm-yyyy)"],
	"mobile": ["mobile number", "student mobile number", "mobile"],
	"alternate_mobile": ["alternate number", "alternate mobile number", "alternate mobile"],
	"email": ["email id", "email", "email address", "email id (registered with clat)"],
	"counselling_fee_paid": ["counselling fee paid", "counselling fee"],
	"clat_rank": ["rank", "clat rank", "air", "all india rank"],
	"category": ["category"],
	"allotted_category": ["alloted category", "allotted category"],
	"horizontal_category": ["horizontal category"],
	"consortium_status": ["candidate status", "consortium status"],
	"confirmation_fee_paid": ["confirmation fee", "confirmation fee paid"],
}
ALLOWED_EXT = (".csv", ".xlsx")
MAX_ROWS = 5000
SYNC_ROWS = 200


def _norm(h) -> str:
	return re.sub(r"\s+", " ", str(h or "").replace("\n", " ")).strip().lower()


def _clean_number(v) -> str:
	"""Excel turns admit card / mobile numbers into floats: 124511011.0 -> '124511011'."""
	if v is None:
		return ""
	if isinstance(v, float) and v.is_integer():
		return str(int(v))
	return str(v).strip()


def _category(v, allotted=False) -> str:
	s = str(v or "").strip().upper().replace(" ", "")
	if not s:
		return ""
	if allotted and ("KA" in s and ("STUD" in s or s == "KA")):
		return "KA-Students"
	for key, val in (
		("OBC", "OBC"),
		("EWS", "EWS"),
		("SC", "SC"),
		("ST", "ST"),
		("GEN", "General"),
		("GC", "General"),
		("UR", "General"),
	):
		if s.startswith(key):
			return val
	return ""


def _gender(v) -> str:
	s = str(v or "").strip().lower()
	return {"male": "Male", "m": "Male", "female": "Female", "f": "Female", "transgender": "Transgender"}.get(
		s, ""
	)


def _consortium_status(v) -> str:
	s = str(v or "").strip().lower()
	if s.startswith("free"):
		return "Freeze"
	if s.startswith("float"):
		return "Float"
	if s.startswith("exit"):
		return "Exit"
	if s.startswith("withdr"):
		return "Withdrawn"
	return ""


def _yes(v) -> int | None:
	s = str(v or "").strip().lower()
	if s in ("yes", "y", "paid", "1", "true", "done"):
		return 1
	if s in ("no", "n", "not paid", "0", "false"):
		return 0
	return None


TEMPLATE_HEADERS = [
	"Sl No",
	"Admit Card Number",
	"Application No",
	"Name",
	"Gender",
	"Date of Birth",
	"Mobile Number",
	"Alternate Number",
	"Email Id",
	"Counselling Fee Paid",
	"Rank",
	"Category",
	"Alloted Category",
	"Horizontal Category",
	"candidate Status",
	"Confirmation Fee",
]
# fake rows showing the accepted values (categories, horizontal codes, Freeze/Float/Exit, YES/NO)
TEMPLATE_ROWS = [
	[
		1,
		"270000001",
		"U270000001",
		"Sample Candidate One",
		"Female",
		"2008-03-15",
		"9000000001",
		"9100000001",
		"sample1@example.com",
		30000,
		12,
		"General",
		"General",
		"W",
		"Freeze",
		"YES",
	],
	[
		2,
		"270000002",
		"U270000002",
		"Sample Candidate Two",
		"Male",
		"2007-11-02",
		"9000000002",
		"9100000002",
		"sample2@example.com",
		20000,
		48,
		"OBC",
		"OBC",
		"PWD*",
		"Freeze",
		"YES",
	],
	[
		3,
		"270000003",
		"U270000003",
		"Sample Candidate Three",
		"Female",
		"2008-06-30",
		"9000000003",
		"",
		"sample3@example.com",
		30000,
		210,
		"General",
		"KA-Students",
		"GC-KA*",
		"Float",
		"NO",
	],
]


@frappe.whitelist(methods=["GET"])
def download_allotment_template():
	"""Excel template for Import Allotment List: the columns the importer reads, with three fake rows."""
	frappe.has_permission(CANDIDATE, "create", throw=True)
	from slcm.admission.clat.export import send_office_xlsx

	send_office_xlsx(
		[TEMPLATE_HEADERS, *TEMPLATE_ROWS], "clat_allotment_list_sample", sheet_title="Allotment List"
	)


def read_rows(file_url: str) -> list[list]:
	if not file_url or not file_url.lower().endswith(ALLOWED_EXT):
		frappe.throw(_("Upload a .csv or .xlsx file."))
	file_doc = frappe.get_doc("File", {"file_url": file_url})
	if file_url.lower().endswith(".csv"):
		from frappe.utils.csvutils import read_csv_content

		content = file_doc.get_content()
		return read_csv_content(content)
	from frappe.utils.xlsxutils import read_xlsx_file_from_attached_file

	# read the workbook from disk: File.get_content() decodes bytes as text (windows-1252 accepts anything)
	return read_xlsx_file_from_attached_file(filepath=file_doc.get_full_path())


def map_header(rows: list[list]) -> tuple[int, dict]:
	"""Find the header row and map our fieldnames to column indexes."""
	admit_aliases = set(ALIASES["admit_card_number"])
	for i, row in enumerate(rows[:20]):
		normed = [_norm(c) for c in row]
		if admit_aliases & set(normed):
			colmap = {}
			for field, aliases in ALIASES.items():
				for alias in aliases:  # first alias that exists wins (e.g. 'mobile number' before 'mobile')
					if alias in normed:
						colmap[field] = normed.index(alias)
						break
			return i, colmap
	frappe.throw(_("Could not find the header row. The file needs an 'Admit Card Number' column."))


def parse_row(row: list, colmap: dict) -> dict:
	def get(field):
		idx = colmap.get(field)
		return row[idx] if idx is not None and idx < len(row) else None

	out = {
		"admit_card_number": _clean_number(get("admit_card_number")),
		"application_number": _clean_number(get("application_number")),
		"candidate_name": str(get("candidate_name") or "").strip(),
		"gender": _gender(get("gender")),
		"mobile": _clean_number(get("mobile")),
		"alternate_mobile": _clean_number(get("alternate_mobile")),
		"email": str(get("email") or "").strip().lower(),
		"category": _category(get("category")),
		"allotted_category": _category(get("allotted_category"), allotted=True),
		"horizontal_category": str(get("horizontal_category") or "").strip(),
		"consortium_status": _consortium_status(get("consortium_status")),
	}
	rank = get("clat_rank")
	if rank not in (None, ""):
		out["clat_rank"] = cint(flt(rank))
	fee = get("counselling_fee_paid")
	if fee not in (None, "") and flt(fee) > 0:
		out["counselling_fee_paid"] = flt(fee)
	dob = get("date_of_birth")
	if dob:
		try:
			out["date_of_birth"] = getdate(dob)
		except Exception:
			pass
	conf = _yes(get("confirmation_fee_paid"))
	if conf is not None:
		out["confirmation_fee_paid"] = conf
	return {k: v for k, v in out.items() if v not in (None, "")}


def import_allotment_file(round_doc, file_url: str, update_existing: bool = True):
	rows = read_rows(file_url)
	header_idx, colmap = map_header(rows)
	missing = [f for f in ("admit_card_number", "candidate_name", "email") if f not in colmap]
	if missing:
		frappe.throw(_("The file is missing these columns: {0}").format(", ".join(missing)))
	data = [r for r in rows[header_idx + 1 :] if any(c not in (None, "") for c in r)]
	if len(data) > MAX_ROWS:
		frappe.throw(_("At most {0} rows per file.").format(MAX_ROWS))
	parsed = [(header_idx + 2 + i, parse_row(r, colmap)) for i, r in enumerate(data)]

	if len(parsed) > SYNC_ROWS:
		frappe.enqueue(
			_import_rows,
			queue="long",
			timeout=3600,
			round_name=round_doc.name,
			parsed=parsed,
			update_existing=update_existing,
			notify_user=frappe.session.user,
		)
		return {"queued": True, "rows": len(parsed)}
	return _import_rows(round_doc.name, parsed, update_existing)


def _import_rows(round_name, parsed, update_existing=True, notify_user=None):
	result = {"created": 0, "updated": 0, "skipped": 0, "errors": []}
	for row_no, values in parsed:
		frappe.db.savepoint("clat_import")
		try:
			if not values.get("admit_card_number"):
				result["skipped"] += 1
				continue
			existing = frappe.db.get_value(
				CANDIDATE,
				{"admission_round": round_name, "admit_card_number": values["admit_card_number"]},
				"name",
			)
			if existing:
				if not update_existing:
					result["skipped"] += 1
					continue
				doc = frappe.get_doc(CANDIDATE, existing)
				doc.update(values)
				mark_consortium_fields(doc, values)  # locked on the candidate portal
				doc.flags.ignore_permissions = True  # importer permission checked by the caller
				doc.save()
				result["updated"] += 1
			else:
				for field in ("candidate_name", "email"):
					if not values.get(field):
						frappe.throw(_("{0} is empty").format(frappe.unscrub(field)))
				doc = frappe.get_doc(
					{"doctype": CANDIDATE, "admission_round": round_name, "status": "Allotted", **values}
				)
				doc.flags.ignore_permissions = True
				doc.insert()
				result["created"] += 1
		except Exception as e:
			frappe.db.rollback(save_point="clat_import")
			frappe.clear_last_message()
			result["errors"].append({"row": row_no, "error": frappe.utils.strip_html(str(e))[:300]})
		if notify_user:
			if not frappe.flags.in_test:
				frappe.db.commit()  # nosemgrep: frappe-manual-commit -- long background import keeps finished rows

	if notify_user:
		from frappe.desk.doctype.notification_log.notification_log import enqueue_create_notification

		errs = "".join(
			f"<li>Row {e['row']}: {frappe.utils.escape_html(e['error'])}</li>" for e in result["errors"][:100]
		)
		enqueue_create_notification(
			[notify_user],
			{
				"subject": _("CLAT import into {0}: {1} created, {2} updated, {3} errors").format(
					round_name, result["created"], result["updated"], len(result["errors"])
				),
				"email_content": f"<ul>{errs}</ul>" if errs else "",
				"document_type": "CLAT Admission Round",
				"document_name": round_name,
				"type": "Alert",
			},
		)
	return result
