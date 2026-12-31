<template>
	<!-- Status of a session with its lock state (Locked / Reopened by AAD) -->
	<div class="flex flex-col items-start gap-1">
		<StatusBadge :status="session.computed_status" :tone="meta.tone" :icon="false">
		</StatusBadge>
		<span v-if="session.locked" class="flex items-center gap-1 text-2xs font-semibold text-ink-gray-5" :title="`Locked on ${session.lock_at_fmt} — contact AAD to reopen`">
			<span class="lucide-lock size-3" aria-hidden="true" />Locked
		</span>
		<span
			v-else-if="session.reopened"
			class="flex items-center gap-1 text-2xs font-semibold text-fp-info"
			:title="`Reopened by ${session.reopened_by_name} on ${session.reopened_on_fmt}`"
		>
			<span class="lucide-lock-open size-3" aria-hidden="true" />Reopened
		</span>
	</div>
</template>

<script setup>
import { computed } from "vue";
import StatusBadge from "../common/StatusBadge.vue";
import { SESSION_STATUS } from "./helpers";

const props = defineProps({ session: { type: Object, required: true } });
const meta = computed(() => SESSION_STATUS[props.session.computed_status] || { tone: "neutral" });
</script>
