<template>
	<!-- White menu as in Pathways: the active page has a pale maroon fill and a maroon bar on the left.
	     Collapses to icons (labels as tooltips) on desktop; full width in the phone drawer. -->
	<nav class="flex h-full flex-col bg-surface-base py-3" :class="expanded ? 'w-60 px-3' : 'w-16 px-2.5'" aria-label="Main menu">
		<p v-if="expanded && session.boot.verifier_scoped" class="mb-2 rounded-md bg-surface-amber-1 px-2.5 py-2 text-xs text-ink-amber-4">You see only the candidates assigned to you.</p>
		<div class="flex flex-1 flex-col gap-1 overflow-y-auto overflow-x-hidden">
			<template v-for="(item, i) in items" :key="item.key">
				<div v-if="i && item.group !== items[i - 1].group" class="mx-2 my-1.5 border-t border-outline-gray-1" aria-hidden="true" />
				<Tooltip :text="item.label" placement="right" :disabled="expanded">
					<RouterLink
						:to="item.to"
						:aria-current="isActive(item) ? 'page' : undefined"
						:aria-label="expanded ? undefined : item.label"
						class="relative flex h-10 w-full items-center rounded-lg text-sm outline-none transition-colors focus-visible:ring-2 focus-visible:ring-clat-accent/40"
						:class="[expanded ? 'gap-3 px-3' : 'justify-center', isActive(item) ? 'bg-clat-accent-soft font-semibold text-clat-accent' : 'text-ink-gray-7 hover:bg-surface-gray-2 hover:text-ink-gray-9']"
						@click="emit('navigate')"
						@pointerenter="warm(item)"
						@focus="warm(item)"
					>
						<span v-if="isActive(item)" class="absolute inset-y-1.5 left-0 w-[3px] rounded-r-full bg-clat-accent" aria-hidden="true" />
						<span :class="[item.icon, 'size-[18px] shrink-0']" aria-hidden="true" />
						<span v-if="expanded" class="truncate">{{ item.label }}</span>
					</RouterLink>
				</Tooltip>
			</template>
		</div>
		<div v-if="collapsible" class="mt-2 border-t border-outline-gray-1 pt-2">
			<button
				type="button"
				class="flex h-10 w-full items-center rounded-lg text-sm text-ink-gray-6 hover:bg-surface-gray-2 hover:text-ink-gray-9"
				:class="expanded ? 'gap-3 px-3' : 'justify-center'"
				:aria-expanded="expanded"
				:aria-label="expanded ? 'Collapse menu' : 'Expand menu'"
				@click="expanded = !expanded"
			>
				<span :class="[expanded ? 'lucide-chevrons-left' : 'lucide-chevrons-right', 'size-[18px]']" aria-hidden="true" />
				<span v-if="expanded">Collapse</span>
			</button>
		</div>
	</nav>
</template>

<script setup>
import { Tooltip } from "frappe-ui";
import { computed } from "vue";
import { useRoute } from "vue-router";
import { REPORTS, SECTIONS } from "../config/sections";
import { nav } from "../router";
import { loadMeta } from "../stores/meta";
import { session } from "../stores/session";

defineProps({ collapsible: { type: Boolean, default: false } });
const emit = defineEmits(["navigate"]);
const expanded = defineModel("expanded", { type: Boolean, default: true });
const current = useRoute();
// the clicked item is marked at once, before its page has loaded
const route = computed(() => nav.to || current);

// Only the areas the user may read (office.get_boot → records / reports); the server checks again.
const items = computed(() => {
	const allowed = session.boot.records || {};
	const sections = SECTIONS.filter((s) => s.always || (s.can ? session.boot.can?.[s.can] : allowed[s.key])).map((s) => ({
		...s,
		to: s.route || { name: "records", params: { recordKey: s.key } },
	}));
	// one Reports module: its home page lists the reports the user may run
	const reports = REPORTS.some((r) => (session.boot.reports || []).includes(r.name))
		? [{ key: "reports", group: "Reports", label: "Reports", icon: "lucide-chart-no-axes-combined", to: { name: "reports" }, match: ["reports", "report"] }]
		: [];
	return [...sections.filter((s) => s.group === "Admissions"), ...reports, ...sections.filter((s) => s.group !== "Admissions")];
});

function isActive(item) {
	const { name, params } = route.value;
	if (item.match) return item.match.includes(name);
	if (item.route) return name === item.route.name;
	return ["records", "record"].includes(name) && params.recordKey === item.key;
}

// Pointing at a list fetches its columns, so the click only waits for the rows (kept in stores/meta)
function warm(item) {
	if (item.to.name === "records") loadMeta(item.key).catch(() => {}); // the page shows the error
}
</script>
