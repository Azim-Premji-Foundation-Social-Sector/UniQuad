<template>
	<!-- The inputs one candidate / bulk action takes (names as the server's BULK_PARAMS) -->
	<div class="space-y-3">
		<template v-if="action === 'schedule_interview'">
			<FormControl v-model="values.interview_date" type="date" label="Interview date" required />
			<div class="grid grid-cols-2 gap-3">
				<FormControl v-model="values.interview_start_time" type="time" label="From" />
				<FormControl v-model="values.interview_end_time" type="time" label="To" />
			</div>
			<FormControl v-model="values.meeting_link" label="Meeting link (https://...)" />
			<div class="grid grid-cols-2 gap-3">
				<FormControl v-model="values.meeting_id" label="Meeting ID" />
				<FormControl v-model="values.meeting_passcode" label="Passcode" />
			</div>
		</template>
		<template v-if="action === 'request_documents'">
			<FormControl v-model="values.deficiency_details" type="textarea" label="What is wrong (the candidate sees this)" :rows="5" />
			<FormControl v-model="values.correction_deadline" type="datetime-local" label="Correct by" />
		</template>
		<FormControl v-if="['mark_confirmation_fee', 'mark_provisionally_accepted'].includes(action)" v-model="values.paid_on" type="date" label="Consortium fee paid on" description="Leave empty for today." />
		<template v-if="action === 'close'">
			<FormControl v-model="values.outcome" type="select" label="Outcome" :options="['Withdrawn', 'Cancelled', 'Rejected']" required />
			<FormControl v-model="values.reason" type="textarea" label="Reason" required />
		</template>
		<FormControl v-if="action === 'resend_mail'" v-model="values.mail_type" type="select" label="Mail" :options="session.boot.mail_types" required />
		<FormControl v-if="mails.includes(action)" v-model="values.send_mail" type="checkbox" :label="action === 'close' ? 'Send the cancellation mail' : 'Send the mail to the candidate'" />
	</div>
</template>

<script setup>
import { FormControl } from "frappe-ui";
import { session } from "../../stores/session";

defineProps({ action: { type: String, required: true } });
const values = defineModel({ type: Object, required: true });
const mails = ["schedule_interview", "request_documents", "close"];
</script>
