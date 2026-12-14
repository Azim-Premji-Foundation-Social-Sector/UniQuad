<template>
	<!-- /clat-admission/helpdesk[/<ticket>]: the candidate's questions to the Admissions Office
	     (Helpdesk tickets of the CLAT Admission Team; slcm/admission/clat/helpdesk.py) -->
	<SectionCard :title="title" :description="description">
		<template #header-right>
			<Button v-if="ticket || creating" icon-left="lucide-arrow-left" label="All tickets" @click="back" />
			<Button v-else-if="list.data?.has_email" variant="solid" icon-left="lucide-message-square-plus" label="New ticket" @click="creating = true" />
		</template>

		<!-- one ticket -->
		<template v-if="ticket">
			<ErrorMessage v-if="detail.error" :message="detail.error" />
			<TicketThread v-else-if="detail.data" :ticket="detail.data" :max-files="list.data?.max_files || 3" @replied="detail.reload(); list.reload()" />
			<div v-else class="space-y-2"><Skeleton class="h-16 w-full" /><Skeleton class="h-28 w-full" /></div>
		</template>

		<!-- a new ticket -->
		<NewTicketForm v-else-if="creating && list.data" :issues="list.data.issues" :max-files="list.data.max_files" @created="created" @cancel="creating = false" />

		<!-- the list -->
		<template v-else>
			<ErrorMessage v-if="list.error" :message="list.error" />
			<div v-else-if="!list.data" class="space-y-2"><Skeleton v-for="i in 3" :key="i" class="h-14 w-full" /></div>
			<template v-else>
				<Alert v-if="!list.data.has_email" theme="amber" title="Your record has no email address, so a ticket cannot be raised. Please write to the Admissions Office." class="mb-3" />
				<ul v-if="list.data.tickets.length" class="divide-y divide-outline-gray-1">
					<li v-for="t in list.data.tickets" :key="t.name">
						<RouterLink :to="{ name: 'helpdesk', params: { ticket: t.name } }" class="flex flex-wrap items-center gap-3 rounded-4 px-2 py-3 hover:bg-surface-gray-1">
							<div class="min-w-0 flex-1">
								<p class="truncate text-base-medium text-ink-gray-9">{{ t.subject }}</p>
								<p class="text-sm text-ink-gray-5">#{{ t.name }}<template v-if="t.issue"> · {{ t.issue }}</template> · updated {{ fmtDT(t.updated) }}</p>
							</div>
							<TicketStatus :ticket="t" />
						</RouterLink>
					</li>
				</ul>
				<div v-else class="px-3 py-10 text-center">
					<span class="lucide-inbox mx-auto mb-2 block size-8 text-ink-gray-4" aria-hidden="true" />
					<p class="text-p-sm text-ink-gray-5">You have not raised any tickets yet.</p>
					<Button v-if="list.data.has_email" class="mt-3" icon-left="lucide-message-square-plus" label="Ask a question" @click="creating = true" />
				</div>
			</template>
			<HelpLinks />
		</template>
	</SectionCard>
	<StepFooter />
</template>

<script setup>
import { Alert, Button, ErrorMessage, Skeleton } from "frappe-ui";
import { computed, reactive, ref, watch } from "vue";
import { useRouter } from "vue-router";
import SectionCard from "../components/common/SectionCard.vue";
import StepFooter from "../components/common/StepFooter.vue";
import HelpLinks from "../components/helpdesk/HelpLinks.vue";
import NewTicketForm from "../components/helpdesk/NewTicketForm.vue";
import TicketStatus from "../components/helpdesk/TicketStatus.vue";
import TicketThread from "../components/helpdesk/TicketThread.vue";
import { loadTicket, loadTickets } from "../stores/portal";
import { fmtDT } from "../../shared/clat/format";
import { errorMessage, notify } from "../../shared/clat/notify";

const props = defineProps({ ticket: { type: String, default: "" } }); // from /helpdesk/<ticket>
const router = useRouter();
const creating = ref(false);

/** data / error / reload for one call; an older answer never replaces a newer one */
function loader(fn) {
	let seq = 0;
	const s = reactive({
		data: null,
		error: "",
		async reload() {
			const mine = ++seq;
			s.error = "";
			try {
				const data = await fn();
				if (mine === seq) s.data = data;
			} catch (err) {
				if (mine === seq) s.error = errorMessage(err);
			}
		},
	});
	return s;
}
const list = loader(loadTickets);
const detail = loader(() => loadTicket(props.ticket));
list.reload();
watch(() => props.ticket, (t) => {
	creating.value = false;
	detail.data = null;
	if (t) detail.reload();
}, { immediate: true });

const title = computed(() => (creating.value && !props.ticket ? "Raise a ticket" : "Helpdesk"));
const description = computed(() =>
	props.ticket || creating.value ? "" : "Ask the Admissions Office a question. You get the answer here and by email.",
);

function back() {
	creating.value = false;
	if (props.ticket) router.push({ name: "helpdesk" });
}
function created(name) {
	notify.success(`Ticket #${name} raised. The Admissions Office will reply here and by email.`);
	list.reload();
	router.push({ name: "helpdesk", params: { ticket: String(name) } });
}
</script>
