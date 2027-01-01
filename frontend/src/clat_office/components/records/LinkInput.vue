<template>
	<!-- A Link field: search the linked DocType on the server (frappe.desk.search.search_link) -->
	<Combobox
		v-model="model"
		class="w-full"
		v-model:query="query"
		:options="options"
		:filterable="false"
		:loading="links.loading"
		:placeholder="placeholder"
		empty-text="No match"
		@focus="firstSearch"
	/>
</template>

<script setup>
import { Combobox } from "frappe-ui";
import { computed, onScopeDispose, ref, watch } from "vue";
import { useLinkSearch } from "../../composables/useLinkSearch";

const props = defineProps({
	doctype: { type: String, required: true },
	placeholder: { type: String, default: "Select" },
});
const model = defineModel({ default: null });
const query = ref("");
const links = useLinkSearch(() => props.doctype);
let timer;

watch(query, (q) => {
	if (!q && !links.started) return; // the box only cleared itself on opening the page
	// After a pick the Combobox puts the picked label in the query: list every option again, not
	// only that one, so the next open still offers the others.
	const picked = options.value.find((o) => o.value === model.value);
	const txt = picked && (q === picked.label || q === picked.value) ? "" : q;
	clearTimeout(timer);
	timer = setTimeout(() => links.search(txt), 250);
});
onScopeDispose(() => clearTimeout(timer)); // left the page before the pause was over

// The list is fetched when the box is first used, not for every link box on the page; a box that
// already has a value needs it at once, to show the value's title.
function firstSearch() {
	if (!links.started) links.search("");
}
watch(model, (v) => v && firstSearch(), { immediate: true });

// Keep the current value selectable even when it isn't in the latest search results.
const options = computed(() => {
	const list = [...links.results];
	if (model.value && !list.some((o) => o.value === model.value)) list.unshift({ label: model.value, value: model.value });
	return list;
});
</script>
