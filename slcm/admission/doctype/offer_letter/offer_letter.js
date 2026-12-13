// Copyright (c) 2026, TFSS and contributors
// For license information, please see license.txt

frappe.ui.form.on("Offer Letter", {

    refresh(frm) {

        // Disable past dates in the datepicker for offer_expiry_date
        frm.fields_dict.payment_deadline.datepicker.update({
            minDate: new Date(frappe.datetime.get_today())
        });
        frm.fields_dict.offer_acceptance_deadline.datepicker.update({
            minDate: new Date(frappe.datetime.get_today())
        });
        frm.fields_dict.confirmation_fee_deadline.datepicker.update({
            minDate: new Date(frappe.datetime.get_today())
        });

        if (frm.doc.rendered_content) {
            // Force the field to display as rendered HTML instead of an editor or raw code
            frm.set_df_property('rendered_content', 'fieldtype', 'HTML');
            frm.set_df_property('rendered_content', 'options', frm.doc.rendered_content);
        }

        if (frm.doc.status === "Issued") {
            frm.add_custom_button(__('Send Reminder'), function () {
                const offers = [{
                    name: frm.doc.name,
                    applicant_name: frm.doc.applicant,
                    program: frm.doc.program,
                    payment_deadline: frm.doc.payment_deadline
                }];

                frappe.require('offer_letter_list.js', () => {
                    slcm.utils.show_offer_reminder_dialog(offers);
                });
            });
        }

        if (["Draft", "Issued"].includes(frm.doc.status) && frm.doc.fee_structure) {
            frm.add_custom_button(__('Sync Fee Amount'), function () {
                frappe.call({
                    method: "sync_fee_amount",
                    doc: frm.doc,
                    freeze: true,
                    freeze_message: __("Syncing Fee Amount..."),
                    callback: function(r) {
                        if (!r.exc) {
                            if (r.message) {
                                frappe.msgprint(__('Fee Amount Synced Successfully'));
                                frm.reload_doc();
                            } else {
                                frappe.msgprint(__('Fee Amount is already up to date.'));
                            }
                        }
                    }
                });
            },);
        }

        frm.fields_dict.accepted_on.datepicker.update({
            minDate: new Date(frappe.datetime.get_today()),
        });
        
        ['offer_acceptance_deadline', 'confirmation_fee_deadline', 'payment_deadline'].forEach(field => {
            if (frm.fields_dict[field] && frm.fields_dict[field].datepicker) {
                frm.fields_dict[field].datepicker.update({
                    minDate: new Date(frappe.datetime.get_today()),
                });
            }
        });

        if (!frm.doc.__islocal && !["Rejected", "Expired", "Withdrawn"].includes(frm.doc.status)) {
            frm.add_custom_button(__('Change Category / Recalculate Fee'), function () {
                frappe.db.get_value('Applicant', frm.doc.applicant, 'whether_scstobc_ncl', (app) => {
                    const currentCat = (app && app.whether_scstobc_ncl) || '';
                    let d = new frappe.ui.Dialog({
                        title: __('Change Category & Recalculate Offer Fee'),
                        fields: [
                            {
                                fieldtype: 'HTML',
                                fieldname: 'offer_fee_summary',
                                options: `
                                    <div style="padding:10px 12px;border-radius:8px;background:var(--subtle-fg);border:1px solid var(--border-color);margin-bottom:8px;font-size:13px;">
                                        <strong>${__('Current Category')}:</strong> ${frappe.utils.escape_html(currentCat || __('Unset'))} &nbsp;|&nbsp;
                                        <strong>${__('Fee Structure')}:</strong> ${frappe.utils.escape_html(frm.doc.fee_structure || __('None'))} &nbsp;|&nbsp;
                                        <strong>${__('Current Balance')}:</strong> ${format_currency(frm.doc.payable_amount || 0)}
                                    </div>
                                `
                            },
                            {
                                label: __('New Category'),
                                fieldname: 'new_category',
                                fieldtype: 'Select',
                                options: '\nGeneral\nOBC-NCL\nOBC\nSC\nST\nEWS\nOther',
                                default: currentCat
                            },
                            {
                                label: __('Fee Structure (Optional Override)'),
                                fieldname: 'new_fee_structure',
                                fieldtype: 'Link',
                                options: 'Fee Structure',
                                default: frm.doc.fee_structure,
                                get_query: () => ({ filters: { program: frm.doc.program, status: 'Active' } })
                            },
                            {
                                label: __('Fee Stage to Recalculate'),
                                fieldname: 'target_fee_type',
                                fieldtype: 'Select',
                                options: '\nConfirmation Fee\nAdmission Fee',
                                default: ''
                            },
                            {
                                label: __('Reason for Recalculation'),
                                fieldname: 'reason',
                                fieldtype: 'Small Text',
                                reqd: 1
                            }
                        ],
                        primary_action_label: __('Recalculate Offer Fee'),
                        primary_action(values) {
                            frappe.call({
                                method: 'slcm.api.service.fee_service.recalculate_offer_fee_for_category',
                                args: {
                                    offer_name: frm.doc.name,
                                    new_category: values.new_category || null,
                                    new_fee_structure: values.new_fee_structure || null,
                                    reason: values.reason,
                                    target_fee_type: values.target_fee_type || null
                                },
                                freeze: true,
                                freeze_message: __('Recalculating Offer Fee...'),
                                callback: function (r) {
                                    if (!r.exc && r.message) {
                                        d.hide();
                                        const res = r.message;
                                        let msg = __('Category: <b>{0}</b> &rarr; <b>{1}</b><br>Remaining Balance Due: <b>{2}</b>', [
                                            frappe.utils.escape_html(res.old_category || 'Unset'),
                                            frappe.utils.escape_html(res.new_category || 'Unset'),
                                            format_currency(res.outstanding_amount || 0)
                                        ]);
                                        if (res.overpaid_amount > 0) {
                                            msg += `<br><span style="color:#c53030;">${__('Overpayment detected: {0} (handle via Refund Request).', [format_currency(res.overpaid_amount)])}</span>`;
                                        }
                                        frappe.msgprint({
                                            title: __('Offer Fee Recalculated'),
                                            message: msg,
                                            indicator: res.outstanding_amount > 0 ? 'orange' : 'green'
                                        });
                                        frm.reload_doc();
                                    }
                                }
                            });
                        }
                    });
                    d.show();
                });
            }, __('Actions'));
        }

        if (["Accepted", "Confirmation Fee Paid"].includes(frm.doc.status) || flt(frm.doc.payable_amount) > 0) {
            if (!["Draft", "Issued", "Rejected", "Expired", "Withdrawn"].includes(frm.doc.status)) {
                frm.add_custom_button(__('Record Manual Payment'), function () {
                    const defaultAmt = flt(frm.doc.payable_amount || 0);
                    let d = new frappe.ui.Dialog({
                        title: __('Record Manual Payment'),
                        fields: [
                            {
                                label: __('Amount to Collect'),
                                fieldname: 'amount',
                                fieldtype: 'Currency',
                                default: defaultAmt,
                                reqd: 1
                            },
                            {
                                label: __('Payment Mode'),
                                fieldname: 'payment_mode',
                                fieldtype: 'Select',
                                options: 'Cash\nCheque\nUPI\nQR Code\nBank Transfer\nDemand Draft',
                                default: 'Cash',
                                reqd: 1
                            },
                            {
                                label: __('Reference No / TXN ID'),
                                fieldname: 'transaction_id',
                                fieldtype: 'Data',
                                depends_on: 'eval:doc.payment_mode !== "Cash"'
                            },
                            {
                                label: __('Bank Name'),
                                fieldname: 'bank_name',
                                fieldtype: 'Data',
                                depends_on: 'eval:["Cheque", "Bank Transfer", "Demand Draft"].includes(doc.payment_mode)'
                            },
                            {
                                label: __('Cheque Number'),
                                fieldname: 'cheque_number',
                                fieldtype: 'Data',
                                depends_on: 'eval:doc.payment_mode === "Cheque"'
                            },
                            {
                                label: __('Cheque Date'),
                                fieldname: 'cheque_date',
                                fieldtype: 'Date',
                                depends_on: 'eval:doc.payment_mode === "Cheque"'
                            },
                            {
                                label: __('UPI ID'),
                                fieldname: 'upi_id',
                                fieldtype: 'Data',
                                depends_on: 'eval:["UPI", "QR Code"].includes(doc.payment_mode)'
                            },
                            {
                                label: __('Remarks'),
                                fieldname: 'remarks',
                                fieldtype: 'Small Text'
                            }
                        ],
                        primary_action_label: __('Submit Payment'),
                        primary_action(values) {
                            const payAmt = flt(values.amount) > 0 ? flt(values.amount) : defaultAmt;
                            frappe.confirm(__('Are you sure you want to record this {0} payment of {1}?', [values.payment_mode, format_currency(payAmt)]), () => {
                                frappe.call({
                                    method: 'slcm.api.service.fee_service.process_fee_payment',
                                    args: {
                                        offer_name: frm.doc.name,
                                        payment_mode: values.payment_mode,
                                        reference_number: values.transaction_id,
                                        bank_name: values.bank_name,
                                        cheque_number: values.cheque_number,
                                        cheque_date: values.cheque_date,
                                        upi_id: values.upi_id,
                                        remarks: values.remarks,
                                        amount: payAmt
                                    },
                                    freeze: true,
                                    freeze_message: __("Recording Payment..."),
                                    callback: function (r) {
                                        if (r.message && !r.exc) {
                                            d.hide();
                                            frappe.msgprint({
                                                title: __('Payment Status'),
                                                message: __('Payment recorded successfully. Receipt <b>{0}</b> has been generated.', [r.message]),
                                                indicator: 'green'
                                            });
                                            frm.reload_doc();
                                        }
                                    }
                                });
                            });
                        }
                    });
                    d.show();
                }, __('Actions'));
            }
        }

        if (frm.doc.status === "Payment Completed") {
            frm.add_custom_button(__('Cancel Admission'), function () {
                frappe.model.with_doctype('Admission Cancellation', () => {
                    let new_doc = frappe.model.get_new_doc('Admission Cancellation');
                    new_doc.applicant = frm.doc.applicant;
                    new_doc.offer = frm.doc.name;
                    new_doc.campus = frm.doc.campus;
                    new_doc.program = frm.doc.program;
                    // Fetch payment request linked to this offer
                    frappe.db.get_value('Fee Payment', { fee_invoice: frm.doc.fee_invoice, status: 'Submitted' }, 'name', (p) => {
                        if (p && p.name) {
                            new_doc.payment_request = p.name;
                        }
                        frappe.set_route('Form', 'Admission Cancellation', new_doc.name);
                    });
                });
            }, __('Actions'));
        }
    },

    validate(frm) {
        let today = frappe.datetime.get_today();
        // Ensure payment_deadline is not in the past during validation
        if (frm.doc.payment_deadline && frm.doc.payment_deadline < today) {
            if (frm.is_new() || frm.is_dirty('payment_deadline')) {
                frappe.throw(__('Payment Deadline cannot be in the past. Please select a future date or today.'));
            }
        }
        // if (frm.doc.offer_acceptance_deadline && frm.doc.offer_acceptance_deadline < today) {
        //     if (frm.is_new() || frm.is_dirty('offer_acceptance_deadline')) {
        //         frappe.throw(__('Offer Acceptance Deadline cannot be in the past. Please select a future date or today.'));
        //     }
        // }
        if (frm.doc.confirmation_fee_deadline && frm.doc.confirmation_fee_deadline < today) {
            if (frm.is_new() || frm.is_dirty('confirmation_fee_deadline')) {
                frappe.throw(__('Confirmation Fee Deadline cannot be in the past. Please select a future date or today.'));
            }
        }
    }
});



