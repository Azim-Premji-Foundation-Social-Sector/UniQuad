"""History and delete for the fee bulk uploads (Data Import, Insert New Records).

History lists every Data Import of a fee doctype with what it created and how much of it is still active.
Delete reverses everything one import created, through each doctype's own cancel logic, so the dues, receipts,
excess and ERPNext entries reverse exactly as when a single record is cancelled. It is all-or-nothing: if any
record cannot be reversed (for example a payment that has since been refunded) nothing changes and the reason
is shown. Reversed records stay as Cancelled / Reversed for the audit trail.
"""

import frappe
from frappe import _
from frappe.utils import cint, flt

from slcm.slcm.fee.bulk_upload import BULK_DOCTYPES

ALLOWED_ROLES = ("System Manager", "Campus Admin", "Accounts Manager", "Accounts User")


def _check_access():
	frappe.only_for(ALLOWED_ROLES)


def _created_records(data_import):
	"""Names of the records an import created, in creation order."""
	rows = frappe.get_all(
		"Data Import Log",
		filters={"data_import": data_import, "success": 1},
		fields=["docname"],
		order_by="log_index asc, creation asc",
	)
	seen, names = set(), []
	for r in rows:
		if r.docname and r.docname not in seen:
			seen.add(r.docname)
			names.append(r.docname)
	return names


def _is_active(doctype, row):
	"""Still in effect (not cancelled / reversed / deleted)."""
	if not row:
		return False
	if doctype == "Fee Demand":
		return row.status != "Cancelled"
	return cint(row.docstatus) == 1


def _record_rows(doctype, names):
	if not names:
		return {}
	fields = {
		"Fee Demand": ["name", "status", "docstatus", "student", "registration_id", "fee_component", "net_payable AS amount"],
		"Fee Payment": ["name", "status", "docstatus", "student", "registration_id", "amount", "reference_number AS reference"],
		"Fee Concession": ["name", "status", "docstatus", "student", "registration_id", "waiver_amount AS amount", "fee_demand AS reference"],
		"Fee Refund": ["name", "status", "docstatus", "student", "registration_id", "refund_amount AS amount", "refund_source AS reference"],
		"Student Credit Note": ["name", "status", "docstatus", "student", "registration_id", "credit_amount AS amount", "received_reference AS reference"],
	}[doctype]
	return {r.name: r for r in frappe.get_all(doctype, filters={"name": ["in", names]}, fields=fields)}


@frappe.whitelist()
def get_history(limit=50):
	"""Fee bulk uploads, newest first, with created / still-active counts."""
	_check_access()
	imports = frappe.get_all(
		"Data Import",
		filters={"reference_doctype": ["in", BULK_DOCTYPES], "import_type": "Insert New Records"},
		fields=["name", "reference_doctype", "status", "owner", "creation", "import_file", "submit_after_import"],
		order_by="creation desc",
		limit_page_length=cint(limit) or 50,
	)
	for imp in imports:
		names = _created_records(imp.name)
		rows = _record_rows(imp.reference_doctype, names)
		imp.created = len(names)
		imp.active = sum(1 for n in names if _is_active(imp.reference_doctype, rows.get(n)))
		imp.failed = frappe.db.count("Data Import Log", {"data_import": imp.name, "success": 0})
		imp.owner_name = frappe.utils.get_fullname(imp.owner)
		imp.file_name = (imp.import_file or "").rsplit("/", 1)[-1]
	return imports


@frappe.whitelist()
def get_records(data_import):
	"""What one import created and the current state of each record."""
	_check_access()
	doctype = frappe.db.get_value("Data Import", data_import, "reference_doctype")
	if doctype not in BULK_DOCTYPES:
		frappe.throw(_("{0} is not a fee bulk upload.").format(data_import))
	names = _created_records(data_import)
	rows = _record_rows(doctype, names)
	out = []
	for n in names:
		r = rows.get(n)
		out.append({
			"name": n,
			"exists": bool(r),
			"active": _is_active(doctype, r),
			"status": (r.status if r else _("Deleted")) or "",
			"registration_id": r.registration_id if r else "",
			"amount": flt(r.amount) if r else 0,
			"reference": (r.get("reference") if r else "") or "",
		})
	return {"doctype": doctype, "records": out}


def _error_text(log):
	"""The readable reason a Data Import row failed.

	The row's own messages when it has them (validation errors, shown to users as is). Without any, the last line
	of the traceback: a Frappe exception keeps only its message, anything else is a code error, not bad data.
	"""
	import json

	messages = log.messages or "[]"
	try:
		# Frappe stores a JSON list, but json.dumps-es a default "[]" again when a row had no messages.
		while isinstance(messages, str):
			messages = json.loads(messages)
	except ValueError:
		messages = [messages]
	if not isinstance(messages, list):
		messages = [messages]
	texts = []
	for m in messages:
		msg = m.get("message") if isinstance(m, dict) else m
		if msg:
			texts.append(frappe.utils.strip_html(str(msg)).strip())
	texts = [t for t in texts if t]
	if texts:
		return " | ".join(dict.fromkeys(texts))

	last = (str(log.exception or "").strip().splitlines() or [""])[-1].strip()
	if not last:
		return _("Unknown error")
	exc, _sep, detail = last.partition(": ")
	if exc.startswith("frappe.exceptions.") and detail:
		return frappe.utils.strip_html(detail).strip()
	return _("System error, not a problem in this row: ask support to check it ({0})").format(last)


def _failed_rows(di):
	"""{row number in the uploaded file: error text} for every row the import could not save."""
	errors = {}
	for log in frappe.get_all(
		"Data Import Log",
		filters={"data_import": di.name, "success": 0},
		fields=["row_indexes", "messages", "exception"],
		order_by="log_index asc",
	):
		text = _error_text(log)
		for idx in frappe.parse_json(log.row_indexes or "[]") or []:
			errors.setdefault(cint(idx), text)
	return errors


def _put(ws, row, col, value):
	"""Write a cell as data: a text that starts with "=" stays text, never a formula."""
	cell = ws.cell(row=row, column=col, value=value)
	if isinstance(value, str) and value.startswith("="):
		cell.data_type = "s"
	return cell


def _failed_rows_workbook(di, errors):
	from collections import Counter

	from openpyxl import Workbook
	from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
	from openpyxl.utils import get_column_letter

	import_file = di.get_importer().import_file
	header = [col.header_title for col in import_file.columns]
	failed = [r for r in import_file.data if r.row_number in errors]

	bold = Font(bold=True)
	white_bold = Font(bold=True, color="FFFFFF")
	head_fill = PatternFill("solid", fgColor="1F3864")
	err_head_fill = PatternFill("solid", fgColor="C00000")
	err_fill = PatternFill("solid", fgColor="FDE9E7")
	thin = Side(style="thin", color="D9D9D9")
	box = Border(left=thin, right=thin, top=thin, bottom=thin)
	top_wrap = Alignment(vertical="top", wrap_text=True)
	top = Alignment(vertical="top")

	wb = Workbook()
	ws = wb.active  # Data Import reads the active sheet: keep the rows here so the file imports again as is
	ws.title = _("Failed Rows")[:31]

	# Row No. and Import Error come first so the reason is seen without scrolling; neither matches a field,
	# so Data Import ignores both when the fixed file is imported again.
	columns = [_("Row No."), _("Import Error"), *header]
	for c, title in enumerate(columns, 1):
		cell = _put(ws, 1, c, title)
		cell.font = white_bold
		cell.fill = err_head_fill if c <= 2 else head_fill
		cell.alignment = Alignment(vertical="center", wrap_text=True)
		cell.border = box
	ws.row_dimensions[1].height = 30

	widths = [len(str(t)) for t in columns]
	for i, r in enumerate(failed, 2):
		data = list(r.data)[: len(header)]
		values = [r.row_number, errors[r.row_number], *data, *[None] * (len(header) - len(data))]
		for c, value in enumerate(values, 1):
			cell = _put(ws, i, c, value)
			cell.border = box
			cell.alignment = top_wrap if c == 2 else top
			if c == 2:
				cell.fill = err_fill
				cell.font = Font(color="9C0006")
			elif c == 1:
				cell.font = bold
			if c > 2 and value not in (None, ""):
				widths[c - 1] = max(widths[c - 1], len(str(value)))

	ws.column_dimensions["A"].width = 9
	ws.column_dimensions["B"].width = 60
	for c in range(3, len(columns) + 1):
		ws.column_dimensions[get_column_letter(c)].width = min(max(widths[c - 1] + 2, 10), 40)
	ws.freeze_panes = "C2"
	ws.auto_filter.ref = f"A1:{get_column_letter(len(columns))}{max(len(failed) + 1, 1)}"

	# Summary: what the upload was and which errors to fix, most frequent first
	sm = wb.create_sheet(_("Summary")[:31])
	imported = frappe.db.count("Data Import Log", {"data_import": di.name, "success": 1})
	_put(sm, 1, 1, _("Failed rows of {0}").format(di.name)).font = Font(bold=True, size=13)
	facts = [
		(_("Type"), _(di.reference_doctype)),
		(_("Uploaded by"), frappe.utils.get_fullname(di.owner)),
		(_("Uploaded on"), frappe.utils.format_datetime(di.creation)),
		(_("File"), (di.import_file or "").rsplit("/", 1)[-1]),
		(_("Status"), _(di.status or "")),
		(_("Rows in file"), len(import_file.data)),
		(_("Imported"), imported),
		(_("Failed"), len(failed)),
	]
	for i, (label, value) in enumerate(facts, 3):
		_put(sm, i, 1, label).font = bold
		_put(sm, i, 2, value).alignment = Alignment(horizontal="left")

	r0 = len(facts) + 4
	for c, title in enumerate((_("Error"), _("Rows"), _("Row numbers")), 1):
		cell = _put(sm, r0, c, title)
		cell.font = white_bold
		cell.fill = head_fill
		cell.border = box
	by_error = Counter(errors[r.row_number] for r in failed)
	for i, (text, count) in enumerate(by_error.most_common(), r0 + 1):
		rows = ", ".join(str(r.row_number) for r in failed if errors[r.row_number] == text)
		for c, value in enumerate((text, count, rows), 1):
			cell = _put(sm, i, c, value)
			cell.border = box
			cell.alignment = top_wrap
	note = r0 + len(by_error) + 2
	_put(
		sm,
		note,
		1,
		_(
			"How to fix: correct the rows on the Failed Rows sheet, save the file, and import it again from "
			"Student Fee Management > Bulk Upload. The Row No. and Import Error columns are ignored on import."
		),
	).alignment = top_wrap
	sm.merge_cells(start_row=note, start_column=1, end_row=note, end_column=3)
	sm.row_dimensions[note].height = 45
	sm.column_dimensions["A"].width = 70
	sm.column_dimensions["B"].width = 28
	sm.column_dimensions["C"].width = 30

	from io import BytesIO

	out = BytesIO()
	wb.save(out)
	return out.getvalue()


@frappe.whitelist(methods=["POST"])
def download_failed_rows(data_import: str):
	"""Excel file of the rows an upload could not import, with the reason for each and a summary sheet.

	The first sheet holds the failed rows as uploaded, led by Row No. and Import Error. Neither matches a field, so
	Data Import ignores them: the file can be fixed and imported again as is.
	"""
	_check_access()
	di = frappe.get_doc("Data Import", data_import)
	di.check_permission("read")
	if di.reference_doctype not in BULK_DOCTYPES:
		frappe.throw(_("{0} is not a fee bulk upload.").format(data_import))
	if not di.import_file:
		frappe.throw(_("The uploaded file of {0} is no longer available.").format(data_import))

	errors = _failed_rows(di)
	if not errors:
		frappe.throw(_("{0} has no failed rows.").format(data_import))

	title = _("{0} failed rows").format(_(di.reference_doctype))
	frappe.response["filename"] = f"{title} - {frappe.utils.formatdate(di.creation, 'dd-MM-yyyy')}.xlsx"
	frappe.response["filecontent"] = _failed_rows_workbook(di, errors)
	frappe.response["type"] = "binary"


# ── Delete (reverse) ─────────────────────────────────────────────────────────
def _reverse(doctype, name, remarks):
	doc = frappe.get_doc(doctype, name)
	note = _("Reversed with its bulk upload: {0}").format(remarks)
	if doctype == "Fee Payment":
		from slcm.slcm.page.student_fee_management.student_fee_management import _cancel_payment, _editable_payment

		_cancel_payment(_editable_payment(name, doc.student), note)
		return
	if doctype == "Fee Demand":
		if flt(doc.paid_amount) > 0 or flt(doc.credit_adjusted) > 0:
			frappe.throw(_("{0} has money paid or adjusted against it; reverse that first.").format(name))
		concession = frappe.db.get_value("Fee Concession", {"fee_demand": name, "docstatus": 1}, "name")
		if concession:
			frappe.throw(_("{0} has concession {1}; reverse it first.").format(name, concession))
		doc.status = "Cancelled"
		doc.flags.ignore_links = True
		doc.save(ignore_permissions=True)
		doc.add_comment("Comment", note)
		return
	# submittable: Fee Concession, Fee Refund, Student Credit Note — their on_cancel reverses the effect
	doc.add_comment("Comment", note)
	doc.flags.ignore_permissions = True
	doc.cancel()


@frappe.whitelist()
def delete_import(data_import, remarks=None):
	"""Reverse every record a fee bulk upload created that is still active. All or nothing."""
	_check_access()
	from slcm.slcm.page.student_fee_management.student_fee_management import _require_remarks

	remarks = _require_remarks(remarks)
	doctype = frappe.db.get_value("Data Import", data_import, "reference_doctype")
	if doctype not in BULK_DOCTYPES:
		frappe.throw(_("{0} is not a fee bulk upload.").format(data_import))

	names = _created_records(data_import)
	rows = _record_rows(doctype, names)
	todo = [n for n in reversed(names) if _is_active(doctype, rows.get(n))]  # newest first
	if not todo:
		frappe.throw(_("Nothing to delete: every record of this upload is already reversed."))

	frappe.db.savepoint("sfm_delete_import")
	try:
		for name in todo:
			try:
				_reverse(doctype, name, remarks)
			except Exception as e:
				frappe.clear_last_message()
				msg = getattr(e, "message", None) or str(e) or e.__class__.__name__
				frappe.throw(
					_("Could not delete {0} {1}: {2}. Nothing in this upload was changed.").format(
						_(doctype), name, frappe.utils.strip_html(str(msg))
					),
					title=_("Upload not deleted"),
				)
	except Exception:
		frappe.db.rollback(save_point="sfm_delete_import")
		raise

	frappe.get_doc("Data Import", data_import).add_comment(
		"Comment", _("{0} record(s) reversed from Student Fee Management. Remarks: {1}").format(len(todo), frappe.utils.escape_html(remarks))
	)
	return {"reversed": len(todo)}
