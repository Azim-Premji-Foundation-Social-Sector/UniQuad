<template>
	<!-- One ticket: the conversation (plain text, never mail HTML) and the reply box -->
	<div class="space-y-4">
		<div class="flex flex-wrap items-start justify-between gap-2">
			<div class="min-w-0">
				<p class="text-sm text-ink-gray-5">Ticket #{{ ticket.name }}<template v-if="ticket.issue"> · {{ ticket.issue }}</template> · raised {{ fmtDT(ticket.created) }}</p>
				<h3 class="mt-0.5 break-words text-lg-semibold text-ink-gray-9">{{ ticket.subject }}</h3>
			</div>
			<TicketStatus :ticket="ticket" />
		</div>
		<ol class="space-y-3">
			<li v-for="m in ticket.messages" :key="m.id" class="rounded-6 border p-3" :class="m.from_office ? 'border-outline-gray-2 bg-surface-gray-1' : 'border-outline-gray-1 bg-surface-base'">
				<div class="mb-1 flex flex-wrap items-center justify-between gap-2 text-sm">
					<b :class="m.from_office ? 'text-clat-accent' : 'text-ink-gray-8'">{{ m.author }}</b>
					<span class="text-ink-gray-5">{{ fmtDT(m.at) }}</span>
				</div>
				<p class="whitespace-pre-line break-words text-p-base text-ink-gray-8">{{ m.text }}</p>
				<ul v-if="m.files.length" class="mt-2 flex flex-wrap gap-2">
					<li v-for="f in m.files" :key="f.id">
						<a class="inline-flex items-center gap-1 rounded-4 bg-surface-gray-2 px-2 py-1 text-sm text-ink-gray-8 hover:underline" :href="fileLinks.ticketFile(portal.token, ticket.name, f.id)" target="_blank" rel="noopener noreferrer">
							<span class="lucide-paperclip size-3.5" aria-hidden="true" />{{ f.name }}
						</a>
					</li>
				</ul>
			</li>
		</ol>
		<form v-if="ticket.can_reply" class="space-y-3 border-t border-outline-gray-1 pt-4" @submit.prevent="send">
			<FormControl v-model="message" type="textarea" label="Your reply" :rows="4" :maxlength="5000" placeholder="Write your reply…" />
			<FilePicker v-model="files" :max="maxFiles" :disabled="busy" />
			<ErrorMessage v-if="error" :message="error" />
			<Button type="submit" variant="solid" icon-left="lucide-send" label="Send reply" :loading="busy" :disabled="!message.trim()" />
		</form>
		<p v-else class="rounded-4 bg-surface-gray-1 px-3 py-2 text-p-sm text-ink-gray-6">This ticket is closed. If you still need help, raise a new ticket.</p>
	</div>
</template>

<script setup>
import { Button, ErrorMessage, FormControl } from "frappe-ui";
import { ref } from "vue";
import { fileLinks } from "../../services/clat";
import { portal, replyTicket } from "../../stores/portal";
import { fmtDT } from "../../../shared/clat/format";
import { errorMessage, notify } from "../../../shared/clat/notify";
import FilePicker from "./FilePicker.vue";
import TicketStatus from "./TicketStatus.vue";

const props = defineProps({
	ticket: { type: Object, required: true },
	maxFiles: { type: Number, default: 3 },
});
const emit = defineEmits(["replied"]);
const message = ref("");
const files = ref([]);
const busy = ref(false);
const error = ref("");

async function send() {
	error.value = "";
	busy.value = true;
	try {
		await replyTicket(props.ticket.name, message.value.trim(), files.value);
		message.value = "";
		files.value = [];
		notify.success("Your reply was sent.");
		emit("replied");
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		busy.value = false;
	}
}
</script>
