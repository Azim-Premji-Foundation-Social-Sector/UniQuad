# Copyright (c) 2026, Azim Premji Foundation and contributors
# For license information, please see license.txt

import csv
import io

from frappe.utils import flt
from openpyxl import Workbook
from openpyxl.styles import Font

AMOUNT_FIELDS = ("debit", "credit")
AMOUNT_FORMAT = "#,##0.00"


class JournalExport:
	"""Writes report rows as the file Zoho Books imports (xlsx by default, csv on request)."""

	def __init__(self, columns, rows):
		self.columns = columns
		self.rows = rows

	def build(self, file_format, base_name):
		if file_format == "csv":
			return self._csv(), f"{base_name}.csv", "text/csv"
		return self._xlsx(), f"{base_name}.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

	def _csv(self):
		out = io.StringIO()
		writer = csv.writer(out)
		writer.writerow([c["label"] for c in self.columns])
		for row in self.rows:
			writer.writerow([self._csv_value(row, c["fieldname"]) for c in self.columns])
		return out.getvalue().encode("utf-8")

	def _xlsx(self):
		wb = Workbook()
		ws = wb.active
		ws.title = "Journal"
		ws.append([c["label"] for c in self.columns])
		for cell in ws[1]:
			cell.font = Font(bold=True)

		for row in self.rows:
			ws.append([self._xlsx_value(row, c["fieldname"]) for c in self.columns])

		for idx, col in enumerate(self.columns, start=1):
			letter = ws.cell(row=1, column=idx).column_letter
			ws.column_dimensions[letter].width = max(12, min(40, (col.get("width") or 100) / 7))
			if col["fieldname"] in AMOUNT_FIELDS:
				for (cell,) in ws.iter_rows(min_row=2, min_col=idx, max_col=idx):
					cell.number_format = AMOUNT_FORMAT
		ws.freeze_panes = "A2"

		out = io.BytesIO()
		wb.save(out)
		return out.getvalue()

	@staticmethod
	def _csv_value(row, fieldname):
		value = row.get(fieldname)
		if fieldname in AMOUNT_FIELDS:
			return f"{flt(value):.2f}" if flt(value) else ""
		return "" if value is None else value

	@staticmethod
	def _xlsx_value(row, fieldname):
		value = row.get(fieldname)
		if fieldname in AMOUNT_FIELDS:
			return round(flt(value), 2) if flt(value) else None
		# Text, so Excel keeps phone numbers like +91-98... and IDs as typed.
		return "" if value is None else str(value)
