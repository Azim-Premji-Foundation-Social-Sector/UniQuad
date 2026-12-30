<template>
	<div class="pp-stack">
		<PageTitle title="Entry / exit" description="Every RFID gate swipe recorded for your ward, newest first." />
		<WardBanner eyebrow="Entry and exit history" />

		<div class="pp-card flex flex-wrap items-end gap-2 p-3" role="search">
			<label class="flex min-w-0 flex-[1_1_150px] flex-col gap-1 text-xs font-medium text-ink-gray-6">
				From
				<TextInput v-model="from" type="date" :max="to || undefined" aria-label="From date" />
			</label>
			<label class="flex min-w-0 flex-[1_1_150px] flex-col gap-1 text-xs font-medium text-ink-gray-6">
				To
				<TextInput v-model="to" type="date" :min="from || undefined" aria-label="To date" />
			</label>
			<div class="flex items-center gap-1.5">
				<Button variant="solid" class="pp-btn-brand" label="Apply" :disabled="!dirty" @click="apply" />
				<Button icon="lucide-rotate-ccw" aria-label="Show all dates" tooltip="Show all dates" :disabled="!from && !to && !state.fromDate && !state.toDate" @click="reset" />
			</div>
			<span class="ml-auto text-sm text-ink-gray-6" aria-live="polite">
				Showing <strong class="text-ink-gray-9">{{ state.items.length }}</strong> of {{ state.total }} swipes
			</span>
		</div>

		<PageSkeleton v-if="state.loading && !state.items.length && !state.error" />
		<LoadError v-else-if="state.error && !state.items.length" what="entry and exit records" :error="state.error" :loading="state.loading" @retry="reload" />
		<SectionCard v-else title="Swipes" icon="lucide-contact-round" flush>
			<SwipeList :items="state.items" full />
			<div v-if="state.hasMore || (state.error && state.items.length)" class="flex flex-col items-center gap-2 border-t border-pp-border p-3">
				<p v-if="state.error" class="text-sm text-pp-danger" role="alert">Couldn't load more swipes.</p>
				<Button :label="state.error ? 'Retry' : 'Load more'" icon-left="lucide-chevrons-down" :loading="state.loading" @click="more" />
			</div>
		</SectionCard>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { Button, TextInput } from "frappe-ui";
import PageTitle from "../components/common/PageTitle.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import WardBanner from "../components/common/WardBanner.vue";
import SectionCard from "../components/common/SectionCard.vue";
import SwipeList from "../components/dashboard/SwipeList.vue";
import { useSwipes } from "../composables/useSwipes";

const { state, reload, more, setRange } = useSwipes();
const from = ref("");
const to = ref("");
const dirty = computed(() => from.value !== state.fromDate || to.value !== state.toDate);

function apply() {
	setRange(from.value, to.value);
}
function reset() {
	from.value = to.value = "";
	setRange("", "");
}
</script>
