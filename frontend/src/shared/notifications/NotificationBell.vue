<template>
	<!-- Navbar bell, the same in every portal: "Needs attention" (live alerts the portal works out
	     from its data, passed in as `attention`) above the latest stored notifications. -->
	<Popover v-model:open="open" side="bottom" align="end" :offset="8" bare>
		<template #trigger>
			<button
				type="button"
				class="relative flex size-9 items-center justify-center rounded-4"
				:class="triggerClass"
				:aria-label="label"
			>
				<span :key="ringKey" class="lucide-bell size-5" :class="ringKey ? 'nt-ring' : ''" aria-hidden="true" />
				<span
					v-if="badge"
					class="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full px-1 text-[10px] font-bold"
					:class="feed.state.unread ? 'nt-badge' : 'nt-badge-warning'"
					aria-hidden="true"
					>{{ badge > 99 ? "99+" : badge }}</span
				>
			</button>
		</template>
		<template #default="{ close }">
			<div
				class="flex max-h-[min(36rem,calc(100vh-5rem))] w-[min(24rem,calc(100vw-1.5rem))] flex-col overflow-hidden rounded-6 border border-outline-gray-2 bg-surface-elevation-2 shadow-2xl"
			>
				<div class="flex items-center justify-between gap-2 border-b border-outline-gray-2 px-4 py-3">
					<span class="text-base font-semibold text-ink-gray-9">Notifications</span>
					<button
						v-if="feed.state.unread || unseenAttention.length"
						type="button"
						class="nt-accent-text text-sm font-semibold hover:underline"
						:disabled="busy"
						@click="markAll"
					>
						Mark all as read
					</button>
					<span v-else-if="feed.state.loaded" class="text-xs text-ink-gray-5">All read</span>
				</div>

				<div class="min-h-0 flex-1 overflow-y-auto">
					<template v-if="attention.length">
						<div class="px-4 pb-1 pt-3 text-2xs font-semibold uppercase tracking-wider text-ink-gray-5">Needs attention</div>
						<ul class="space-y-1 px-2">
							<li v-for="(a, i) in attention" :key="i">
								<RouterLink
									:to="a.to"
									class="flex items-center gap-3 rounded-4 px-2 py-2 hover:bg-surface-gray-1"
									@click="openAttention(a, close)"
								>
									<span class="flex size-8 shrink-0 items-center justify-center rounded-4" :class="a.tone === 'danger' ? 'nt-tone-danger' : a.tone === 'warning' ? 'nt-tone-warning' : 'nt-tone-accent'">
										<span :class="[a.icon || 'lucide-info', 'size-4']" aria-hidden="true" />
									</span>
									<span class="min-w-0 flex-1">
										<span class="block text-sm text-ink-gray-9" :class="seen.isSeen(a) ? 'font-medium' : 'font-semibold'">{{ a.title }}</span>
										<span v-if="a.subtitle" class="block text-xs text-ink-gray-5">{{ a.subtitle }}</span>
									</span>
									<template v-if="!seen.isSeen(a)">
										<span class="nt-dot size-2 shrink-0 rounded-full" aria-hidden="true" />
										<span class="sr-only">Unread</span>
									</template>
									<span class="lucide-chevron-right size-4 text-ink-gray-4" aria-hidden="true" />
								</RouterLink>
							</li>
						</ul>
					</template>

					<div class="px-4 pb-1 pt-3 text-2xs font-semibold uppercase tracking-wider text-ink-gray-5">Latest</div>
					<div v-if="!feed.state.loaded" class="space-y-2 p-4">
						<div v-for="i in 3" :key="i" class="h-12 animate-pulse rounded-4 bg-surface-gray-2" />
					</div>
					<p v-else-if="feed.state.error" class="px-4 py-6 text-center text-p-sm text-ink-gray-5">Couldn't load notifications.</p>
					<div v-else-if="!feed.state.latest.length" class="flex flex-col items-center gap-2 px-4 py-8 text-center text-p-sm text-ink-gray-5">
						<span class="lucide-bell-off size-6" aria-hidden="true" />
						You're all caught up.
					</div>
					<ul v-else>
						<NotificationRow v-for="item in feed.state.latest" :key="item.name" :item="item" compact @open="(it) => openItem(it, close)" />
					</ul>
				</div>

				<div class="flex items-center justify-between gap-2 border-t border-outline-gray-2 px-4 py-2">
					<RouterLink :to="centreRoute" class="nt-accent-text py-1 text-sm font-semibold hover:underline" @click="close()">
						View all notifications
					</RouterLink>
					<RouterLink
						:to="settingsRoute"
						class="flex size-8 items-center justify-center rounded-4 text-ink-gray-6 hover:bg-surface-gray-2"
						aria-label="Notification settings"
						title="Notification settings"
						@click="close()"
					>
						<span class="lucide-settings-2 size-4" aria-hidden="true" />
					</RouterLink>
				</div>
			</div>
		</template>
	</Popover>
</template>

<script setup>
import { computed, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { Popover, toast } from "frappe-ui";
import NotificationRow from "./NotificationRow.vue";
import { useAttentionSeen } from "./attention";
import { useNotificationFeed } from "./feed";
import { withoutId } from "./display";

const props = defineProps({
	portal: { type: String, required: true },
	// [{ title, subtitle?, icon (lucide class), tone: "danger" | "warning" | "info", to }]
	attention: { type: Array, default: () => [] },
	centreRoute: { type: [String, Object], required: true },
	settingsRoute: { type: [String, Object], required: true },
	triggerClass: { type: String, default: "text-ink-gray-7 hover:bg-surface-gray-2" },
});

const router = useRouter();
const feed = useNotificationFeed(props.portal);
const seen = useAttentionSeen(props.portal);
const unseenAttention = computed(() => seen.unseen(props.attention));
const open = ref(false);
const busy = ref(false);

// Badge: unread notifications; with none unread, the live alerts not yet opened (amber)
const badge = computed(() => feed.state.unread || unseenAttention.value.length);
const label = computed(() => {
	const parts = [];
	if (feed.state.unread) parts.push(`${feed.state.unread} unread`);
	if (props.attention.length) parts.push(`${props.attention.length} need attention`);
	return parts.length ? `Notifications, ${parts.join(", ")}` : "Notifications";
});

// A gentle ring when a new notification arrives while the page is open
const ringKey = ref(0);
let lastUnread = null;
watch(
	() => feed.state.unread,
	(n) => {
		if (lastUnread !== null && n > lastUnread) ringKey.value++;
		lastUnread = n;
	},
);
watch(open, (isOpen) => isOpen && feed.refresh());

onMounted(() => feed.refresh());

async function markAll() {
	seen.markSeen(props.attention);
	if (!feed.state.unread) return;
	busy.value = true;
	try {
		await feed.markAllRead();
	} catch (e) {
		toast.error(e.message);
	} finally {
		busy.value = false;
	}
}

function openAttention(item, close) {
	close();
	seen.markSeen([item]);
}

function openItem(item, close) {
	close();
	if (!item.read) feed.markRead(item.name).catch(() => {});
	const url = withoutId(item.url);
	if (router.resolve(url).matched.length) router.push(url);
	else window.location.assign(url);
}
</script>
