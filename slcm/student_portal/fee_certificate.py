"""Student Portal: Fee Certificate page data (pages/FeeCertificate.vue).

Port of the old www/student-portal/fee_certificate.py. The certificate itself is made and streamed by
the existing slcm.api.fee_certificate.generate_certificate / download_certificate, which repeat the
"fully paid" check on the server.
"""

import frappe
from frappe.utils import fmt_money

from slcm.api.fee_certificate import default_academic_year, outstanding_fee, student_academic_years
from slcm.slcm.doctype.fee_certificate_settings.fee_certificate_settings import get_purpose_options

# What each certificate type holds (the old page's card text)
_DESCRIPTIONS = {
	"Single Year Fee Receipt": "The fee you have paid for the selected academic year.",
	"Multi Year Fee Structure": "Year-wise fee structure for every year of your programme, with the University bank details.",
}
_DEFAULT_DESCRIPTION = "The fee to be paid for the selected academic year, with the University bank details."


def build(student: str) -> dict:
	doc = frappe.get_doc("Student Master", student)
	outstanding = outstanding_fee(student)
	years = student_academic_years(doc)
	return {
		"purposes": [
			{
				"purpose": p["purpose"],
				"certificate_type": p.get("certificate_type") or "",
				"description": _DESCRIPTIONS.get(p.get("certificate_type"), _DEFAULT_DESCRIPTION),
				"locked": bool(p.get("require_full_payment")) and outstanding > 0,
			}
			for p in get_purpose_options()
		],
		"outstanding_fmt": fmt_money(outstanding, currency="INR") if outstanding > 0 else "",
		"academic_years": [{"value": ay.name, "label": ay.academic_year_name or ay.name} for ay in years],
		"default_academic_year": default_academic_year(years),
	}
