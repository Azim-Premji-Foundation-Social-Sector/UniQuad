"""Helpdesk tickets from guests on the admission login pages (Register tab).

The Helpdesk portal needs a login, so a candidate who cannot register has no
way to ask for help. This endpoint creates the HD Ticket for them. The ticket
type is always Technical Issue; Helpdesk's own routing picks the team.
"""

import frappe
from frappe import _
from frappe.rate_limiter import rate_limit
from frappe.utils import escape_html, validate_email_address
from pypdf.errors import PdfReadError

TICKET_TYPE = "Technical Issue"

# portal_type sent by each login page → label shown to agents
PORTAL_LABELS = {
	"Domestic": "NLSAT (Indian Nationals)",
	"International": "NLSAT International",
	"PACE": "PACE",
}

MAX_FILES = 3
MAX_FILE_BYTES = 5 * 1024 * 1024
MAX_SUBJECT_LENGTH = 140
MAX_DESCRIPTION_LENGTH = 5000

# Extension → leading bytes, so a renamed file cannot pass as a document.
FILE_SIGNATURES = {
	"pdf": (b"%PDF",),
	"png": (b"\x89PNG",),
	"jpg": (b"\xff\xd8\xff",),
	"jpeg": (b"\xff\xd8\xff",),
}


@frappe.whitelist(allow_guest=True, methods=["POST"])
# Per IP; low, because each call creates a ticket and sends no verification.
@rate_limit(limit=5, seconds=60 * 60)
def create_guest_ticket(
	full_name: str, email: str, subject: str, description: str, portal: str | None = None
) -> dict:
	ticket = GuestTicket(full_name, email, subject, description, portal)
	return {"ticket": ticket.create()}


class GuestTicket:
	def __init__(self, full_name, email, subject, description, portal):
		self.full_name = (full_name or "").strip()
		self.email = (email or "").strip().lower()
		self.subject = (subject or "").strip()
		self.description = (description or "").strip()
		self.portal_label = PORTAL_LABELS.get(portal or "", "Admission")

	def create(self) -> int | str:
		if frappe.session.user != "Guest":
			frappe.throw(_("You are logged in. Please raise the ticket from your Helpdesk page."))
		self.validate_fields()
		files = self.read_files()

		ticket = frappe.get_doc(
			{
				"doctype": "HD Ticket",
				"subject": self.subject,
				"description": self.description_html(),
				"raised_by": self.email,
				"ticket_type": TICKET_TYPE,
				"via_customer_portal": 1,
				"custom_student_name": self.full_name,
				# Helpdesk moves these onto the ticket's first Communication.
				"attachments": [{"name": self.save_file(f)} for f in files],
			}
		)
		ticket.insert(ignore_permissions=True)
		self.set_communication_sender(ticket.name)
		return ticket.name

	def validate_fields(self):
		if not self.full_name:
			frappe.throw(_("Please enter your name."))
		if not self.email or not validate_email_address(self.email):
			frappe.throw(_("Please enter a valid email address."))
		if not self.subject:
			frappe.throw(_("Please enter a subject."))
		if len(self.subject) > MAX_SUBJECT_LENGTH:
			frappe.throw(_("Subject must be {0} characters or fewer.").format(MAX_SUBJECT_LENGTH))
		if not self.description:
			frappe.throw(_("Please describe the issue."))
		if len(self.description) > MAX_DESCRIPTION_LENGTH:
			frappe.throw(
				_("Description must be {0} characters or fewer.").format(MAX_DESCRIPTION_LENGTH)
			)

	def read_files(self) -> list[tuple[str, bytes]]:
		uploads = [f for f in frappe.request.files.getlist("files") if f.filename]
		if len(uploads) > MAX_FILES:
			frappe.throw(_("You can attach up to {0} files.").format(MAX_FILES))
		return [(upload.filename, self.read_file(upload)) for upload in uploads]

	def read_file(self, upload) -> bytes:
		extension = upload.filename.rsplit(".", 1)[-1].lower() if "." in upload.filename else ""
		signatures = FILE_SIGNATURES.get(extension)
		if not signatures:
			frappe.throw(_("{0}: only PDF, JPG and PNG files are allowed.").format(upload.filename))

		content = upload.stream.read(MAX_FILE_BYTES + 1)
		if len(content) > MAX_FILE_BYTES:
			frappe.throw(_("{0} is larger than 5 MB.").format(upload.filename))
		if not content.startswith(signatures):
			frappe.throw(_("{0} is not a valid {1} file.").format(upload.filename, extension.upper()))
		return content

	def save_file(self, file: tuple[str, bytes]) -> str:
		file_name, content = file
		doc = frappe.get_doc(
			{"doctype": "File", "file_name": file_name, "content": content, "is_private": 1}
		)
		try:
			doc.insert(ignore_permissions=True)
		except PdfReadError:
			# Frappe parses every PDF to scan it for JavaScript; a damaged one fails there.
			frappe.throw(_("{0} could not be read. Please upload a valid PDF.").format(file_name))
		return doc.name

	def description_html(self) -> str:
		body = escape_html(self.description).replace("\n", "<br>")
		source = _("Raised by {0} ({1}) from the {2} login page, before registering.").format(
			escape_html(self.full_name), escape_html(self.email), self.portal_label
		)
		return f"<p>{body}</p><p><em>{source}</em></p>"

	def set_communication_sender(self, ticket_name):
		# Helpdesk writes the session user (Guest) as the sender; agents need the email.
		communication = frappe.db.get_value(
			"Communication", {"reference_doctype": "HD Ticket", "reference_name": ticket_name}
		)
		if communication:
			frappe.db.set_value(
				"Communication",
				communication,
				{"sender": self.email, "sender_full_name": self.full_name},
				update_modified=False,
			)
