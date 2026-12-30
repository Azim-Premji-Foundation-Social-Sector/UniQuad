# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

HEX_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")
DEFAULT_APP_NAME = "CLAT Admissions"
DEFAULT_BRAND_COLOUR = "#920C24"


class CLATAdmissionSettings(Document):
	# fee structures, per-programme mails and links are on each CLAT Programme
	def validate(self):
		self._validate_gateway()
		self._validate_receipt_remarks()
		self._validate_appearance()
		self._validate_portal_sessions()

	def on_update(self):
		from slcm.admission.clat.documents import attach_child_files

		# portal documents uploaded into a row by staff: attach them here, else only the uploader can open them
		attach_child_files(self)

	def _validate_portal_sessions(self):
		"""Candidate portal login limits: empty means the default; out of range is refused, so a typo
		cannot log every candidate out after a minute or keep a login open for months."""
		from slcm.admission.clat.portal import SESSION_IDLE_HOURS, SESSION_MAX_DAYS

		for field, (default, low, high) in (
			("portal_session_idle_hours", SESSION_IDLE_HOURS),
			("portal_session_max_days", SESSION_MAX_DAYS),
		):
			if not cint(self.get(field)):
				self.set(field, default)
			elif not low <= cint(self.get(field)) <= high:
				frappe.throw(
					_("{0} must be between {1} and {2}.").format(_(self.meta.get_label(field)), low, high),
					title=_("Candidate portal login"),
				)
		if cint(self.portal_session_idle_hours) > cint(self.portal_session_max_days) * 24:
			frappe.throw(
				_("The hours without use cannot be more than the days after logging in ({0} hours).").format(
					cint(self.portal_session_max_days) * 24
				),
				title=_("Candidate portal login"),
			)

	def _validate_appearance(self):
		"""The office app's name, logo and colour are shown to every staff user: keep them usable."""
		self.app_name = (self.app_name or "").strip() or DEFAULT_APP_NAME
		self.brand_color = (self.brand_color or "").strip().upper() or DEFAULT_BRAND_COLOUR
		if not HEX_COLOUR.match(self.brand_color):
			frappe.throw(_("Brand colour: enter it as #RRGGBB, for example #920C24."))
		# shown in every staff user's top bar: a public file only (a private one would not load
		# for users who can't read these settings, e.g. verifiers)
		if self.app_logo and not self.app_logo.startswith("/files/"):
			frappe.throw(_("Logo: upload the image as a public file."))

	def _validate_receipt_remarks(self):
		"""Refuse a remarks template that can't be read, so a receipt never prints a broken one."""
		from jinja2 import TemplateSyntaxError

		for field in ("e_receipt_remarks", "fee_receipt_remarks"):
			template = (self.get(field) or "").strip()
			if not template:
				continue
			try:
				frappe.get_jenv().parse(template)
			except TemplateSyntaxError as e:
				frappe.throw(
					_("{0}: the template has a mistake on line {1}: {2}").format(
						_(self.meta.get_label(field)), e.lineno, e.message
					)
				)

	def _validate_gateway(self):
		from slcm.slcm.fee.payment_gateway import EASEBUZZ, RAZORPAY, is_ready

		self.payment_gateway = self.payment_gateway or RAZORPAY
		# candidates get a Pay button for this gateway: refuse one that cannot take a payment yet
		if self.has_value_changed("payment_gateway") and not is_ready(self.payment_gateway):
			frappe.throw(
				_(
					"{0} is not set up for online payment yet: enable it and add its keys in {1} first."
				).format(
					self.payment_gateway,
					_("Easebuzz Settings") if self.payment_gateway == EASEBUZZ else _("Razorpay Settings"),
				)
			)
