<template>
	<!-- One editable cell. Amber = changed, red = invalid / not saved (reason on hover and for
	     screen readers). Enter / ↓ / ↑ move to the same column of the next / previous row. -->
	<input
		:value="modelValue"
		type="text"
		:inputmode="numeric ? 'decimal' : undefined"
		:list="list || undefined"
		:disabled="disabled"
		:placeholder="placeholder"
		:maxlength="maxlength || undefined"
		:aria-label="ariaLabel"
		:aria-invalid="state === 'error' || state === 'failed' ? 'true' : undefined"
		:title="message || (max ? `Max ${max}` : undefined)"
		:data-grid="grid || undefined"
		:data-col="col"
		:data-row="row"
		class="h-8 w-full min-w-0 rounded-3 border px-2 text-sm text-ink-gray-9 outline-none transition-colors focus:ring-2 focus:ring-[var(--fp-accent-mid)] disabled:cursor-not-allowed disabled:bg-transparent disabled:text-ink-gray-7"
		:class="[numeric ? 'text-right tabular-nums' : '', stateClass]"
		@input="$emit('update:modelValue', $event.target.value)"
		@keydown="onKey"
	/>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
	modelValue: { type: String, default: "" },
	// "" | dirty | error | failed
	state: { type: String, default: "" },
	message: { type: String, default: "" },
	numeric: { type: Boolean, default: true },
	max: { type: [Number, String], default: null },
	disabled: { type: Boolean, default: false },
	placeholder: { type: String, default: "" },
	ariaLabel: { type: String, default: "" },
	list: { type: String, default: "" },
	maxlength: { type: Number, default: 0 },
	// Keyboard grid: inputs of one table share `grid`; col/row place them
	grid: { type: String, default: "" },
	col: { type: [Number, String], default: null },
	row: { type: Number, default: null },
});
defineEmits(["update:modelValue"]);

const stateClass = computed(() => {
	if (props.state === "error" || props.state === "failed") return "border-[var(--fp-danger)] bg-fp-danger-soft";
	if (props.state === "dirty") return "border-[var(--fp-warning)] bg-fp-warning-soft";
	return props.disabled ? "border-transparent" : "border-outline-gray-2 bg-fp-card hover:border-outline-gray-3";
});

function onKey(e) {
	if (!props.grid || props.row === null) return;
	const step = e.key === "Enter" || e.key === "ArrowDown" ? 1 : e.key === "ArrowUp" ? -1 : 0;
	if (!step) return;
	const table = e.target.closest("[data-grid-root]") || document;
	const all = [...table.querySelectorAll(`input[data-grid="${props.grid}"][data-col="${CSS.escape(String(props.col))}"]`)].filter(
		(el) => !el.disabled && el.offsetParent !== null,
	);
	const at = all.indexOf(e.target);
	const next = all[at + step];
	if (next) {
		e.preventDefault();
		next.focus();
		next.select?.();
	}
}
</script>
