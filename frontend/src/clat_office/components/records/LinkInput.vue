<template>
	<!-- A Link field: search the linked DocType on the server (frappe.desk.search.search_link) -->
	<Combobox
		v-model="model"
		class="w-full"
		v-model:query="query"
		:options="options"
		:filterable="false"
		:loading="loading"
		:placeholder="placeholder"
		empty-text="No match"
		@focus="firstSearch"
	/>
</template>

<script setup>
import { Combobox } from "frappe-ui";
import { computed, onScopeDispose, ref, watch } from "vue";
import { recordsApi } from "../../services/records";

const props = defineProps({
	doctype: { type: String, required: true },
	placeholder: { type: String, default: "Select" },
});
const model = defineModel({ default: null });
const query = ref("");
const results = ref([]);
const loading = ref(false);
let searched = false;
let seq = 0;
let timer;

async function search(txt) {
	searched = true;
	const mine = ++seq;
	loading.value = true;
	try {
		const rows = await recordsApi.searchLink(props.doctype, txt);
		if (mine === seq) results.value = rows || [];
	} catch {
		if (mine === seq) results.value = [];
	} finally {
		if (mine === seq) loading.value = false;
	}
}

watch(query, (q) => {
	if (!q && !searched) return; // the box only cleared itself on opening the page
	// After a pick the Combobox puts the picked label in the query: list every option again, not
	// only that one, so the next open still offers the others.
	const picked = options.value.find((o) => o.value === model.value);
	const txt = picked && (q === picked.label || q === picked.value) ? "" : q;
	clearTimeout(timer);
	timer = setTimeout(() => search(txt), 250);
});
onScopeDispose(() => clearTimeout(timer)); // left the page before the pause was over

// The list is fetched when the box is first used, not for every link box on the page; a box that
// already has a value needs it at once, to show the value's title.
function firstSearch() {
	if (!searched) search("");
}
watch(model, (v) => v && firstSearch(), { immediate: true });

// Keep the current value selectable even when it isn't in the latest search results.
const options = computed(() => {
	const list = results.value.map((r) => ({ label: r.label || r.value, value: r.value, description: r.description || undefined }));
	if (model.value && !list.some((o) => o.value === model.value)) list.unshift({ label: model.value, value: model.value });
	return list;
});
</script>
