<template>
	<!-- Hall leader / warden: name, role, call and mail links, or the "contact the Hostel Office" text -->
	<SectionCard :title="title" :icon="icon" class="h-full">
		<template v-if="person">
			<div class="flex items-center gap-3">
				<div class="flex size-11 shrink-0 items-center justify-center rounded-full bg-sp-accent-soft text-lg-semibold text-sp-accent" aria-hidden="true">
					{{ person.name.charAt(0).toUpperCase() }}
				</div>
				<div class="min-w-0">
					<div class="break-words text-base-medium text-ink-gray-9">{{ person.name }}</div>
					<div class="break-words text-xs text-ink-gray-5">{{ role }}{{ hostel ? ` · ${hostel}` : "" }}</div>
				</div>
			</div>
			<div v-if="person.phone || person.email" class="mt-3.5 space-y-2">
				<a v-if="person.phone" :href="`tel:${person.phone.replace(/\s+/g, '')}`" class="contact-link">
					<span class="lucide-phone size-4 shrink-0 text-sp-accent" aria-hidden="true" /><span class="truncate">{{ person.phone }}</span>
				</a>
				<a v-if="person.email" :href="`mailto:${person.email}`" class="contact-link">
					<span class="lucide-mail size-4 shrink-0 text-sp-accent" aria-hidden="true" /><span class="truncate">{{ person.email }}</span>
				</a>
			</div>
			<p v-else class="mt-3 text-p-sm text-ink-gray-5">{{ noContact }}</p>
		</template>
		<p v-else class="text-p-sm text-ink-gray-5">{{ none }}</p>
	</SectionCard>
</template>

<script setup>
import SectionCard from "../common/SectionCard.vue";

defineProps({
	title: { type: String, required: true },
	icon: { type: String, default: "lucide-user" },
	role: { type: String, required: true }, // "Hall Leader" / "Warden"
	hostel: { type: String, default: "" },
	person: { type: Object, default: null }, // { name, phone, email } or null
	noContact: { type: String, default: "" }, // shown when the person has no phone / e-mail
	none: { type: String, default: "" }, // shown when nobody is listed
});
</script>

<style scoped>
.contact-link {
	display: flex;
	min-height: 40px;
	min-width: 0;
	align-items: center;
	gap: 0.625rem;
	border: 1px solid var(--sp-border);
	border-radius: var(--sp-radius-sm, 9px);
	padding: 0.5rem 0.75rem;
	font-size: 0.875rem;
	color: var(--ink-gray-7);
	touch-action: manipulation;
}
.contact-link:active {
	background: var(--sp-accent-soft);
}
@media (hover: hover) and (pointer: fine) {
	.contact-link:hover {
		border-color: var(--sp-accent-mid);
		background: var(--sp-accent-soft);
	}
}
</style>
