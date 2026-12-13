<template>
	<!-- One notification: the main area opens it; read/unread and dismiss sit beside it. -->
	<li class="flex items-start gap-1 border-b border-outline-gray-1 pr-2 last:border-b-0" :class="item.read ? '' : 'nt-unread-row'">
		<button
			type="button"
			class="flex min-w-0 flex-1 items-start gap-3 py-3 pl-4 pr-1 text-left hover:bg-surface-gray-1 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
			@click="$emit('open', item)"
		>
			<span class="flex size-9 shrink-0 items-center justify-center rounded-5" :class="tone(item)">
				<span :class="[iconClass(item.icon), 'size-[18px]']" aria-hidden="true" />
			</span>
			<span class="min-w-0 flex-1">
				<span class="block text-2xs font-medium text-ink-gray-5">{{ item.category }} · {{ relativeTime(item.creation) }}</span>
				<span class="mt-0.5 flex flex-wrap items-center gap-1.5">
					<span class="text-sm text-ink-gray-9" :class="item.read ? 'font-medium' : 'font-semibold'">{{ item.title }}</span>
					<span
						v-if="item.priority !== 'Normal'"
						class="rounded-full px-1.5 py-px text-2xs font-semibold"
						:class="item.priority === 'Urgent' ? 'nt-tone-danger' : 'nt-tone-warning'"
						>{{ item.priority }}</span
					>
				</span>
				<span v-if="item.message" class="mt-0.5 block break-words text-p-sm text-ink-gray-6" :class="compact ? 'line-clamp-2' : ''">{{ item.message }}</span>
			</span>
			<span v-if="!item.read" class="nt-dot mt-2 size-2 shrink-0 rounded-full" aria-hidden="true" />
			<span v-if="!item.read" class="sr-only">Unread</span>
		</button>
		<div v-if="!compact" class="flex shrink-0 items-center gap-0.5 pt-2.5">
			<button
				type="button"
				class="flex size-8 items-center justify-center rounded-4 text-ink-gray-5 hover:bg-surface-gray-2 hover:text-ink-gray-8"
				:aria-label="item.read ? 'Mark as unread' : 'Mark as read'"
				:title="item.read ? 'Mark as unread' : 'Mark as read'"
				@click="$emit('toggle-read', item)"
			>
				<span :class="[item.read ? 'lucide-mail' : 'lucide-check', 'size-4']" aria-hidden="true" />
			</button>
			<button
				type="button"
				class="flex size-8 items-center justify-center rounded-4 text-ink-gray-5 hover:bg-surface-gray-2 hover:text-ink-gray-8"
				aria-label="Dismiss"
				title="Dismiss"
				@click="$emit('dismiss', item)"
			>
				<span class="lucide-x size-4" aria-hidden="true" />
			</button>
		</div>
	</li>
</template>

<script setup>
import { iconClass, relativeTime, tone } from "./display";

defineProps({
	item: { type: Object, required: true },
	// The bell's short list: two lines of text, no row actions
	compact: { type: Boolean, default: false },
});
defineEmits(["open", "toggle-read", "dismiss"]);
</script>
