<template>
	<!-- /clat-admission/helpdesk[/new|/<ticket>]: the candidate's questions to the Admissions Office
	     (Helpdesk tickets of the CLAT Admission Team; slcm/admission/clat/helpdesk.py), laid out as
	     the Helpdesk customer portal the NLSAT portal shows -->
	<SectionCard :description="description">
		<template #title>
			<!-- a span, not <nav>: a landmark inside the heading would leave it without a name -->
			<span class="flex min-w-0 items-center gap-1.5">
				<RouterLink v-if="ticket" :to="{ name: 'helpdesk' }" class="text-ink-gray-5 hover:text-ink-gray-8">Helpdesk</RouterLink>
				<span v-else>Helpdesk</span>
				<template v-if="ticket">
					<span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-4" aria-hidden="true" />
					<span class="truncate" aria-current="page">{{ crumb }}</span>
				</template>
			</span>
		</template>
		<template #header-right>
			<Button v-if="ticket" icon-left="lucide-arrow-left" label="All tickets" :route="{ name: 'helpdesk' }" />
			<Button v-else-if="list.data?.has_email" variant="solid" icon-left="lucide-plus" label="New ticket" :route="{ name: 'helpdesk', params: { ticket: 'new' } }" />
		</template>

		<!-- a new ticket -->
		<template v-if="creating">
			<ErrorMessage v-if="list.error" :message="list.error" />
			<Alert v-else-if="list.data && !list.data.has_email" theme="amber" title="Your record has no email address, so a ticket cannot be raised. Please write to the Admissions Office." />
			<NewTicketForm v-else-if="list.data" :issues="list.data.issues" :max-files="list.data.max_files" @created="created" />
			<div v-else class="space-y-2"><Skeleton class="h-16 w-full" /><Skeleton class="h-40 w-full" /></div>
		</template>

		<!-- one ticket -->
		<template v-else-if="ticket">
			<ErrorMessage v-if="detail.error" :message="detail.error" />
			<TicketView v-else-if="detail.data" :ticket="detail.data" :max-files="list.data?.max_files || 3" @changed="changed" />
			<div v-else class="space-y-2"><Skeleton class="h-16 w-full" /><Skeleton class="h-28 w-full" /></div>
		</template>

		<!-- the list -->
		<template v-else>
			<ErrorMessage v-if="list.error" :message="list.error" />
			<div v-else-if="!list.data" class="space-y-2"><Skeleton v-for="i in 3" :key="i" class="h-12 w-full" /></div>
			<template v-else>
				<Alert v-if="!list.data.has_email" theme="amber" title="Your record has no email address, so a ticket cannot be raised. Please write to the Admissions Office." class="mb-3" />
				<TicketList :tickets="list.data.tickets" :can-create="list.data.has_email" :loading="list.loading" @new="router.push(NEW)" @refresh="list.reload()" />
			</template>
			<HelpLinks />
		</template>
	</SectionCard>
	<StepFooter />
</template>

<script setup>
import { Alert, Button, ErrorMessage, Skeleton } from "frappe-ui";
import { computed, reactive, watch } from "vue";
import { useRouter } from "vue-router";
import SectionCard from "../components/common/SectionCard.vue";
import StepFooter from "../components/common/StepFooter.vue";
import HelpLinks from "../components/helpdesk/HelpLinks.vue";
import NewTicketForm from "../components/helpdesk/NewTicketForm.vue";
import TicketList from "../components/helpdesk/TicketList.vue";
import TicketView from "../components/helpdesk/TicketView.vue";
import { loadTicket, loadTickets } from "../stores/portal";
import { errorMessage, notify } from "../../shared/clat/notify";

const props = defineProps({ ticket: { type: String, default: "" } }); // /helpdesk/new or /helpdesk/<ticket>
const router = useRouter();
const NEW = { name: "helpdesk", params: { ticket: "new" } };
const creating = computed(() => props.ticket === "new");
const ticketName = computed(() => (props.ticket && !creating.value ? props.ticket : ""));

/** data / error / loading / reload for one call; an older answer never replaces a newer one */
function loader(fn) {
	let seq = 0;
	const s = reactive({
		data: null,
		error: "",
		loading: false,
		async reload() {
			const mine = ++seq;
			s.error = "";
			s.loading = true;
			try {
				const data = await fn();
				if (mine === seq) s.data = data;
			} catch (err) {
				if (mine === seq) s.error = errorMessage(err);
			} finally {
				if (mine === seq) s.loading = false;
			}
		},
	});
	return s;
}
const list = loader(loadTickets);
const detail = loader(() => loadTicket(ticketName.value));
list.reload();
watch(ticketName, (t) => {
	detail.data = null;
	detail.error = "";
	if (t) detail.reload();
}, { immediate: true });

const crumb = computed(() => (creating.value ? "New ticket" : detail.data?.subject || `#${props.ticket}`));
const description = computed(() =>
	props.ticket ? "" : "Ask the Admissions Office a question. You get the answer here and by email.",
);

function created(name) {
	notify.success(`Ticket #${name} raised. The Admissions Office will reply here and by email.`);
	list.reload();
	router.push({ name: "helpdesk", params: { ticket: String(name) } });
}
function changed() {
	detail.reload();
	list.reload();
}
</script>
