<template>
	<!-- Navbar bell: announcements, pending attendance sessions and condonation requests
	     (slcm.api.faculty_portal.get_faculty_notifications). -->
	<Popover side="bottom" align="end" :offset="8" bare>
		<template #trigger>
			<button
				type="button"
				class="relative flex size-9 items-center justify-center rounded-4 text-fp-nav-text hover:bg-fp-nav-hover"
				:aria-label="n.count ? `Notifications, ${n.count} new` : 'Notifications'"
			>
				<span class="lucide-bell size-5" aria-hidden="true" />
				<span
					v-if="n.count"
					class="absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full px-1 text-[10px] font-bold text-fp-on-accent"
					:class="n.urgent ? 'bg-fp-danger' : 'bg-fp-accent'"
					aria-hidden="true"
					>{{ n.count > 99 ? "99+" : n.count }}</span
				>
			</button>
		</template>
		<template #default="{ close }">
			<div class="w-[min(22rem,calc(100vw-1.5rem))] overflow-hidden rounded-6 border border-outline-gray-2 bg-surface-elevation-2 shadow-2xl">
				<div class="flex items-center justify-between border-b border-outline-gray-2 px-4 py-3">
					<span class="flex items-center gap-2 text-base-semibold text-ink-gray-9">
						<span class="lucide-bell-ring size-4 text-fp-accent" aria-hidden="true" />
						Notifications
					</span>
					<span v-if="n.count" class="rounded-full bg-fp-accent-soft px-2 py-0.5 text-xs-semibold text-fp-accent">{{ n.count }} new</span>
				</div>
				<div class="max-h-[60vh] overflow-y-auto">
					<div v-if="!n.loaded" class="space-y-2 p-4"><Skeleton v-for="i in 3" :key="i" class="h-10 w-full rounded-4" /></div>
					<p v-else-if="n.error" class="p-5 text-center text-p-sm text-ink-gray-5">Couldn't load notifications.</p>
					<div v-else-if="!n.items.length" class="flex flex-col items-center gap-2 px-4 py-8 text-center text-p-sm text-ink-gray-5">
						<span class="lucide-bell-off size-6" aria-hidden="true" />
						All caught up!
					</div>
					<RouterLink
						v-for="(item, i) in n.items"
						v-else
						:key="i"
						:to="item.to"
						class="flex items-start gap-3 border-b border-outline-gray-1 px-4 py-3 last:border-0 hover:bg-surface-gray-1"
						@click="close()"
					>
						<span
							class="flex size-8 shrink-0 items-center justify-center rounded-4"
							:class="item.priority === 'Urgent' ? 'bg-fp-danger-soft text-fp-danger' : 'bg-fp-accent-soft text-fp-accent'"
						>
							<span :class="[item.icon, 'size-4']" aria-hidden="true" />
						</span>
						<span class="min-w-0 flex-1">
							<span class="block text-2xs font-semibold uppercase tracking-wide text-ink-gray-5">{{ item.category }}</span>
							<span class="block text-sm-medium text-ink-gray-9">{{ item.title }}</span>
							<span v-if="item.subtitle" class="block text-xs text-ink-gray-5">{{ item.subtitle }}</span>
						</span>
					</RouterLink>
				</div>
				<RouterLink
					v-if="session.menu.communication"
					:to="{ name: 'communication' }"
					class="block border-t border-outline-gray-2 px-4 py-2.5 text-center text-sm-medium text-fp-accent hover:bg-surface-gray-1"
					@click="close()"
					>View all announcements →</RouterLink
				>
			</div>
		</template>
	</Popover>
</template>

<script setup>
import { computed, onMounted } from "vue";
import { Popover, Skeleton } from "frappe-ui";
import { session } from "../../stores/session";
import { loadNotifications } from "../../composables/useNotifications";

const n = computed(() => session.notifications);
onMounted(() => setTimeout(loadNotifications, 500));
</script>
