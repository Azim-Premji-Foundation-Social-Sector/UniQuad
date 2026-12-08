<template>
	<div class="inline-flex items-center gap-1.5">
		<Button v-if="booking.attachment" class="!size-10" :href="booking.attachment" icon="lucide-paperclip" :aria-label="`View attachment of ${booking.name}`" title="View attachment" />
		<Button
			v-if="booking.can_attach"
			class="!size-10"
			icon="lucide-file-up"
			:aria-label="`Upload or replace the attachment of ${booking.name}`"
			title="Upload / replace attachment"
			:loading="busy === booking.name"
			:disabled="!!busy"
			@click="$emit('attach')"
		/>
		<Button
			v-if="booking.can_cancel"
			class="!size-10"
			theme="red"
			icon="lucide-x"
			:aria-label="`Cancel booking ${booking.name}`"
			title="Cancel booking"
			:disabled="!!busy"
			@click="$emit('cancel')"
		/>
	</div>
</template>

<script setup>
import { Button } from "frappe-ui";

defineProps({
	booking: { type: Object, required: true }, // a get_venue_bookings() row
	busy: { type: String, default: "" },
});
defineEmits(["attach", "cancel"]);
</script>
