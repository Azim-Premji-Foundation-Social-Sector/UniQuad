# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Export profile images as one ZIP (public/js/profile_images/export.js).

A background job reads each record's photo (a site file, or an S3 / Google
Drive link), names it by the record's ID (A25001.jpg) and saves the ZIP as a
private file in the File Manager folder "<Student|Faculty> Profile Images".
The ZIP also holds export-report.csv with the result for every record.
"""

import csv
import hashlib
import io
import os
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed

import frappe
from frappe import _
from frappe.utils import now_datetime

from slcm.slcm.profile_images.images import ImageError, image_extension, image_source, is_drive_link
from slcm.slcm.profile_images.profiles import Profile, get_profile

REALTIME_EVENT = "profile_image_export"
PARALLEL_DOWNLOADS = 8
FAILURES_SHOWN = 20
# Characters a file name can't hold on Windows or macOS
UNSAFE = str.maketrans({c: "-" for c in '/\\:*?"<>|'})


@frappe.whitelist(methods=["GET"])
def export_summary(doctype: str, names: str | list | None = None, filters: str | list | None = None) -> dict:
	"""What an export of these records would hold, for the dialog before it starts."""
	profile = get_profile(doctype)
	records = _records(profile, names, filters)
	photos = [r for r in records if r.get(profile.photo_field)]
	return {
		"total": len(records),
		"with_photo": len(photos),
		"drive": sum(1 for r in photos if is_drive_link(r.get(profile.photo_field))),
		"without_id": sum(1 for r in photos if not (r.get(profile.id_field) or "").strip()),
	}


@frappe.whitelist(methods=["POST"])
def start_export(
	doctype: str,
	names: str | list | None = None,
	filters: str | list | None = None,
	export_id: str | None = None,
) -> dict:
	"""Queue the export of the records' photos; progress and the result come as
	realtime REALTIME_EVENT messages, and the result also as a notification.
	export_id: the dialog's own, so it listens before the job can start."""
	profile = get_profile(doctype)
	names = [r.name for r in _records(profile, names, filters) if r.get(profile.photo_field)]
	if not names:
		frappe.throw(_("None of these records has a profile image."), title=_("Nothing to Export"))
	if not (export_id and export_id.isalnum() and len(export_id) <= 20):
		export_id = frappe.generate_hash(length=12)
	frappe.enqueue(
		run_export,
		queue="long",
		timeout=4 * 3600,
		job_id=f"profile_image_export::{export_id}",
		doctype=doctype,
		names=names,
		export_id=export_id,
	)
	return {"export_id": export_id, "count": len(names)}


def run_export(doctype, names, export_id):
	ProfileImageExport(get_profile(doctype), names, export_id).run()


class ProfileImageExport:
	def __init__(self, profile: Profile, names, export_id):
		self.profile = profile
		self.names = names
		self.export_id = export_id
		self.user = frappe.session.user
		self.title = f"{profile.folder_name} {now_datetime():%Y-%m-%d %H-%M}"
		self.report = []

	def run(self):
		path = None
		try:
			jobs = self._jobs()
			path = _unique_path(frappe.get_site_path("private", "files"), self.title, ".zip")
			with zipfile.ZipFile(path, "w", zipfile.ZIP_STORED) as zf:
				self._write_images(zf, jobs)
				zf.writestr(f"{self.title}/export-report.csv", self._report_csv())
				# Two exports in the same minute would be byte-identical and share a content_hash;
				# Frappe then never deletes the first ZIP from disk. The ID keeps each one unique.
				zf.comment = f"export {self.export_id}".encode()
			self._finish(self._save(path))
		except Exception:
			frappe.log_error(f"{self.profile.noun} profile image export failed")
			if path and os.path.exists(path):
				os.remove(path)
			self._publish("failed", message=_("The export could not be completed. Please try again."))

	def _jobs(self):
		"""(record, file name without extension, image reader) for each record that
		can be exported; the rest go straight to the report."""
		p = self.profile
		records = frappe.get_list(
			p.doctype,
			filters={"name": ["in", self.names]},
			fields=["name", p.id_field, p.name_field, p.photo_field],
			order_by=f"{p.id_field} asc",
			limit_page_length=0,
		)
		jobs, seen = [], set()
		for r in records:
			file_id = (r.get(p.id_field) or "").strip().translate(UNSAFE)
			if not file_id:
				self._add(r, "", _("No {0}").format(p.id_label))
			elif file_id.upper() in seen:
				self._add(r, file_id, _("Another record has the same {0}").format(p.id_label))
			else:
				seen.add(file_id.upper())
				try:
					jobs.append((r, file_id, image_source(r.get(p.photo_field))))
				except ImageError as e:
					self._add(r, file_id, str(e))
		return jobs

	def _write_images(self, zf, jobs):
		"""Download in parallel; only this thread writes the ZIP."""
		total, done = len(jobs) + len(self.report), len(self.report)
		self._publish("progress", done=done, total=total)
		with ThreadPoolExecutor(PARALLEL_DOWNLOADS) as pool:
			futures = {pool.submit(source.read): (r, file_id) for r, file_id, source in jobs}
			for future in as_completed(futures):
				r, file_id = futures[future]
				self._add(r, file_id, self._write_image(zf, file_id, future))
				done += 1
				if done % 25 == 0:
					self._publish("progress", done=done, total=total)

	def _write_image(self, zf, file_id, future):
		"""Add one downloaded image to the ZIP; the reason it failed, or None."""
		try:
			data = future.result()
		except ImageError as e:
			return str(e)
		except Exception as e:
			return f"The image could not be read ({type(e).__name__})"
		ext = image_extension(data)
		if not ext:
			return "The file is not an image"
		zf.writestr(f"{self.title}/{file_id}{ext}", data)
		return None

	def _add(self, record, file_id, error=None):
		self.report.append(
			{
				"id": file_id,
				"name": record.get(self.profile.name_field) or "",
				"record": record.name,
				"error": error,
			}
		)

	def _report_csv(self):
		out = io.StringIO()
		writer = csv.writer(out)
		writer.writerow([self.profile.id_label, _("Name"), _("Record"), _("Result"), _("Reason")])
		for row in sorted(self.report, key=lambda r: (not r["error"], r["id"])):
			writer.writerow(
				[
					row["id"],
					row["name"],
					row["record"],
					_("Failed") if row["error"] else _("Exported"),
					row["error"] or "",
				]
			)
		return out.getvalue()

	def _save(self, path):
		"""The ZIP is already on disk: register it without reading it into memory
		(copy_from_existing_file), so a large export isn't held to the upload limit.
		content_hash is still needed: without it, deleting the File keeps the ZIP on disk."""
		file = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": os.path.basename(path),
				"file_url": f"/private/files/{os.path.basename(path)}",
				"is_private": 1,
				"folder": _file_manager_folder(self.profile),
				"file_size": os.path.getsize(path),
				"content_hash": _md5(path),
			}
		)
		file.flags.copy_from_existing_file = True
		return file.insert()

	def _finish(self, file):
		failed = [r for r in self.report if r["error"]]
		exported = len(self.report) - len(failed)
		message = _("{0} profile images exported to {1}.").format(exported, file.file_name)
		if failed:
			message += " " + _("{0} could not be exported; see export-report.csv in the ZIP.").format(
				len(failed)
			)
		self._notify(file, message)
		self._publish(
			"done",
			file_url=file.file_url,
			file_name=file.file_name,
			file=file.name,
			exported=exported,
			failed=len(failed),
			failures=[{"id": r["id"] or r["record"], "error": r["error"]} for r in failed[:FAILURES_SHOWN]],
			message=message,
		)

	def _notify(self, file, message):
		"""A notification too, as the dialog may be closed by the time the job ends."""
		frappe.get_doc(
			{
				"doctype": "Notification Log",
				"for_user": self.user,
				"type": "Alert",
				"subject": message,
				"document_type": "File",
				"document_name": file.name,
			}
		).insert(ignore_permissions=True)  # the user's own notification

	def _publish(self, stage, **data):
		frappe.publish_realtime(
			REALTIME_EVENT, {"export_id": self.export_id, "stage": stage, **data}, user=self.user
		)


def _records(profile: Profile, names, filters):
	"""The chosen records (names), else every record matching the list's filters."""
	frappe.has_permission(profile.doctype, "read", throw=True)
	names = frappe.parse_json(names) if isinstance(names, str) else names
	filters = frappe.parse_json(filters) if isinstance(filters, str) else filters
	return frappe.get_list(
		profile.doctype,
		filters={"name": ["in", names]} if names else (filters or []),
		fields=["name", profile.id_field, profile.photo_field],
		limit_page_length=0,
	)


def _file_manager_folder(profile: Profile):
	"""Home/<Student|Faculty> Profile Images, created on first use."""
	from frappe.core.api.file import create_new_folder

	name = f"Home/{profile.folder_name}"
	if not frappe.db.exists("File", {"name": name, "is_folder": 1}):
		create_new_folder(profile.folder_name, "Home")
	return name


def _md5(path):
	"""File's content_hash (frappe.core.doctype.file.utils.get_content_hash), read in chunks."""
	digest = hashlib.md5(usedforsecurity=False)
	# path is the ZIP this job just wrote, under a name the server chose
	with open(path, "rb") as f:  # nosemgrep: frappe-security-file-traversal
		for chunk in iter(lambda: f.read(1024 * 1024), b""):
			digest.update(chunk)
	return digest.hexdigest()


def _unique_path(folder, stem, ext):
	path, n = os.path.join(folder, stem + ext), 1
	while os.path.exists(path):
		n += 1
		path = os.path.join(folder, f"{stem} ({n}){ext}")
	return path
