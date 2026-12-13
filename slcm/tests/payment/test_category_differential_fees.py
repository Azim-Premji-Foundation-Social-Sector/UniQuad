# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

import unittest
from unittest.mock import patch

import frappe
from frappe.utils import add_days, flt, today

from slcm.api.service.application_fee_service import (
	change_applicant_category_and_recalculate,
	get_application_fee_details,
)
from slcm.api.service.application_fee_refund_service import (
	approve_overpayment_refund,
	mark_overpayment_refund_processed,
)
from slcm.api.service.fee_service import FeeService, recalculate_offer_fee_for_category
from slcm.slcm.doctype.student_master.student_master import change_student_category_and_sync_demands


class _MockPayment:
	def __init__(self, payment_data=None):
		self.payment_data = payment_data or {}

	def fetch(self, payment_id):
		return self.payment_data

	def capture(self, payment_id, amount, options=None):
		data = dict(self.payment_data)
		data["status"] = "captured"
		return data


class _MockRazorpayClient:
	def __init__(self, payment_data=None):
		self.payment = _MockPayment(payment_data)


class _MockGatewayController:
	api_key = "rzp_test_key"

	def __init__(self, order_id="order_diff_test_001", amount_paise=50000):
		self._order_id = order_id
		self._amount_paise = amount_paise

	def get_password(self, fieldname="api_secret"):
		return "dummy_secret"

	def verify_signature(self, body, signature, api_secret):
		return True

	def create_order(self, **kwargs):
		amt = int(round(flt(kwargs.get("amount") or 0) * 100)) or self._amount_paise
		return {"id": self._order_id, "amount": amt, "currency": kwargs.get("currency") or "INR"}


class _MockRefundGateway:
	"""Razorpay client for slcm.admission_cancel_api.process_refund."""

	def __init__(self, paid_paise):
		self.refunds = []
		self.payment = self
		self._paid_paise = paid_paise

	def fetch(self, payment_id):
		return {"id": payment_id, "amount": self._paid_paise, "amount_refunded": 0}

	def refund(self, payment_id, data):
		self.refunds.append((payment_id, data["amount"]))
		return {"id": f"rfnd_{payment_id}", "status": "processed"}


class _MockRazorpaySettings:
	api_key = "rzp_test_key"
	api_secret = "secret"

	def get_password(self, fieldname):
		return "secret"


class TestCategoryDifferentialFees(unittest.TestCase):
	"""End-to-end differential fee collection tests (OBC-NCL 3000 -> General 3500 -> +500)."""

	def setUp(self):
		self._cleanup = []
		self._orig_user = frappe.session.user
		frappe.set_user("Administrator")
		pdf_patcher = patch("frappe.get_print", return_value=b"%PDF-1.4 mock")
		pdf_patcher.start()
		self.addCleanup(pdf_patcher.stop)
		# Ensure a Razorpay Payment Gateway exists for order/PR validation
		if not frappe.db.exists("Payment Gateway", "Razorpay"):
			pg = frappe.get_doc({"doctype": "Payment Gateway", "gateway": "Razorpay"}).insert(
				ignore_permissions=True
			)
			self._cleanup.append(("Payment Gateway", pg.name))

		# Ensure Application Fee component exists for receipt generation
		if not frappe.db.exists("Fee Component", "Application Fee"):
			fc = frappe.get_doc(
				{
					"doctype": "Fee Component",
					"component_name": "Application Fee",
					"fee_code": "APP-FEE",
					"demand_type": "Academic",
				}
			).insert(ignore_permissions=True, ignore_mandatory=True)
			self._cleanup.append(("Fee Component", fc.name))

		suffix = frappe.generate_hash(length=6).upper()
		existing_ay = frappe.db.get_value("Academic Year", {"is_current_year": 1}, "name") or frappe.db.get_value(
			"Academic Year", {"status": "Active"}, "name"
		)
		if existing_ay:
			self.ay_name = existing_ay
		else:
			self.ay_name = f"AY-DIFF-{suffix}"
			ay = frappe.get_doc(
				{
					"doctype": "Academic Year",
					"academic_year_name": self.ay_name,
					"academic_year_code": self.ay_name,
					"year_start_date": "2091-01-01",
					"year_end_date": "2091-12-31",
					"status": "Active",
					"is_current_year": 0,
				}
			).insert(ignore_permissions=True, ignore_mandatory=True)
			self.ay_name = ay.name
			self._cleanup.append(("Academic Year", ay.name))

		existing_adm_yr = frappe.db.get_value("Admission Year", {"is_active": 1}, "name") or frappe.db.get_value(
			"Admission Year", {}, "name"
		)
		if existing_adm_yr:
			adm_year_name = existing_adm_yr
		else:
			adm_year = frappe.get_doc(
				{
					"doctype": "Admission Year",
					"year": f"2091-{suffix}",
					"admission_year": f"2091-{suffix}",
					"start_date": "2091-01-01",
					"end_date": "2091-12-31",
					"is_active": 1,
				}
			).insert(ignore_permissions=True, ignore_mandatory=True)
			adm_year_name = adm_year.name
			self._cleanup.append(("Admission Year", adm_year.name))

		self.adm_year_name = adm_year_name
		self.campus_name = frappe.db.get_value("Campus", {}, "name")
		if not self.campus_name:
			camp = frappe.get_doc({"doctype": "Campus", "campus_name": f"Campus-{suffix}"}).insert(
				ignore_permissions=True, ignore_mandatory=True
			)
			self.campus_name = camp.name
			self._cleanup.append(("Campus", camp.name))

		prog = frappe.get_doc(
			{
				"doctype": "Programme",
				"program_name": f"Test Law Prog {suffix}",
				"program_code": f"TLP{suffix}",
				"level_of_study": "Undergraduate",
				"status": "Active",
			}
		).insert(ignore_permissions=True, ignore_mandatory=True)
		self.prog_name = prog.name
		self._cleanup.append(("Programme", prog.name))

		for cat_name in ("OBC-NCL", "General"):
			if frappe.db.exists("DocType", "Admission Category") and not frappe.db.exists("Admission Category", cat_name):
				ac = frappe.get_doc({"doctype": "Admission Category", "category_name": cat_name}).insert(
					ignore_permissions=True, ignore_mandatory=True
				)
				self._cleanup.append(("Admission Category", ac.name))

		app_fee = frappe.get_doc(
			{
				"doctype": "Application Fee",
				"name": f"Test App Fee {suffix}",
				"title": f"Test App Fee {suffix}",
				"academic_year": self.ay_name,
				"currency": "INR",
				"status": "Active",
				"application_fee_by_category": [
					{"admission_category": "OBC-NCL", "application_fee": 3000},
					{"admission_category": "General", "application_fee": 3500},
				],
			}
		).insert(ignore_permissions=True, ignore_mandatory=True)
		self.app_fee_name = app_fee.name
		self._cleanup.append(("Application Fee", app_fee.name))

		cycle = frappe.get_doc(
			{
				"doctype": "Admission Cycle",
				"cycle_name": f"Test Cycle {suffix}",
				"admission_year": adm_year_name,
				"academic_year": self.ay_name,
				"program": self.prog_name,
				"status": "Draft",
				"programs": [
					{
						"program": self.prog_name,
						"campus": self.campus_name,
						"application_fee": app_fee.name,
					}
				],
			}
		).insert(ignore_permissions=True, ignore_mandatory=True)
		self.cycle_name = cycle.name
		self._cleanup.append(("Admission Cycle", cycle.name))

		fc_tuition = frappe.get_doc(
			{
				"doctype": "Fee Component",
				"component_name": f"Tuition Differential {suffix}",
				"fee_code": f"TDIFF{suffix}",
				"demand_type": "Academic",
			}
		).insert(ignore_permissions=True, ignore_mandatory=True)
		self.tuition_comp = fc_tuition.name
		self._cleanup.append(("Fee Component", fc_tuition.name))

	def tearDown(self):
		frappe.db.rollback()
		for dt in (
			"Admission Audit Log",
			"Applicant Payment Receipt",
			"SLCM Payment Request",
			"Applicant Fee Assignment",
			"Fee Demand",
			"Student Master",
			"Offer Letter",
			"Applicant",
		):
			# Clean any records created against this cycle/programme/student
			pass

		for dt, name in reversed(self._cleanup):
			if not frappe.db.exists(dt, name):
				continue
			try:
				meta = frappe.get_meta(dt)
				if meta.is_submittable:
					docstatus = frappe.db.get_value(dt, name, "docstatus")
					if docstatus == 1:
						frappe.db.set_value(dt, name, "docstatus", 2)
				frappe.delete_doc(dt, name, force=1, ignore_permissions=True)
			except Exception:
				pass
		frappe.db.commit()
		frappe.set_user(self._orig_user)

	def _create_applicant(self, category="OBC-NCL", fee_amount=3000, status="Draft"):
		h = frappe.generate_hash(length=6)
		app = frappe.get_doc(
			{
				"doctype": "Applicant",
				"candidate_name": f"Diff Candidate {h}",
				"email": f"diff_{h}@example.com",
				"user_id": "Administrator",
				"mobile_number": "+91-9876543210",
				"date_of_birth": "2002-01-15",
				"nationality": "Indian",
				"foriegn_national": "No",
				"whether_scstobc_ncl": category,
				"campus": self.campus_name,
				"program": self.prog_name,
				"program_level": "Undergraduate",
				"admission_cycle": self.cycle_name,
				"academic_year": self.ay_name,
				"class_x_percentage": 85,
				"hsc_percentage": 85,
				"application_fee_amount": fee_amount,
				"application_fee_status": "Pending",
				"status": status,
			}
		)
		app.flags.ignore_mandatory = True
		app.insert(ignore_permissions=True)
		self._cleanup.append(("Applicant", app.name))
		return app

	def _cleanup_applicant_side_records(self, applicant_name):
		for apr in frappe.get_all("Applicant Payment Receipt", filters={"applicant": applicant_name}, pluck="name"):
			self._cleanup.append(("Applicant Payment Receipt", apr))
		for pr in frappe.get_all(
			"SLCM Payment Request", filters={"reference_doctype": "Applicant", "reference_name": applicant_name}, pluck="name"
		):
			self._cleanup.append(("SLCM Payment Request", pr))
		for afa in frappe.get_all("Applicant Fee Assignment", filters={"applicant": applicant_name}, pluck="name"):
			self._cleanup.append(("Applicant Fee Assignment", afa))
		for log in frappe.get_all("Admission Audit Log", filters={"applicant": applicant_name}, pluck="name"):
			self._cleanup.append(("Admission Audit Log", log))
		for rr in frappe.get_all("Refund Request", filters={"applicant": applicant_name}, pluck="name"):
			for rt in frappe.get_all("Refund Transaction", filters={"refund_request": rr}, pluck="name"):
				self._cleanup.append(("Refund Transaction", rt))
			self._cleanup.append(("Refund Request", rr))

	def _create_fee_structure(
		self, obc_amount=3000, gen_amount=3500, conf_amount=3000, applicable="Applicant", student_category=None
	):
		h = frappe.generate_hash(length=5)
		fs = frappe.get_doc(
			{
				"doctype": "Fee Structure",
				"fee_structure_name": f"FS-Diff-{h}",
				"program": self.prog_name,
				"academic_year": self.ay_name,
				"year_no": 1,
				"applicable": applicable,
				"student_category": student_category or "",
				"status": "Active",
				"online_payment": 1,
				"payment_gateway": "Razorpay",
				"is_confirmation_fee_applicable": 1 if applicable == "Applicant" else 0,
				"confirmation_fee_amount": conf_amount if applicable == "Applicant" else 0,
				"deduct_confirmation_fee": 0,
				"fee_components_for_indian": [
					{
						"fee_component": self.tuition_comp,
						"component_name": "Tuition Fee (OBC-NCL)",
						"student_category": "OBC-NCL",
						"amount": obc_amount,
						"total_amount": obc_amount,
					},
					{
						"fee_component": self.tuition_comp,
						"component_name": "Tuition Fee (General)",
						"student_category": "General",
						"amount": gen_amount,
						"total_amount": gen_amount,
					},
				],
			}
		)
		fs.flags.ignore_mandatory = True
		fs.insert(ignore_permissions=True)
		self._cleanup.append(("Fee Structure", fs.name))
		return fs

	def test_application_fee_obc_to_general_differential_online(self):
		"""OBC-NCL 3000 paid -> Category changed to General (3500) -> Razorpay collects only +500 & creates 2nd receipt."""
		uid = frappe.generate_hash(length=6)
		oid1, pid1 = f"order_diff1_{uid}", f"pay_diff1_{uid}"
		oid2, pid2 = f"order_diff2_{uid}", f"pay_diff2_{uid}"
		app = self._create_applicant(category="OBC-NCL", fee_amount=3000, status="Submitted")
		self.addCleanup(self._cleanup_applicant_side_records, app.name)

		# 1. Record initial ₹3,000 online payment via Razorpay
		ctrl1 = _MockGatewayController(order_id=oid1, amount_paise=300000)
		with (
			patch("payments.utils.get_payment_gateway_controller", return_value=ctrl1),
			patch("slcm.api.service.fee_service.get_razorpay_client", return_value=_MockRazorpayClient()),
		):
			order1 = FeeService.create_application_fee_razorpay_order(app.name)
		self.assertEqual(order1["amount"], 300000)

		prs = frappe.get_all(
			"SLCM Payment Request",
			filters={"reference_doctype": "Applicant", "reference_name": app.name},
			fields=["name", "docstatus", "status", "transaction_id", "razorpay_order_id", "amount"],
		)
		self.assertTrue(prs, f"Expected Payment Request for {app.name}, got {prs}")
		self.assertEqual(prs[0].docstatus, 1, f"Expected submitted PR, got {prs}")

		mock_rzp1 = _MockRazorpayClient(
			payment_data={
				"id": pid1,
				"amount": 300000,
				"currency": "INR",
				"order_id": oid1,
				"status": "captured",
			}
		)
		with (
			patch("payments.utils.get_payment_gateway_controller", return_value=ctrl1),
			patch("razorpay.Client", return_value=mock_rzp1),
			patch("slcm.admission.web_form.applicant_form.applicant_form.finalize_paid_application"),
		):
			res1 = FeeService.verify_application_fee_payment(pid1, oid1, "sig1", app.name)
		self.assertEqual(res1.get("status"), "success")

		app.reload()
		self.assertEqual(app.application_fee_status, "Paid")
		self.assertEqual(flt(app.application_fee_paid), 3000.0)
		self.assertEqual(flt(app.application_fee_balance), 0.0)

		# 2. Admin changes category from OBC-NCL to General (fee increases to 3500)
		change_res = change_applicant_category_and_recalculate(
			app.name, "General", "Candidate submitted wrong category"
		)
		self.assertEqual(change_res["old_category"], "OBC-NCL")
		self.assertEqual(change_res["new_category"], "General")
		self.assertEqual(flt(change_res["new_fee"]), 3500.0)
		self.assertEqual(flt(change_res["paid_amount"]), 3000.0)
		self.assertEqual(flt(change_res["balance_due"]), 500.0)
		self.assertEqual(change_res["application_fee_status"], "Partially Paid")

		app.reload()
		self.assertEqual(app.whether_scstobc_ncl, "General")
		self.assertEqual(flt(app.application_fee_amount), 3500.0)
		self.assertEqual(flt(app.application_fee_paid), 3000.0)
		self.assertEqual(flt(app.application_fee_balance), 500.0)
		self.assertEqual(app.application_fee_status, "Partially Paid")

		afa_row = frappe.db.get_value(
			"Applicant Fee Assignment",
			{"applicant": app.name, "fee_type": "Application Fee", "docstatus": ["<", 2]},
			["name", "status", "final_payable_amount", "paid_amount", "outstanding_amount"],
			as_dict=True,
		)
		self.assertIsNotNone(afa_row)
		self.assertEqual(afa_row.status, "Partially Paid")
		self.assertEqual(flt(afa_row.final_payable_amount), 3500.0)
		self.assertEqual(flt(afa_row.paid_amount), 3000.0)
		self.assertEqual(flt(afa_row.outstanding_amount), 500.0)

		# Portal fee details must show only the ₹500 differential
		details = get_application_fee_details(app.name)
		self.assertEqual(flt(details["fee_amount"]), 500.0)
		self.assertEqual(flt(details["total_fee_amount"]), 3500.0)
		self.assertEqual(flt(details["paid_amount"]), 3000.0)
		self.assertEqual(flt(details["balance_amount"]), 500.0)
		self.assertTrue(details["is_partial"])

		# 3. Second Razorpay checkout must charge ₹500 (50000 paise), NOT ₹3,500
		ctrl2 = _MockGatewayController(order_id=oid2, amount_paise=50000)
		with (
			patch("payments.utils.get_payment_gateway_controller", return_value=ctrl2),
			patch("slcm.api.service.fee_service.get_razorpay_client", return_value=_MockRazorpayClient()),
		):
			order2 = FeeService.create_application_fee_razorpay_order(app.name)
		self.assertEqual(order2["amount"], 50000)
		self.assertEqual(flt(order2["payable_amount"]), 500.0)

		mock_rzp2 = _MockRazorpayClient(
			payment_data={
				"id": pid2,
				"amount": 50000,
				"currency": "INR",
				"order_id": oid2,
				"status": "captured",
			}
		)
		with (
			patch("payments.utils.get_payment_gateway_controller", return_value=ctrl2),
			patch("razorpay.Client", return_value=mock_rzp2),
			patch("slcm.admission.web_form.applicant_form.applicant_form.finalize_paid_application"),
		):
			res2 = FeeService.verify_application_fee_payment(pid2, oid2, "sig2", app.name)
		self.assertEqual(res2.get("status"), "success")

		app.reload()
		self.assertEqual(app.application_fee_status, "Paid")
		self.assertEqual(flt(app.application_fee_paid), 3500.0)
		self.assertEqual(flt(app.application_fee_balance), 0.0)

		afa_row2 = frappe.db.get_value(
			"Applicant Fee Assignment", afa_row.name, ["status", "paid_amount", "outstanding_amount"], as_dict=True
		)
		self.assertEqual(afa_row2.status, "Paid")
		self.assertEqual(flt(afa_row2.paid_amount), 3500.0)
		self.assertEqual(flt(afa_row2.outstanding_amount), 0.0)

		receipts = frappe.get_all(
			"Applicant Payment Receipt",
			filters={"applicant": app.name, "docstatus": ["<", 2]},
			fields=["name", "transaction_id", "net_amount", "total_amount"],
			order_by="creation asc",
		)
		self.assertEqual(len(receipts), 2)
		self.assertEqual(sorted(flt(r.net_amount) for r in receipts), [500.0, 3000.0])

	def test_application_fee_offline_differential_and_overpayment(self):
		"""Offline collection of ₹500 differential + reverse category downgrade overpayment reporting."""
		app = self._create_applicant(category="OBC-NCL", fee_amount=3000, status="Draft")
		self.addCleanup(self._cleanup_applicant_side_records, app.name)

		r1 = FeeService.process_application_fee_payment(
			app.name, payment_mode="Cash", reference_number="CASH-001", remarks="Initial OBC fee"
		)
		self.assertTrue(r1)
		app.reload()
		self.assertEqual(app.application_fee_status, "Paid")
		self.assertEqual(flt(app.application_fee_paid), 3000.0)

		change_res = change_applicant_category_and_recalculate(app.name, "General", "Switch to General")
		self.assertEqual(flt(change_res["balance_due"]), 500.0)

		r2 = FeeService.process_application_fee_payment(
			app.name, payment_mode="UPI", reference_number="UPI-DIFF-500", amount=500, remarks="Diff balance"
		)
		self.assertNotEqual(r1, r2)
		app.reload()
		self.assertEqual(app.application_fee_status, "Paid")
		self.assertEqual(flt(app.application_fee_paid), 3500.0)
		self.assertEqual(flt(app.application_fee_balance), 0.0)

		# Downgrade General (3500 paid) back to OBC-NCL (3000): should flag 500 overpaid and keep Paid
		downgrade = change_applicant_category_and_recalculate(app.name, "OBC-NCL", "Reverted category")
		self.assertEqual(flt(downgrade["overpaid_amount"]), 500.0)
		self.assertEqual(flt(downgrade["balance_due"]), 0.0)
		self.assertEqual(downgrade["application_fee_status"], "Paid")

	def test_course_fee_category_change_and_differential_payment(self):
		"""Offer Admission/Course Fee: OBC-NCL 3000 partially paid -> General 3500 -> Razorpay +500 -> Full Fee Paid."""
		app = self._create_applicant(category="OBC-NCL", fee_amount=3000, status="Offer Accepted")
		self.addCleanup(self._cleanup_applicant_side_records, app.name)

		fs = self._create_fee_structure(obc_amount=4000, gen_amount=4500, conf_amount=1000, applicable="Applicant")
		offer = frappe.get_doc(
			{
				"doctype": "Offer Letter",
				"applicant": app.name,
				"candidate_name": app.candidate_name,
				"email": app.email,
				"program": self.prog_name,
				"campus": self.campus_name,
				"admission_cycle": self.cycle_name,
				"admission_year": self.adm_year_name,
				"academic_year": self.ay_name,
				"fee_structure": fs.name,
				"status": "Accepted",
				"payable_amount": 1000,
			}
		)
		offer.flags.ignore_mandatory = True
		offer.insert(ignore_permissions=True)
		self._cleanup.append(("Offer Letter", offer.name))

		def _cleanup_offer_prs():
			for pr in frappe.get_all(
				"SLCM Payment Request", filters={"reference_doctype": "Offer Letter", "reference_name": offer.name}, pluck="name"
			):
				self._cleanup.append(("SLCM Payment Request", pr))

		self.addCleanup(_cleanup_offer_prs)

		# Pay Confirmation Fee (1000) -> auto-creates Admission Fee AFA for OBC-NCL (4000 - 1000 = 3000)
		with patch("slcm.api.service.offer_service.OfferService.update_applicant_status"):
			FeeService.process_fee_payment(offer.name, payment_mode="Cash", reference_number="CONF-1000")

		offer.reload()
		self.assertEqual(offer.status, "Confirmation Fee Paid")
		adm_afa = frappe.db.get_value(
			"Applicant Fee Assignment",
			{"offer_letter": offer.name, "fee_type": "Admission Fee", "docstatus": ["<", 2]},
			["name", "final_payable_amount", "status"],
			as_dict=True,
		)
		self.assertIsNotNone(adm_afa)
		self.assertEqual(flt(adm_afa.final_payable_amount), 3000.0)

		# Suppose candidate pays ₹3,000 towards Course/Admission Fee manually, leaving ₹0 on OBC-NCL
		with patch("slcm.api.service.offer_service.OfferService.update_applicant_status"):
			FeeService.process_fee_payment(offer.name, payment_mode="Cash", reference_number="COURSE-3000", amount=3000)
		offer.reload()
		self.assertEqual(offer.status, "Full Fee Paid")

		# Now category is corrected from OBC-NCL -> General (Course fee becomes ₹3,500; ₹3,000 already paid)
		recalc = recalculate_offer_fee_for_category(
			offer.name, new_category="General", reason="Updated category to General", target_fee_type="Admission Fee"
		)
		self.assertEqual(flt(recalc["outstanding_amount"]), 500.0)

		offer.reload()
		self.assertEqual(offer.status, "Confirmation Fee Paid")
		self.assertEqual(flt(offer.payable_amount), 500.0)

		adm_after = frappe.get_doc("Applicant Fee Assignment", adm_afa.name)
		self.assertEqual(adm_after.status, "Partially Paid")
		self.assertEqual(flt(adm_after.final_payable_amount), 3500.0)
		self.assertEqual(flt(adm_after.paid_amount), 3000.0)
		self.assertEqual(flt(adm_after.outstanding_amount), 500.0)

		# Collect remaining ₹500 via Razorpay verification
		c_uid = frappe.generate_hash(length=5)
		c_oid, c_pid = f"order_course_{c_uid}", f"pay_course_{c_uid}"
		ctrl = _MockGatewayController(order_id=c_oid, amount_paise=50000)
		with (
			patch("payments.utils.get_payment_gateway_controller", return_value=ctrl),
			patch("slcm.api.service.fee_service.get_razorpay_client", return_value=_MockRazorpayClient()),
		):
			order_res = FeeService.create_offer_razorpay_order(offer.name)
		self.assertEqual(order_res["amount"], 50000)

		mock_rzp = _MockRazorpayClient(
			payment_data={
				"id": c_pid,
				"amount": 50000,
				"currency": "INR",
				"order_id": c_oid,
				"status": "captured",
			}
		)
		with (
			patch("payments.utils.get_payment_gateway_controller", return_value=ctrl),
			patch("razorpay.Client", return_value=mock_rzp),
			patch("slcm.api.service.offer_service.OfferService.update_applicant_status"),
		):
			verify_res = FeeService.verify_offer_payment(c_pid, c_oid, "sig_c", offer.name)
		self.assertEqual(verify_res.get("status"), "success")

		offer.reload()
		adm_after.reload()
		self.assertEqual(offer.status, "Full Fee Paid")
		self.assertEqual(adm_after.status, "Paid")
		self.assertEqual(flt(adm_after.paid_amount), 3500.0)
		self.assertEqual(flt(adm_after.outstanding_amount), 0.0)

		adm_receipts = frappe.get_all(
			"Applicant Payment Receipt",
			filters={"offer_letter": offer.name, "fee_type": "Admission Fee", "docstatus": ["<", 2]},
			fields=["net_amount"],
		)
		self.assertEqual(len(adm_receipts), 2)
		self.assertEqual(sorted(flt(r.net_amount) for r in adm_receipts), [500.0, 3000.0])

	def test_confirmation_fee_differential_topup(self):
		"""Confirmation Fee 3000 paid -> updated FS/category raises Confirmation Fee to 3500 -> +500 top-up collected."""
		app = self._create_applicant(category="OBC-NCL", fee_amount=3000, status="Offer Accepted")
		self.addCleanup(self._cleanup_applicant_side_records, app.name)

		fs_obc = self._create_fee_structure(
			obc_amount=3000, gen_amount=3500, conf_amount=3000, applicable="Applicant", student_category="OBC-NCL"
		)
		fs_gen = self._create_fee_structure(
			obc_amount=3500, gen_amount=3500, conf_amount=3500, applicable="Applicant", student_category="General"
		)

		offer = frappe.get_doc(
			{
				"doctype": "Offer Letter",
				"applicant": app.name,
				"candidate_name": app.candidate_name,
				"email": app.email,
				"program": self.prog_name,
				"campus": self.campus_name,
				"admission_cycle": self.cycle_name,
				"admission_year": self.adm_year_name,
				"academic_year": self.ay_name,
				"fee_structure": fs_obc.name,
				"status": "Accepted",
				"payable_amount": 3000,
			}
		)
		offer.flags.ignore_mandatory = True
		offer.insert(ignore_permissions=True)
		self._cleanup.append(("Offer Letter", offer.name))

		# Pay OBC Confirmation Fee (3000)
		with patch("slcm.api.service.offer_service.OfferService.update_applicant_status"):
			r1 = FeeService.process_fee_payment(offer.name, payment_mode="Cash", reference_number="CONF1-3000")
		self.assertTrue(r1)

		conf_afa = frappe.db.get_value(
			"Applicant Fee Assignment",
			{"offer_letter": offer.name, "fee_type": "Confirmation Fee", "docstatus": ["<", 2]},
			"name",
		)

		# Recalculate Confirmation Fee under General Fee Structure (conf_amount=3500)
		res = recalculate_offer_fee_for_category(
			offer.name,
			new_category="General",
			new_fee_structure=fs_gen.name,
			reason="Confirmation fee category change to General",
			target_fee_type="Confirmation Fee",
		)
		self.assertEqual(flt(res["outstanding_amount"]), 500.0)

		conf_doc = frappe.get_doc("Applicant Fee Assignment", conf_afa)
		self.assertEqual(conf_doc.status, "Partially Paid")
		self.assertEqual(flt(conf_doc.paid_amount), 3000.0)
		self.assertEqual(flt(conf_doc.outstanding_amount), 500.0)

		# Collect ₹500 differential Confirmation Fee
		with patch("slcm.api.service.offer_service.OfferService.update_applicant_status"):
			r2 = FeeService.process_fee_payment(
				offer.name, payment_mode="UPI", reference_number="CONF2-500", amount=500
			)
		self.assertNotEqual(r1, r2)

		conf_doc.reload()
		self.assertEqual(conf_doc.status, "Paid")
		self.assertEqual(flt(conf_doc.paid_amount), 3500.0)
		self.assertEqual(flt(conf_doc.outstanding_amount), 0.0)

		conf_receipts = frappe.get_all(
			"Applicant Payment Receipt",
			filters={"offer_letter": offer.name, "fee_type": "Confirmation Fee", "docstatus": ["<", 2]},
			fields=["net_amount"],
		)
		self.assertEqual(len(conf_receipts), 2)
		self.assertEqual(sorted(flt(r.net_amount) for r in conf_receipts), [500.0, 3000.0])

	def test_enrolled_student_category_change_syncs_fee_demand(self):
		"""Enrolled Student quota OBC-NCL -> General updates paid Fee Demand 3000->3500 (Partially Paid, 500 due)."""
		fs_student = self._create_fee_structure(obc_amount=3000, gen_amount=3500, applicable="Student")
		h = frappe.generate_hash(length=5)
		sm = frappe.get_doc(
			{
				"doctype": "Student Master",
				"first_name": f"StudentDiff {h}",
				"email": f"stu_{h}@example.com",
				"nationality": "Indian",
				"quota": "OBC-NCL",
				"programme_of_study": self.prog_name,
				"academic_year": self.ay_name,
				"current_year": "1",
				"fee_structure": fs_student.name,
				"student_status": "Active",
			}
		)
		sm.flags.ignore_mandatory = True
		sm.insert(ignore_permissions=True)
		self._cleanup.append(("Student Master", sm.name))

		demand = frappe.get_doc(
			{
				"doctype": "Fee Demand",
				"student": sm.name,
				"academic_year": self.ay_name,
				"demand_type": "Academic",
				"fee_component": self.tuition_comp,
				"demand_date": today(),
				"due_date": add_days(today(), 15),
				"original_amount": 3000,
				"paid_amount": 3000,
			}
		)
		demand.flags.payment_update = True
		demand.insert(ignore_permissions=True)
		self._cleanup.append(("Fee Demand", demand.name))
		self.assertEqual(demand.status, "Paid")
		self.assertEqual(flt(demand.outstanding_amount), 0.0)

		res = change_student_category_and_sync_demands(
			sm.name, "General", "Student rectified reservation category"
		)
		self.assertEqual(res["new_category"], "General")
		self.assertEqual(len(res["updated_demands"]), 1)
		self.assertEqual(flt(res["total_outstanding"]), 500.0)

		sm.reload()
		demand.reload()
		self.assertEqual(sm.quota, "General")
		self.assertEqual(flt(demand.original_amount), 3500.0)
		self.assertEqual(flt(demand.net_payable), 3500.0)
		self.assertEqual(flt(demand.paid_amount), 3000.0)
		self.assertEqual(flt(demand.outstanding_amount), 500.0)
		self.assertEqual(demand.status, "Partially Paid")

	# ── Overpayment refund (category lowered after payment) ───────────────────

	def _change_category(self, app, category, reason):
		# Fixture applicants skip the portal's mandatory fields; only the fee logic is under test.
		with patch("frappe.model.document.Document._validate_mandatory"):
			return change_applicant_category_and_recalculate(app.name, category, reason)

	def _pay_online(self, app, amount_paise, captured_paise=None):
		"""Create an order for the balance and verify a captured Razorpay payment."""
		uid = frappe.generate_hash(length=6)
		oid, pid = f"order_ovp_{uid}", f"pay_ovp_{uid}"
		ctrl = _MockGatewayController(order_id=oid, amount_paise=amount_paise)
		with (
			patch("payments.utils.get_payment_gateway_controller", return_value=ctrl),
			patch("slcm.api.service.fee_service.get_razorpay_client", return_value=_MockRazorpayClient()),
		):
			FeeService.create_application_fee_razorpay_order(app.name)
		captured = _MockRazorpayClient(
			payment_data={
				"id": pid,
				"amount": captured_paise or amount_paise,
				"currency": "INR",
				"order_id": oid,
				"status": "captured",
			}
		)
		with (
			patch("payments.utils.get_payment_gateway_controller", return_value=ctrl),
			patch("razorpay.Client", return_value=captured),
			patch("slcm.admission.web_form.applicant_form.applicant_form.finalize_paid_application"),
		):
			res = FeeService.verify_application_fee_payment(pid, oid, "sig", app.name)
		self.assertEqual(res.get("status"), "success", res)
		return pid

	def _overpayment_refunds(self, applicant_name, statuses=None):
		filters = {"applicant": applicant_name, "is_overpayment_refund": 1}
		if statuses:
			filters["status"] = ["in", statuses]
		return frappe.get_all(
			"Refund Request",
			filters=filters,
			fields=["name", "status", "refund_amount", "applicant_payment_receipt", "razorpay_payment_id"],
			order_by="creation asc",
		)

	def test_downgrade_after_online_payment_raises_refund_request(self):
		"""General 3500 paid online -> OBC-NCL 3000: stays Paid, 500 excess, Refund Request Under Review."""
		app = self._create_applicant(category="General", fee_amount=3500, status="Submitted")
		self.addCleanup(self._cleanup_applicant_side_records, app.name)
		pid = self._pay_online(app, 350000)

		res = self._change_category(app, "OBC-NCL", "Caste certificate verified")
		self.assertEqual(res["application_fee_status"], "Paid")
		self.assertEqual(flt(res["overpaid_amount"]), 500.0)
		self.assertEqual(len(res["refund_requests"]), 1)

		refund = self._overpayment_refunds(app.name)[0]
		self.assertEqual(refund.status, "Under Review")
		self.assertEqual(flt(refund.refund_amount), 500.0)
		self.assertEqual(refund.razorpay_payment_id, pid)

		app.reload()
		self.assertEqual(app.application_fee_status, "Paid")
		self.assertEqual(flt(app.application_fee_excess), 500.0)
		self.assertEqual(flt(app.application_fee_balance), 0.0)

		details = get_application_fee_details(app.name)
		self.assertTrue(details["can_submit"])
		self.assertEqual(flt(details["excess_amount"]), 500.0)
		self.assertEqual(len(details["refunds"]), 1)

	def test_category_flip_back_cancels_pending_refund(self):
		"""General -> OBC-NCL (refund raised) -> General again: refund superseded, nothing due, nothing to refund."""
		app = self._create_applicant(category="General", fee_amount=3500, status="Submitted")
		self.addCleanup(self._cleanup_applicant_side_records, app.name)
		self._pay_online(app, 350000)

		self._change_category(app, "OBC-NCL", "Certificate submitted")
		back = self._change_category(app, "General", "Certificate found invalid")
		self.assertEqual(flt(back["balance_due"]), 0.0)
		self.assertEqual(flt(back["overpaid_amount"]), 0.0)
		self.assertEqual(back["refund_requests"], [])

		self.assertEqual([r.status for r in self._overpayment_refunds(app.name)], ["Rejected"])
		app.reload()
		self.assertEqual(app.application_fee_status, "Paid")
		self.assertEqual(flt(app.application_fee_excess), 0.0)

	def test_approve_online_refund_calls_razorpay_and_settles_fee(self):
		"""Accounts approves -> Razorpay refund of 500 -> Processed; paid becomes 3000, excess 0."""
		app = self._create_applicant(category="General", fee_amount=3500, status="Submitted")
		self.addCleanup(self._cleanup_applicant_side_records, app.name)
		pid = self._pay_online(app, 350000)
		self._change_category(app, "OBC-NCL", "Certificate verified")
		refund = self._overpayment_refunds(app.name)[0]

		gateway = _MockRefundGateway(paid_paise=350000)
		with (
			patch("slcm.admission_cancel_api.razorpay") as rzp_module,
			patch("slcm.admission_cancel_api.frappe.get_single", return_value=_MockRazorpaySettings()),
			patch("slcm.admission.notification_service.notify_refund_processed") as notify,
		):
			rzp_module.Client.return_value = gateway
			res = approve_overpayment_refund(refund.name)
		self.assertEqual(res["status"], "Success", res)
		self.assertEqual(gateway.refunds, [(pid, 50000)])
		notify.assert_not_called()

		self.assertEqual(frappe.db.get_value("Refund Request", refund.name, "status"), "Processed")
		app.reload()
		self.assertEqual(app.application_fee_status, "Paid")
		self.assertEqual(flt(app.application_fee_paid), 3000.0)
		self.assertEqual(flt(app.application_fee_refunded), 500.0)
		self.assertEqual(flt(app.application_fee_excess), 0.0)
		self.assertTrue(
			frappe.db.exists("Admission Audit Log", {"applicant": app.name, "action": "Application Fee Refunded"})
		)

	def test_offline_refund_split_across_receipts_and_recorded_manually(self):
		"""OBC 3000 + 500 top-up (General) -> SC 2000: 1500 excess split 500 (latest) + 1000; Accounts records both."""
		fee_doc = frappe.get_doc("Application Fee", self.app_fee_name)
		fee_doc.append("application_fee_by_category", {"admission_category": "SC", "application_fee": 2000})
		fee_doc.flags.ignore_mandatory = True
		fee_doc.save(ignore_permissions=True)
		if frappe.db.exists("DocType", "Admission Category") and not frappe.db.exists("Admission Category", "SC"):
			sc = frappe.get_doc({"doctype": "Admission Category", "category_name": "SC"}).insert(
				ignore_permissions=True, ignore_mandatory=True
			)
			self._cleanup.append(("Admission Category", sc.name))

		app = self._create_applicant(category="OBC-NCL", fee_amount=3000, status="Draft")
		self.addCleanup(self._cleanup_applicant_side_records, app.name)
		first = FeeService.process_application_fee_payment(app.name, payment_mode="Cash", reference_number="CASH-OVP-1")
		self._change_category(app, "General", "Not eligible for OBC-NCL")
		second = FeeService.process_application_fee_payment(
			app.name, payment_mode="UPI", reference_number="UPI-OVP-2", amount=500
		)

		res = self._change_category(app, "SC", "SC certificate verified")
		self.assertEqual(flt(res["overpaid_amount"]), 1500.0)
		refunds = self._overpayment_refunds(app.name, ["Under Review"])
		self.assertEqual(
			sorted((r.applicant_payment_receipt, flt(r.refund_amount)) for r in refunds),
			sorted([(second, 500.0), (first, 1000.0)]),
		)

		for r in refunds:
			out = approve_overpayment_refund(r.name)
			self.assertTrue(out.get("manual"), out)
			mark_overpayment_refund_processed(r.name, f"NEFT-{r.name}")

		app.reload()
		self.assertEqual(flt(app.application_fee_paid), 2000.0)
		self.assertEqual(flt(app.application_fee_refunded), 1500.0)
		self.assertEqual(flt(app.application_fee_excess), 0.0)
		self.assertEqual(app.application_fee_status, "Paid")

	def test_payment_captured_above_balance_is_kept_and_refunded(self):
		"""Gateway captures 3500 for a 3000 order: receipt is recorded, 500 surplus goes to a Refund Request."""
		app = self._create_applicant(category="OBC-NCL", fee_amount=3000, status="Submitted")
		self.addCleanup(self._cleanup_applicant_side_records, app.name)
		self._pay_online(app, 300000, captured_paise=350000)

		app.reload()
		self.assertEqual(app.application_fee_status, "Paid")
		self.assertEqual(flt(app.application_fee_excess), 500.0)
		refunds = self._overpayment_refunds(app.name, ["Under Review"])
		self.assertEqual([flt(r.refund_amount) for r in refunds], [500.0])

	def test_only_finance_roles_can_approve_overpayment_refund(self):
		app = self._create_applicant(category="General", fee_amount=3500, status="Submitted")
		self.addCleanup(self._cleanup_applicant_side_records, app.name)
		FeeService.process_application_fee_payment(app.name, payment_mode="Cash", reference_number="CASH-ROLE-1")
		self._change_category(app, "OBC-NCL", "Certificate verified")
		refund = self._overpayment_refunds(app.name)[0]

		frappe.set_user("Guest")
		try:
			with self.assertRaises(frappe.PermissionError):
				approve_overpayment_refund(refund.name)
		finally:
			frappe.set_user("Administrator")
