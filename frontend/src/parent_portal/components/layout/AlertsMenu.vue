<template>
	<!-- Bell: courses below the attendance threshold, on every page (was the dashboard and
	     Attendance page only) -->
	<Popover side="bottom" align="end" :offset="8" bare>
		<template #trigger>
			<button
				type="button"
				class="relative flex size-9 items-center justify-center rounded-4 border border-pp-accent-mid bg-pp-accent-soft text-pp-accent hover:bg-pp-accent-mid"
				:aria-label="count ? `Attendance alerts: ${count}` : 'Attendance alerts: all clear'"
			>
				<span class="lucide-bell size-[18px]" aria-hidden="true" />
				<span
					v-if="count"
					class="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full border-2 border-[var(--pp-nav-bg)] bg-pp-danger px-1 text-[9px] font-bold text-white"
					aria-hidden="true"
					>{{ count }}</span
				>
			</button>
		</template>
		<template #default="{ close }">
			<div class="w-[min(320px,calc(100vw-24px))] overflow-hidden rounded-6 border border-outline-gray-2 bg-surface-elevation-2 shadow-2xl">
				<div class="flex items-center gap-2 border-b border-outline-gray-1 px-4 py-3">
					<span :class="[count ? 'lucide-triangle-alert text-pp-warning' : 'lucide-circle-check text-pp-success', 'size-4']" aria-hidden="true" />
					<span class="flex-1 text-sm-semibold text-ink-gray-9">Attendance alerts</span>
					<span v-if="count" class="rounded-full bg-pp-danger-soft px-2 py-0.5 text-xs-semibold text-pp-danger">{{ count }}</span>
					<span v-else class="text-xs-semibold text-pp-success">All clear</span>
				</div>
				<ul v-if="count" class="max-h-72 overflow-y-auto p-2">
					<li v-for="a in session.alerts.attendance" :key="a.course_name" class="flex items-start gap-3 rounded-4 p-2.5 hover:bg-surface-gray-1">
						<span class="flex size-8 shrink-0 items-center justify-center rounded-4 bg-pp-danger-soft text-pp-danger">
							<span class="lucide-calendar-x size-4" aria-hidden="true" />
						</span>
						<div class="min-w-0">
							<div class="text-sm-medium text-ink-gray-9">{{ a.course_name }}</div>
							<div class="mt-0.5 text-xs text-ink-gray-5">
								{{ percent(a.pct) }} · needs {{ Math.round(session.alerts.threshold) }}% to be eligible
							</div>
						</div>
					</li>
				</ul>
				<div v-else class="px-4 py-6 text-center">
					<div class="text-sm-medium text-ink-gray-8">All attendance on track</div>
					<div class="mt-1 text-xs text-ink-gray-5">No course is below the required attendance.</div>
				</div>
				<div v-if="session.menu.attendance" class="border-t border-outline-gray-1 p-2">
					<RouterLink
						:to="{ name: 'attendance', query: { ward: session.activeWard } }"
						class="flex items-center justify-center gap-1.5 rounded-4 p-2 text-sm-semibold text-pp-accent hover:bg-pp-accent-soft"
						@click="close()"
					>
						View attendance report
						<span class="lucide-arrow-right size-4" aria-hidden="true" />
					</RouterLink>
				</div>
			</div>
		</template>
	</Popover>
</template>

<script setup>
import { computed } from "vue";
import { Popover } from "frappe-ui";
import { session } from "../../stores/session";
import { percent } from "../../utils/format";

const count = computed(() => session.alerts.attendance.length);
</script>
