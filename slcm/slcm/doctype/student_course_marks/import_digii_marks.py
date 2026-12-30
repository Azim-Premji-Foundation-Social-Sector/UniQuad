"""Idempotent importer for Digii Consolidated Marks Excel workbooks.

Maps students by Registration ID, creates missing Courses and Exam Plans
(one per Academic Term), preserves Regular / Re-Exam / Improvement Exam grades
with `keep_imported_result = True`, and stores SGPA/CGPA on unpublished
`Student Result Publish` records ready for `/desk/publish-result`.
"""

import os
import re
import time

import frappe
import openpyxl
from frappe import _
from frappe.utils import flt
from frappe.utils.file_manager import get_file_path

DIGII_TERM_RE = re.compile(r"^AY\s*(\d{4})-(\d{2}),\s*(1st|2nd|3rd)\s+Trimester$")
TRIMESTER_ROMAN = {"1st": "I", "2nd": "II", "3rd": "III"}
FAIL_GRADES = {"F", "AB", "AS", "FA", "MFA", "FAIL", "WH"}


class DigiiMarksImporter:
	"""Stream `Consolidated Report` from a Digii Excel export into SLCM."""

	def __init__(self, xlsx_path: str, batch_size: int = 1000, on_progress=None, control_check=None):
		self.xlsx_path = xlsx_path
		self.batch_size = batch_size
		self.on_progress = on_progress
		self.control_check = control_check
		self.stopped = False
		self.logger = frappe.logger("import_digii_marks")
		self.reg_to_student = {
			str(r.registration_id).strip(): r.name
			for r in frappe.get_all("Student Master", fields=["name", "registration_id"])
			if r.registration_id
		}
		self.terms = set(frappe.get_all("Academic Term", pluck="name"))
		self.course_by_code = self._load_courses_by_code()
		self.exam_plans = self._load_exam_plans_by_term()
		self.existing_marks = self._load_existing_marks()
		self.existing_publish = self._load_existing_publish()
		self.term_gpas: dict[tuple[str, str], tuple[float | None, float | None]] = {}
		self.stats = {
			"created": 0,
			"reexam": 0,
			"improvement": 0,
			"skipped_existing": 0,
			"skipped_invalid": 0,
			"courses_created": 0,
			"plans_created": 0,
			"publish_rows_created": 0,
		}

	def run(self) -> dict:
		"""Import all rows from the workbook and commit in batches."""
		total_rows = self._count_rows() if self.on_progress else 0
		processed = 0
		pending_commit = 0
		if self.on_progress:
			self.on_progress(0, total_rows, self.stats)

		for row in self._iter_rows():
			if self.control_check and processed % 50 == 0:
				action = self.control_check(processed, total_rows, self.stats, flush_cb=self._flush_batch(pending_commit))
				if action == "stop":
					self.stopped = True
					pending_commit = 0
					break
				if action == "flushed":
					pending_commit = 0

			processed += 1
			if self._import_row(row):
				pending_commit += 1
				if pending_commit >= self.batch_size:
					# CLI bulk import: commit per batch to bound InnoDB undo log size across 65k+ inserts
					frappe.db.commit()  # nosemgrep
					pending_commit = 0
					self.logger.info(f"Digii marks import progress: {self.stats}")
			if self.on_progress and processed % 250 == 0:
				self.on_progress(processed, total_rows, self.stats)

		if pending_commit:
			# CLI bulk import: flush final partial batch
			frappe.db.commit()  # nosemgrep

		if not self.stopped:
			self._upsert_term_gpas()
			# CLI bulk import: commit Student Result Publish SGPA/CGPA batch
			frappe.db.commit()  # nosemgrep
		if self.on_progress:
			self.on_progress(processed, total_rows or processed, self.stats)
		return self.stats

	def _flush_batch(self, pending_commit: int):
		def _flush():
			if pending_commit:
				# Background pause/stop: flush committed batch before idling or exiting
				frappe.db.commit()  # nosemgrep
		return _flush

	def _count_rows(self) -> int:
		resolved = os.path.realpath(self.xlsx_path)
		if not os.path.isfile(resolved):
			return 0
		wb = openpyxl.load_workbook(resolved, read_only=True, data_only=True)  # nosemgrep
		try:
			ws = wb["Consolidated Report"]
			return sum(1 for idx, row in enumerate(ws.iter_rows(values_only=True)) if idx > 0 and row and row[1])
		finally:
			wb.close()

	def _iter_rows(self):
		resolved = os.path.realpath(self.xlsx_path)
		if not os.path.isfile(resolved):
			frappe.throw(frappe._("Excel file not found: {0}").format(self.xlsx_path))
		wb = openpyxl.load_workbook(resolved, read_only=True, data_only=True)  # nosemgrep
		try:
			ws = wb["Consolidated Report"]
			for idx, row in enumerate(ws.iter_rows(values_only=True)):
				if idx == 0 or not row or not row[1]:
					continue
				yield row
		finally:
			wb.close()

	def _import_row(self, row: tuple) -> bool:
		term = self._parse_term(str(row[0] or "").strip())
		reg_id = str(row[1] or "").strip()
		student = self.reg_to_student.get(reg_id)
		course_code = str(row[6] or "").strip()
		course_name = str(row[7] or "").strip()
		course = self._ensure_course(course_code, course_name)

		if not (term and student and course):
			self.stats["skipped_invalid"] += 1
			return False

		exam_plan = self._ensure_exam_plan(term)
		sgpa = self._parse_num(row[14] if len(row) > 14 else None)
		cgpa = self._parse_num(row[15] if len(row) > 15 else None)
		if sgpa is not None or cgpa is not None:
			self.term_gpas[(student, exam_plan)] = (sgpa, cgpa)

		key = (student, exam_plan, course)
		if key in self.existing_marks:
			self.stats["skipped_existing"] += 1
			return False

		fields = self._build_marks_fields(row)
		doc = frappe.get_doc(
			{
				"doctype": "Student Course Marks",
				"exam_plan": exam_plan,
				"academic_term": term,
				"course": course,
				"student": student,
				"evaluation_schema": "End Term Schema",
				"status": "Submitted",
				"consider_for_sgpa": 1,
				**fields,
			}
		)
		doc.flags.keep_imported_result = True
		doc.insert(ignore_permissions=True)
		self.existing_marks.add(key)
		self.stats["created"] += 1
		return True

	def _build_marks_fields(self, row: tuple) -> dict:
		reg_marks = self._parse_num(row[8])
		reg_grade = self._clean_grade(row[9])
		re_marks = self._parse_num(row[11] if len(row) > 11 else None)
		re_grade = self._clean_grade(row[12] if len(row) > 12 else None)

		entries = []
		if reg_marks is not None:
			entries.append({"component": "End Term", "marks": reg_marks})

		out = {
			"total_marks": reg_marks or 0.0,
			"grade": reg_grade,
			"mfa": "Yes" if reg_grade.upper() == "MFA" else "",
			"marks_entries": entries,
		}

		if re_grade or re_marks is not None:
			is_reexam = (not reg_grade) or (reg_grade.upper() in FAIL_GRADES)
			if is_reexam:
				self.stats["reexam"] += 1
				out["re_exam_grade"] = re_grade
				out["updated_final_marks"] = re_marks if re_marks is not None else (reg_marks or 0.0)
				out["updated_grade"] = re_grade or reg_grade
				if re_marks is not None:
					entries.append({"component": "Re Exam", "marks": re_marks})
			else:
				self.stats["improvement"] += 1
				out["improvement_marks"] = re_marks if re_marks is not None else 0.0
				out["improvement_grade"] = re_grade
				improved = (re_marks or 0.0) >= (reg_marks or 0.0)
				out["improvement_applied"] = 1 if improved else 0
				if improved:
					out["updated_final_marks"] = re_marks if re_marks is not None else (reg_marks or 0.0)
					out["updated_grade"] = re_grade or reg_grade

		return out

	def _upsert_term_gpas(self) -> None:
		for (student, exam_plan), (sgpa, cgpa) in self.term_gpas.items():
			if (student, exam_plan) in self.existing_publish:
				continue
			frappe.get_doc(
				{
					"doctype": "Student Result Publish",
					"exam_plan": exam_plan,
					"student": student,
					"is_published": 0,
					"term_gpa": sgpa,
					"cumulative_gpa": cgpa,
				}
			).insert(ignore_permissions=True)
			self.existing_publish.add((student, exam_plan))
			self.stats["publish_rows_created"] += 1

	def _parse_term(self, raw: str) -> str | None:
		match = DIGII_TERM_RE.match(raw)
		if not match:
			return raw if raw in self.terms else None
		y1, y2, ord_str = match.groups()
		candidate = f"Term {TRIMESTER_ROMAN[ord_str]} - AY {y1}-20{y2}"
		return candidate if candidate in self.terms else None

	def _clean_grade(self, value) -> str:
		s = str(value or "").strip()
		return "" if s in ("-", "None") else s

	def _parse_num(self, value) -> float | None:
		if value in (None, "", "-"):
			return None
		s = str(value).strip()
		if not s or s == "-":
			return None
		try:
			return flt(s)
		except Exception:
			return None

	def _ensure_course(self, code: str, title: str) -> str | None:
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
		full_name = f"{title.replace('/', '-')}-{code}"
		if len(full_name) > 140:
			max_title = max(1, 139 - len(code))
			doc.name = f"{title.replace('/', '-')[:max_title].rstrip()}-{code}"
			doc.flags.name_set = True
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
					"publish_components": [{"component": "End Term"}, {"component": "Re Exam"}],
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

	def _load_existing_publish(self) -> set[tuple[str, str]]:
		return {
			(r.student, r.exam_plan)
			for r in frappe.get_all("Student Result Publish", fields=["student", "exam_plan"])
		}


def run_import(xlsx_path: str, batch_size: int = 1000) -> dict:
	"""Bench-callable entry point for Digii Excel marks import."""
	return DigiiMarksImporter(xlsx_path=xlsx_path, batch_size=batch_size).run()


IMPORT_ROLES = {"System Manager", "Academics User", "AAD"}
CACHE_PREFIX = "digii_import:"


def _check_import_access() -> None:
	if not (IMPORT_ROLES & set(frappe.get_roles())) or not frappe.has_permission("Student Course Marks", "create"):
		frappe.throw(_("You are not permitted to bulk import Student Course Marks."), frappe.PermissionError)


@frappe.whitelist(methods=["POST"])
def start_digii_import(file_url: str) -> dict:
	"""Enqueue a Consolidated Digii Excel import in the background and return its job_id."""
	_check_import_access()
	if not isinstance(file_url, str) or not file_url.strip():
		frappe.throw(_("Please attach an Excel (.xlsx) file."))
	file_url = file_url.strip()
	if not file_url.lower().endswith(".xlsx"):
		frappe.throw(_("Only .xlsx Excel files are supported for Consolidated Digii Import."))

	file_doc = frappe.db.get_value("File", {"file_url": file_url}, ["name", "file_url"], as_dict=True)
	if not file_doc:
		frappe.throw(_("Uploaded file record not found. Please re-upload the file."))

	site_root = os.path.realpath(frappe.get_site_path())
	file_path = os.path.realpath(get_file_path(file_doc.file_url))
	if os.path.commonpath([site_root, file_path]) != site_root or not os.path.isfile(file_path):
		frappe.throw(_("Uploaded file could not be read from the site directory."))

	job_id = frappe.generate_hash(length=12)
	initial_state = {
		"job_id": job_id,
		"status": "queued",
		"processed": 0,
		"total": 0,
		"percent": 0,
		"stats": {},
		"error": "",
	}
	frappe.cache.set_value(f"{CACHE_PREFIX}{job_id}", initial_state, expires_in_sec=7200)
	frappe.cache.set_value(f"{CACHE_PREFIX}ctrl:{job_id}", "run", expires_in_sec=7200)
	frappe.enqueue(
		method="slcm.slcm.doctype.student_course_marks.import_digii_marks._run_digii_import_job",
		queue="long",
		timeout=3600,
		import_job_id=job_id,
		file_path=file_path,
		user=frappe.session.user,
	)
	return initial_state


@frappe.whitelist(methods=["GET"])
def get_digii_import_status(job_id: str) -> dict:
	"""Return current progress state for a running or completed Digii import job."""
	_check_import_access()
	if not isinstance(job_id, str) or not job_id.strip():
		return {"status": "unknown"}
	return frappe.cache.get_value(f"{CACHE_PREFIX}{job_id.strip()}") or {"status": "unknown"}


def _set_job_control(job_id: str, ctrl: str, pending_status: str) -> dict:
	_check_import_access()
	if not isinstance(job_id, str) or not job_id.strip():
		frappe.throw(_("Invalid import job ID."))
	jid = job_id.strip()
	frappe.cache.set_value(f"{CACHE_PREFIX}ctrl:{jid}", ctrl, expires_in_sec=7200)
	state = frappe.cache.get_value(f"{CACHE_PREFIX}{jid}") or {"job_id": jid}
	state["status"] = pending_status
	frappe.cache.set_value(f"{CACHE_PREFIX}{jid}", state, expires_in_sec=7200)
	return state


@frappe.whitelist(methods=["POST"])
def pause_digii_import(job_id: str) -> dict:
	"""Request a running Digii import job to pause after flushing its current batch."""
	return _set_job_control(job_id, "pause", "pausing")


@frappe.whitelist(methods=["POST"])
def resume_digii_import(job_id: str) -> dict:
	"""Resume a paused Digii import job."""
	return _set_job_control(job_id, "run", "running")


@frappe.whitelist(methods=["POST"])
def stop_digii_import(job_id: str) -> dict:
	"""Request a running or paused Digii import job to stop cleanly."""
	return _set_job_control(job_id, "stop", "stopping")


def _publish_progress(job_id: str, user: str, state: dict) -> None:
	frappe.cache.set_value(f"{CACHE_PREFIX}{job_id}", state, expires_in_sec=7200)
	frappe.publish_realtime("digii_import_progress", state, user=user)


def _run_digii_import_job(import_job_id: str, file_path: str, user: str) -> None:
	"""Background worker entry point with realtime progress, pause, and stop support."""
	job_id = import_job_id
	def make_state(status: str, processed: int, total: int, stats: dict) -> dict:
		pct = round((processed / total) * 100) if total else 0
		return {
			"job_id": job_id,
			"status": status,
			"processed": processed,
			"total": total,
			"percent": min(99, pct) if status in ("running", "pausing", "paused", "stopping") and processed < total else (100 if status == "completed" else pct),
			"stats": dict(stats),
			"error": "",
		}

	def on_progress(processed: int, total: int, stats: dict) -> None:
		ctrl = frappe.cache.get_value(f"{CACHE_PREFIX}ctrl:{job_id}") or "run"
		if ctrl == "run":
			_publish_progress(job_id, user, make_state("running", processed, total, stats))

	def control_check(processed: int, total: int, stats: dict, flush_cb=None) -> str:
		ctrl = frappe.cache.get_value(f"{CACHE_PREFIX}ctrl:{job_id}") or "run"
		if ctrl == "stop":
			if flush_cb:
				flush_cb()
			return "stop"
		if ctrl == "pause":
			if flush_cb:
				flush_cb()
			_publish_progress(job_id, user, make_state("paused", processed, total, stats))
			while True:
				time.sleep(0.5)
				next_ctrl = frappe.cache.get_value(f"{CACHE_PREFIX}ctrl:{job_id}") or "run"
				if next_ctrl == "stop":
					return "stop"
				if next_ctrl == "run":
					_publish_progress(job_id, user, make_state("running", processed, total, stats))
					return "flushed"
		return "run"

	try:
		importer = DigiiMarksImporter(
			xlsx_path=file_path,
			batch_size=1000,
			on_progress=on_progress,
			control_check=control_check,
		)
		stats = importer.run()
		final_status = "stopped" if importer.stopped else "completed"
		processed = stats.get("created", 0) + stats.get("skipped_existing", 0) + stats.get("skipped_invalid", 0)
		_publish_progress(job_id, user, make_state(final_status, processed, processed, stats))
	except Exception as exc:
		frappe.log_error(message=frappe.get_traceback(), title=f"Digii marks import failed ({job_id})")
		_publish_progress(
			job_id,
			user,
			{
				"job_id": job_id,
				"status": "failed",
				"processed": 0,
				"total": 0,
				"percent": 0,
				"stats": {},
				"error": str(exc),
			},
		)
