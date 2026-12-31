"""Idempotent importer for exported Student Course Marks CSV files.

Creates missing Course, Exam Plan (one per Academic Term), and Publish Result
Setting records, then upserts Student Course Marks with
`keep_imported_result = True` so imported grades and totals are preserved.
"""

import csv
import os
import re

import frappe
from frappe.utils import cint, flt

TERM_PATTERN = re.compile(r"((?:Trimester|Term|Semester)\s+[IVX0-9]+\s*-\s*AY\s*\d{4}-\d{4})$")
VALID_ENROLLMENT = {"", "Enrolled", "Dropped", "Detained", "Migrated"}
VALID_ATTENDANCE = {"", "Present", "Absent", "Detained"}
VALID_MFA = {"", "Yes", "No"}
VALID_FAIRNESS = {"", "Fair", "Unfair", "Malpractice"}
VALID_STATUS = {"Draft", "Submitted", "Locked"}


class MarksCsvImporter:
	"""Stream a Frappe Data Import export of Student Course Marks into the site."""

	def __init__(self, csv_path: str, batch_size: int = 500):
		self.csv_path = csv_path
		self.batch_size = batch_size
		self.students = set(frappe.get_all("Student Master", pluck="name"))
		self.reg_to_student = {
			r.registration_id: r.name
			for r in frappe.get_all("Student Master", fields=["name", "registration_id"])
			if r.registration_id
		}
		self.terms = set(frappe.get_all("Academic Term", pluck="name"))
		self.course_by_code = self._load_courses_by_code()
		self.exam_plans = self._load_exam_plans_by_term()
		self.existing_marks = self._load_existing_marks()
		self.stats = {"created": 0, "skipped_existing": 0, "skipped_invalid": 0, "courses_created": 0, "plans_created": 0}

	def run(self) -> dict:
		"""Import all valid rows from the CSV and commit in batches."""
		logger = frappe.logger("import_marks_csv")
		pending_commit = 0
		for record in self._iter_records():
			if self._import_record(record):
				pending_commit += 1
				if pending_commit >= self.batch_size:
					# CLI bulk import: commit per batch to bound InnoDB undo log size across 65k+ inserts
					frappe.db.commit()  # nosemgrep
					pending_commit = 0
					logger.info(f"Marks CSV import progress: {self.stats}")
		if pending_commit:
			# CLI bulk import: flush final partial batch
			frappe.db.commit()  # nosemgrep
		return self.stats

	def _iter_records(self):
		"""Yield grouped parent + child_marks dicts from the CSV."""
		resolved = os.path.realpath(self.csv_path)
		if not os.path.isfile(resolved):
			frappe.throw(frappe._("CSV file not found: {0}").format(self.csv_path))
		with open(resolved, newline="", encoding="utf-8") as handle:  # nosemgrep
			reader = csv.reader(handle)
			self._skip_template_header(reader)
			current = None
			for row in reader:
				if self._is_parent_row(row):
					if current is not None:
						yield current
					current = self._parse_parent_row(row)
				elif current is not None:
					child = self._parse_child_mark(row)
					if child:
						current["marks_entries"].append(child)
			if current is not None:
				yield current

	def _skip_template_header(self, reader) -> None:
		for row in reader:
			if row and row[0].strip() == "Start entering data below this line":
				return

	def _is_parent_row(self, row: list[str]) -> bool:
		return len(row) > 4 and bool(row[1].strip()) and bool(row[4].strip())

	def _parse_parent_row(self, row: list[str]) -> dict:
		padded = row + [""] * max(0, 38 - len(row))
		child = self._parse_child_mark(padded)
		return {
			"exam_plan": padded[2].strip(),
			"course_offering": padded[3].strip(),
			"student": padded[4].strip(),
			"course": padded[7].strip(),
			"student_id": padded[8].strip(),
			"evaluation_schema": padded[9].strip(),
			"total_marks": flt(padded[10]) if padded[10].strip() else 0.0,
			"grade": padded[11].strip(),
			"status": padded[12].strip() if padded[12].strip() in VALID_STATUS else "Submitted",
			"moderated_grade": padded[13].strip(),
			"enrollment_status": padded[14].strip() if padded[14].strip() in VALID_ENROLLMENT else "",
			"attendance_status": padded[15].strip() if padded[15].strip() in VALID_ATTENDANCE else "",
			"mfa": padded[16].strip() if padded[16].strip() in VALID_MFA else "",
			"fairness_status": padded[17].strip() if padded[17].strip() in VALID_FAIRNESS else "",
			"consider_for_sgpa": cint(padded[18]) if padded[18].strip() in ("0", "1") else 1,
			"manually_added": cint(padded[19]) if padded[19].strip() in ("0", "1") else 0,
			"remark": padded[20].strip(),
			"updated_final_marks": flt(padded[21]) if padded[21].strip() else 0.0,
			"updated_grade": padded[22].strip(),
			"improvement_marks": flt(padded[23]) if padded[23].strip() else 0.0,
			"improvement_grade": padded[24].strip(),
			"improvement_applied": cint(padded[25]) if padded[25].strip() in ("0", "1") else 0,
			"re_exam_grade": padded[26].strip(),
			"marks_entries": [child] if child else [],
		}

	def _parse_child_mark(self, row: list[str]) -> dict | None:
		if len(row) <= 31:
			return None
		padded = row + [""] * max(0, 38 - len(row))
		component = padded[31].strip()
		if not component or component in ("Link", "Valid Exam Component"):
			return None
		return {
			"component": component,
			"assessment_type": padded[32].strip(),
			"label": padded[33].strip(),
			"marks": flt(padded[34]) if padded[34].strip() else 0.0,
			"revaluation_marks": flt(padded[35]) if padded[35].strip() else 0.0,
			"moderated_marks": flt(padded[36]) if padded[36].strip() else 0.0,
		}

	def _import_record(self, rec: dict) -> bool:
		if rec["exam_plan"] == "Link":
			self.stats["skipped_invalid"] += 1
			return False

		student = self._resolve_student(rec)
		term = self._extract_term(rec["course_offering"])
		course = self._ensure_course(rec["course"])
		if not (student and term and course):
			self.stats["skipped_invalid"] += 1
			return False

		exam_plan = self._ensure_exam_plan(term)
		key = (student, exam_plan, course)
		if key in self.existing_marks:
			self.stats["skipped_existing"] += 1
			return False

		doc = frappe.get_doc(
			{
				"doctype": "Student Course Marks",
				"exam_plan": exam_plan,
				"academic_term": term,
				"course": course,
				"student": student,
				"evaluation_schema": rec["evaluation_schema"] or "End Term Schema",
				"total_marks": rec["total_marks"],
				"grade": rec["grade"],
				"status": rec["status"],
				"moderated_grade": rec["moderated_grade"],
				"enrollment_status": rec["enrollment_status"],
				"attendance_status": rec["attendance_status"],
				"mfa": rec["mfa"],
				"fairness_status": rec["fairness_status"],
				"consider_for_sgpa": rec["consider_for_sgpa"],
				"manually_added": rec["manually_added"],
				"remark": rec["remark"],
				"updated_final_marks": rec["updated_final_marks"],
				"updated_grade": rec["updated_grade"],
				"improvement_marks": rec["improvement_marks"],
				"improvement_grade": rec["improvement_grade"],
				"improvement_applied": rec["improvement_applied"],
				"re_exam_grade": rec["re_exam_grade"],
				"marks_entries": rec["marks_entries"],
			}
		)
		doc.flags.keep_imported_result = True
		doc.insert(ignore_permissions=True)
		self.existing_marks.add(key)
		self.stats["created"] += 1
		return True

	def _resolve_student(self, rec: dict) -> str | None:
		if rec["student"] in self.students:
			return rec["student"]
		return self.reg_to_student.get(rec["student_id"])

	def _extract_term(self, course_offering: str) -> str | None:
		match = TERM_PATTERN.search(course_offering)
		if not match:
			return None
		raw = match.group(1)
		normalized = raw.replace("Trimester ", "Term ")
		if normalized in self.terms:
			return normalized
		return raw if raw in self.terms else None

	def _ensure_course(self, raw_course: str) -> str | None:
		if not raw_course or "-" not in raw_course:
			return None
		code, title = raw_course.split("-", 1)
		code, title = code.strip(), title.strip()
		if not (code and title):
			return None
		if code in self.course_by_code:
			return self.course_by_code[code]

		doc = frappe.get_doc(
			{
				"doctype": "Course",
				"course_code": code,
				"course_name": title,
				"status": "Active",
			}
		)
		doc.insert(ignore_permissions=True)
		self.course_by_code[code] = doc.name
		self.stats["courses_created"] += 1
		return doc.name

	def _ensure_exam_plan(self, term: str) -> str:
		if term in self.exam_plans:
			return self.exam_plans[term]

		plan_name = f"End Term - {term}"
		if not frappe.db.exists("Exam Plan", plan_name):
			frappe.get_doc(
				{
					"doctype": "Exam Plan",
					"exam_name": plan_name,
					"term": term,
					"status": "Active",
				}
			).insert(ignore_permissions=True)
			self.stats["plans_created"] += 1

		if not frappe.db.exists("Publish Result Setting", plan_name):
			frappe.get_doc(
				{
					"doctype": "Publish Result Setting",
					"exam_plan": plan_name,
					"show_total_marks": 1,
					"show_sgpa": 1,
					"publish_components": [{"component": "End Term"}],
				}
			).insert(ignore_permissions=True)

		self.exam_plans[term] = plan_name
		return plan_name

	def _load_courses_by_code(self) -> dict[str, str]:
		return {
			r.course_code.strip(): r.name
			for r in frappe.get_all("Course", fields=["name", "course_code"])
			if r.course_code
		}

	def _load_exam_plans_by_term(self) -> dict[str, str]:
		return {
			r.term: r.name
			for r in frappe.get_all("Exam Plan", fields=["name", "term"], filters={"status": "Active"})
			if r.term
		}

	def _load_existing_marks(self) -> set[tuple[str, str, str]]:
		return {
			(r.student, r.exam_plan, r.course)
			for r in frappe.get_all("Student Course Marks", fields=["student", "exam_plan", "course"])
		}


def run_import(csv_path: str, batch_size: int = 500) -> dict:
	"""Bench-callable entry point: `bench --site SITE execute ...run_import`."""
	return MarksCsvImporter(csv_path=csv_path, batch_size=batch_size).run()
