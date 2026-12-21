<template>
	<!-- One ticket, as Helpdesk's customer ticket page: the activity (plain text, never mail HTML)
	     and the reply box on the left, the ticket details on the right -->
	<div class="grid gap-6 lg:grid-cols-[minmax(0,1fr)_18rem]">
		<div class="min-w-0 space-y-4">
			<div class="flex flex-wrap items-center justify-between gap-2">
				<h3 class="text-lg-semibold text-ink-gray-9">Activity</h3>
				<Button v-if="ticket.can_close" icon-left="lucide-circle-check" label="Close ticket" @click="confirmClose" />
			</div>

			<ol>
				<li v-for="(m, i) in ticket.messages" :key="m.id" class="relative flex gap-3 pb-4">
					<!-- the line joining the avatars -->
					<span v-if="i < ticket.messages.length - 1" class="absolute bottom-0 left-3 top-7 w-px bg-outline-gray-2" aria-hidden="true" />
					<Avatar class="relative shrink-0" :label="m.from_office ? 'Admissions Office' : name" size="md" :theme="m.from_office ? 'red' : 'gray'" />
					<div class="min-w-0 flex-1 rounded-6 border p-3" :class="m.from_office ? 'border-outline-gray-2 bg-surface-gray-1' : 'border-outline-gray-1 bg-surface-base'">
						<p class="mb-2 text-sm">
							<b :class="m.from_office ? 'text-clat-accent' : 'text-ink-gray-8'">{{ m.from_office ? m.author : name }}</b>
							<span class="text-ink-gray-5" :title="fmtDT(m.at)"> · {{ timeAgo(m.at) }}</span>
						</p>
						<p class="whitespace-pre-line break-words text-p-base text-ink-gray-8">{{ m.text }}</p>
						<ul v-if="m.files.length" class="mt-2 flex flex-wrap gap-2">
							<li v-for="f in m.files" :key="f.id" class="min-w-0 max-w-full">
								<a class="inline-flex max-w-full items-center gap-1 rounded-4 bg-surface-gray-2 px-2 py-1 text-sm text-ink-gray-8 hover:underline" :href="fileLinks.ticketFile(portal.token, ticket.name, f.id)" target="_blank" rel="noopener noreferrer">
									<span class="lucide-paperclip size-3.5 shrink-0" aria-hidden="true" /><span class="truncate">{{ f.name }}</span>
								</a>
							</li>
						</ul>
					</div>
				</li>
			</ol>

			<template v-if="ticket.can_reply">
				<MessageBox
					v-model="message"
					v-model:files="files"
					:author="name"
					label="Your reply"
					placeholder="Write your reply…"
					submit-label="Send reply"
					:busy="busy"
					:max-files="maxFiles"
					:rows="4"
					@submit="send"
				/>
				<ErrorMessage v-if="error" :message="error" />
			</template>
			<p v-else class="rounded-4 bg-surface-gray-1 px-3 py-2 text-p-sm text-ink-gray-6">This ticket is closed. If you still need help, raise a new ticket.</p>
		</div>

		<aside class="h-fit rounded-6 border border-outline-gray-1 lg:sticky lg:top-4">
			<h3 class="border-b border-outline-gray-1 px-4 py-3 text-base-semibold text-ink-gray-9">Ticket details</h3>
			<dl class="space-y-3 px-4 py-3 text-sm">
				<div v-for="[label, value] in details" :key="label" class="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-2">
					<dt class="text-ink-gray-5">{{ label }}</dt>
					<dd class="break-words text-ink-gray-8">
						<TicketStatus v-if="label === 'Status'" :ticket="ticket" dot />
						<template v-else>{{ value || "-" }}</template>
					</dd>
				</div>
			</dl>
		</aside>
		<FeedbackDialog v-if="ticket.feedback_required" v-model:open="rating" :options="ticket.feedback_options" :submit="closeWithFeedback" />
	</div>
</template>

<script setup>
import { Avatar, Button, ErrorMessage, dialog } from "frappe-ui";
import { computed, ref } from "vue";
import { fileLinks } from "../../services/clat";
import { closeTicket, portal, replyTicket } from "../../stores/portal";
import { fmtDT, timeAgo } from "../../../shared/clat/format";
import { errorMessage, notify } from "../../../shared/clat/notify";
import FeedbackDialog from "./FeedbackDialog.vue";
import MessageBox from "./MessageBox.vue";
import TicketStatus from "./TicketStatus.vue";

const props = defineProps({
	ticket: { type: Object, required: true },
	maxFiles: { type: Number, default: 3 },
});
const emit = defineEmits(["changed"]);
const message = ref("");
const files = ref([]);
const busy = ref(false);
const error = ref("");
const rating = ref(false); // the feedback dialog

const name = computed(() => portal.state?.profile?.candidate_name || "You");
const details = computed(() => [
	["Ticket ID", `#${props.ticket.name}`],
	["Status", ""],
	["Topic", props.ticket.issue],
	["Team", props.ticket.team],
	["Raised", fmtDT(props.ticket.created)],
	["Last updated", fmtDT(props.ticket.updated)],
]);

async function send() {
	error.value = "";
	busy.value = true;
	try {
		await replyTicket(props.ticket.name, message.value.trim(), files.value);
		message.value = "";
		files.value = [];
		notify.success("Your reply was sent.");
		emit("changed");
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		busy.value = false;
	}
}

async function closeWithFeedback(feedback) {
	await closeTicket(props.ticket.name, feedback);
	notify.success(`Ticket #${props.ticket.name} closed. Thank you for the feedback.`);
	emit("changed");
}

function confirmClose() {
	// answered and Helpdesk wants a rating: ask for it (as Helpdesk's customer portal)
	if (props.ticket.feedback_required) {
		rating.value = true;
		return;
	}
	const answered = props.ticket.messages.some((m) => m.from_office);
	dialog.confirm({
		title: "Close this ticket?",
		message: answered
			? "Close it if your question is answered. You cannot reply to a closed ticket, but you can raise a new one."
			: "The Admissions Office has not replied yet. Close it only if you no longer need help.",
		icon: "lucide-circle-check",
		confirmLabel: "Close ticket",
		onConfirm: async () => {
			try {
				await closeTicket(props.ticket.name);
			} catch (err) {
				throw new Error(errorMessage(err)); // shown in the dialog, which stays open
			}
			notify.success(`Ticket #${props.ticket.name} closed.`);
			emit("changed");
		},
	});
}
</script>
