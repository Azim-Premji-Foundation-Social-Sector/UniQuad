<template>
	<!-- The candidate's University Fee, in Finance's layout (the office's Fees tab shows the same rows) -->
	<FeeTable :rows="rows" />
</template>

<script setup>
import { computed } from "vue";
import FeeTable from "../../../shared/clat/FeeTable.vue";
import { feeRows } from "../../../shared/clat/feeRows";

const props = defineProps({
	fee: { type: Object, required: true }, // get_portal_data → fee
});

const rows = computed(() => {
	const f = props.fee;
	const c = f.components || {};
	const paid = f.status === "Paid";
	return feeRows({
		admission: c.admission_fee || 0,
		tuition: c.tuition_fee || 0,
		confirmation: f.less_confirmation_fee,
		counselling: f.less_counselling_fee,
		housing: f.housing_fee || 0,
		housingText: f.accommodation === "No" ? "Not opted (no Housing Fee)" : "Not chosen yet (answer it on the Application Form)",
		deposit: c.refundable_deposit || 0,
		net: f.net_fee_payable || 0,
		aid: f.less_financial_aid,
		aidTuition: f.aid?.tuition_fee,
		aidHousing: f.aid?.housing_fee,
		paid,
		// paid: the amount paid; not yet: the bank transfers the office accepted so far (part payments)
		received: paid ? f.paid_amount : f.offline?.accepted,
	});
});
</script>
