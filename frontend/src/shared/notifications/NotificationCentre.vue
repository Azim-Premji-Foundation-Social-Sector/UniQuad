<template>
	<!-- Notification history for one portal: filters, search, grouped by day, 20 at a time. -->
	<div class="mx-auto flex max-w-4xl flex-col gap-4">
		<div class="flex flex-wrap items-start justify-between gap-3">
			<div>
				<h1 class="text-xl font-semibold text-ink-gray-9">Notifications</h1>
				<p class="mt-0.5 text-p-sm text-ink-gray-5">Everything sent to you here, newest first.</p>
			</div>
			<div class="flex flex-wrap gap-2">
				<Button :disabled="!feed.state.unread || busy" @click="markAll">
					<template #prefix><span class="lucide-check-check size-4" aria-hidden="true" /></template>
					Mark all as read
				</Button>
				<Button variant="ghost" :route="settingsRoute">
					<template #prefix><span class="lucide-settings-2 size-4" aria-hidden="true" /></template>
					Settings
				</Button>
			</div>
		</div>

		<div class="flex gap-1 overflow-x-auto border-b border-outline-gray-2" role="tablist" aria-label="Show">
			<button
				v-for="t in tabs"
				:key="t.key"
				type="button"
				role="tab"
				:aria-selected="status === t.key"
				class="-mb-px whitespace-nowrap border-b-2 px-3 py-2 text-sm font-medium"
				:class="status === t.key ? 'nt-accent-text border-current' : 'border-transparent text-ink-gray-5 hover:text-ink-gray-8'"
				@click="status = t.key"
			>
				{{ t.label }}<span v-if="t.key === 'unread' && feed.state.unread" class="ml-1 text-xs">({{ feed.state.unread }})</span>
			</button>
		</div>

		<div class="flex flex-wrap gap-2">
			<label class="flex min-w-0 flex-[1_1_14rem] items-center gap-2 rounded-4 border border-outline-gray-2 bg-surface-white px-2.5 focus-within:ring-2 focus-within:ring-outline-gray-3">
				<span class="lucide-search size-4 text-ink-gray-4" aria-hidden="true" />
				<span class="sr-only">Search notifications</span>
				<input v-model="search" type="search" placeholder="Search notifications" class="h-8 min-w-0 flex-1 border-0 bg-transparent p-0 text-sm focus:ring-0" autocomplete="off" />
			</label>
			<label class="min-w-0 flex-[0_1_14rem]">
				<span class="sr-only">Category</span>
				<select v-model="category" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-white text-sm">
					<option value="">All categories</option>
					<option v-for="c in categories" :key="c.name" :value="c.name">{{ c.name }}</option>
				</select>
			</label>
			<label class="min-w-0 flex-[0_1_10rem]">
				<span class="sr-only">Date</span>
				<select v-model="since" class="h-9 w-full rounded-4 border border-outline-gray-2 bg-surface-white text-sm">
					<option value="">Any time</option>
					<option value="today">Today</option>
					<option value="7">Last 7 days</option>
					<option value="30">Last 30 days</option>
				</select>
			</label>
		</div>

		<div v-if="loading && !items.length" class="space-y-2" aria-busy="true">
			<div v-for="i in 5" :key="i" class="h-16 animate-pulse rounded-6 bg-surface-gray-2" />
		</div>
		<div v-else-if="error" class="flex flex-col items-center gap-3 rounded-6 border border-outline-gray-2 px-4 py-10 text-center">
			<p class="text-p-sm text-ink-gray-6">{{ error }}</p>
			<Button @click="load(true)">Try again</Button>
		</div>
		<div v-else-if="!items.length" class="flex flex-col items-center gap-2 rounded-6 border border-dashed border-outline-gray-3 px-4 py-12 text-center">
			<span :class="[filtered ? 'lucide-search-x' : status === 'unread' ? 'lucide-check-check' : 'lucide-bell-off', 'size-7 text-ink-gray-4']" aria-hidden="true" />
			<p class="text-base font-medium text-ink-gray-8">{{ filtered ? "Nothing matches these filters" : status === "unread" ? "You're all caught up" : "No notifications yet" }}</p>
			<Button v-if="filtered" variant="ghost" @click="clearFilters">Clear filters</Button>
		</div>
		<template v-else>
			<section v-for="g in groups" :key="g.label" class="flex flex-col gap-2">
				<h2 class="text-2xs font-semibold uppercase tracking-wider text-ink-gray-5">{{ g.label }}</h2>
				<ul class="overflow-hidden rounded-6 border border-outline-gray-2 bg-surface-white">
					<NotificationRow v-for="item in g.items" :key="item.name" :item="item" @open="openItem" @toggle-read="toggleRead" @dismiss="dismiss" />
				</ul>
			</section>
			<div class="flex justify-center pb-2">
				<Button v-if="hasMore" :loading="loading" @click="load(false)">Load more</Button>
				<span v-else class="text-xs text-ink-gray-5">That's everything.</span>
			</div>
		</template>
	</div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Button, toast } from "frappe-ui";
import NotificationRow from "./NotificationRow.vue";
import { useNotificationFeed } from "./feed";
import { dayGroup, withoutId } from "./display";

const props = defineProps({
	portal: { type: String, required: true },
	settingsRoute: { type: [String, Object], required: true },
});

const PAGE = 20;
const router = useRouter();
const feed = useNotificationFeed(props.portal);
const tabs = [
	{ key: "all", label: "All" },
	{ key: "unread", label: "Unread" },
	{ key: "read", label: "Read" },
];

const status = ref("all");
const category = ref("");
const since = ref("");
const search = ref("");
const items = ref([]);
const hasMore = ref(false);
const loading = ref(false);
const error = ref("");
const busy = ref(false);
const categories = ref([]);

const filtered = computed(() => !!(category.value || since.value || search.value.trim()));
const groups = computed(() => {
	const out = [];
	for (const item of items.value) {
		const label = dayGroup(item.creation);
		let g = out[out.length - 1];
		if (!g || g.label !== label) out.push((g = { label, items: [] }));
		g.items.push(item);
	}
	return out;
});

let seq = 0;
async function load(reset) {
	const mine = ++seq;
	loading.value = true;
	error.value = "";
	try {
		const res = await feed.api.feed({
			status: status.value,
			category: category.value,
			since: since.value,
			search: search.value.trim(),
			start: reset ? 0 : items.value.length,
			page_length: PAGE,
		});
		if (mine !== seq) return; // a newer filter won
		items.value = reset ? res.items : items.value.concat(res.items);
		hasMore.value = !!res.has_more;
	} catch (e) {
		if (mine === seq) error.value = e.message;
	} finally {
		if (mine === seq) loading.value = false;
	}
}

let timer = null;
watch([status, category, since], () => load(true));
watch(search, () => {
	clearTimeout(timer);
	timer = setTimeout(() => load(true), 300);
});
// Changes from elsewhere (another tab, a new push): refresh what is on screen
// (our own clicks already updated the list, so they skip one refresh each)
let ownChanges = 0;
watch(
	() => feed.state.version,
	() => {
		if (ownChanges > 0) ownChanges--;
		else if (!loading.value) load(true);
	},
);

onMounted(async () => {
	load(true);
	categories.value = await feed.api.categories().catch(() => []);
});
onBeforeUnmount(() => clearTimeout(timer));

function clearFilters() {
	category.value = "";
	since.value = "";
	search.value = "";
}

async function markAll() {
	busy.value = true;
	try {
		ownChanges++;
		await feed.markAllRead();
		items.value = items.value.map((i) => ({ ...i, read: 1 }));
		if (status.value === "unread") items.value = [];
	} catch (e) {
		ownChanges = Math.max(0, ownChanges - 1);
		toast.error(e.message);
	} finally {
		busy.value = false;
	}
}

function patch(name, changes) {
	items.value = items.value.map((i) => (i.name === name ? { ...i, ...changes } : i));
}

async function toggleRead(item) {
	const read = item.read ? 0 : 1;
	patch(item.name, { read });
	try {
		ownChanges++;
		await feed.markRead(item.name, read);
	} catch (e) {
		ownChanges = Math.max(0, ownChanges - 1);
		patch(item.name, { read: item.read });
		toast.error(e.message);
	}
}

async function dismiss(item) {
	const before = items.value;
	items.value = items.value.filter((i) => i.name !== item.name);
	try {
		ownChanges++;
		await feed.dismiss(item.name);
		toast.success("Notification dismissed", {
			action: {
				label: "Undo",
				onClick: () => feed.dismiss(item.name, 1).then(() => load(true)).catch((e) => toast.error(e.message)),
			},
		});
	} catch (e) {
		ownChanges = Math.max(0, ownChanges - 1);
		items.value = before;
		toast.error(e.message);
	}
}

function openItem(item) {
	if (!item.read) feed.markRead(item.name).catch(() => {});
	const url = withoutId(item.url);
	if (router.resolve(url).matched.length) router.push(url);
	else window.location.assign(url);
}
</script>
