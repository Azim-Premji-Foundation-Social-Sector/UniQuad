<template>
	<!-- Helpdesk's "Rate this ticket": stars, then one of the office's options for that rating
	     (HD Ticket Feedback Option), and an optional comment. Closes the ticket. -->
	<Dialog v-model:open="open" title="Rate this ticket" :actions="actions">
		<div class="space-y-4 text-base text-ink-gray-7">
			<div class="space-y-2">
				<p id="hd-rating-label">How was the help you got? <span class="text-ink-red-4" aria-hidden="true">*</span></p>
				<div role="radiogroup" aria-labelledby="hd-rating-label" class="flex gap-1">
					<button
						v-for="n in 5"
						:key="n"
						type="button"
						role="radio"
						:aria-checked="stars === n"
						:aria-label="`${n} star${n === 1 ? '' : 's'}`"
						class="rounded-4 px-0.5 text-3xl leading-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-outline-gray-4"
						:class="n <= stars ? 'text-ink-amber-5' : 'text-ink-gray-3 hover:text-ink-amber-3'"
						@click="pick(n)"
					>★</button>
				</div>
			</div>
			<div v-if="stars" class="space-y-2">
				<p>Pick what fits best <span class="text-ink-red-4" aria-hidden="true">*</span></p>
				<div class="flex flex-wrap gap-2">
					<Button
						v-for="o in shownOptions"
						:key="o.name"
						:label="o.label"
						:theme="preset === o.name ? 'blue' : 'gray'"
						variant="subtle"
						:aria-pressed="preset === o.name"
						@click="preset = o.name"
					/>
				</div>
			</div>
			<FormControl v-model="text" type="textarea" label="Anything else? (optional)" :maxlength="1000" :rows="3" placeholder="Tell us more" />
			<ErrorMessage v-if="error" :message="error" />
		</div>
	</Dialog>
</template>

<script setup>
import { Button, Dialog, ErrorMessage, FormControl } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { errorMessage } from "../../../shared/clat/notify";

const props = defineProps({
	options: { type: Array, required: true }, // [{ name, label, rating: 0.2 … 1.0 }]
	submit: { type: Function, required: true }, // ({ feedback, feedback_extra }) => Promise
});
const open = defineModel("open", { type: Boolean, default: false });
const stars = ref(0);
const preset = ref("");
const text = ref("");
const busy = ref(false);
const error = ref("");

// the options for the stars picked; all of them if the office set none for that rating
const shownOptions = computed(() => {
	const forStars = props.options.filter((o) => Math.abs(Number(o.rating) - stars.value / 5) < 0.01);
	return forStars.length ? forStars : props.options;
});

function pick(n) {
	stars.value = n;
	preset.value = "";
}
watch(open, (o) => {
	if (!o) return; // a fresh form each time it opens
	stars.value = 0;
	preset.value = "";
	text.value = "";
	error.value = "";
});

const actions = computed(() => [
	{
		label: "Close ticket",
		variant: "solid",
		disabled: !preset.value,
		loading: busy.value,
		onClick: async () => {
			error.value = "";
			busy.value = true;
			try {
				await props.submit({ feedback: preset.value, feedback_extra: text.value.trim() });
				open.value = false;
			} catch (err) {
				error.value = errorMessage(err);
			} finally {
				busy.value = false;
			}
		},
	},
]);
</script>
