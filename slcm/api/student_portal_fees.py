"""Student Portal app: Fees & Payments, Fee Certificate and Transcript Requests (reads).

Payments, certificates and transcript requests are written through the existing endpoints the old
pages used (slcm.api.student_payment, slcm.api.fee_certificate, slcm.api.transcript_request), which
check the signed-in student themselves. Every read here works on the signed-in student only.
"""

import frappe

from slcm.student_portal import fee_certificate, fees, transcript_request
from slcm.student_portal.access import require_student


@frappe.whitelist(methods=["GET"])
def get_fees() -> dict:
	student = require_student(section="fees")
	return fees.build(student)


@frappe.whitelist(methods=["GET"])
def get_fee_certificate() -> dict:
	student = require_student(section="fee_certificate")
	return fee_certificate.build(student)


@frappe.whitelist(methods=["GET"])
def get_transcript_requests() -> dict:
	student = require_student(section="transcript_request")
	return transcript_request.build(student)
