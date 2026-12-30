<template>
	<!-- The template text with colours: a transparent text box over a coloured copy of the same text -->
	<div class="code-area relative rounded-4 border border-outline-gray-2 bg-surface-gray-1">
		<pre ref="under" aria-hidden="true" class="code-layer pointer-events-none absolute inset-0 m-0 overflow-hidden"><span v-for="(t, i) in pieces" :key="i" :class="t.cls">{{ t.text }}</span>{{ "\n " }}</pre>
		<textarea
			ref="box"
			:value="modelValue"
			:readonly="readonly"
			spellcheck="false"
			:aria-label="ariaLabel || undefined"
			class="code-layer code-input relative block w-full resize-y"
			:style="{ height }"
			@input="$emit('update:modelValue', $event.target.value)"
			@scroll="sync"
			@focus="$emit('focus')"
		/>
	</div>
</template>

<script setup>
import { computed, ref } from "vue";
import { highlight } from "../../utils/templateSyntax";

const props = defineProps({
	modelValue: { type: String, default: "" },
	readonly: { type: Boolean, default: false },
	height: { type: String, default: "520px" },
	ariaLabel: { type: String, default: "" }, // names the text box (not the wrapper)
});
defineEmits(["update:modelValue", "focus"]);
const box = ref(null);
const under = ref(null);
const pieces = computed(() => highlight(props.modelValue));
function sync() {
	if (under.value && box.value) under.value.scrollTop = box.value.scrollTop;
}
defineExpose({ el: box });
</script>

<style scoped>
.code-layer {
	color: var(--ink-gray-8, #333);
	/* the same font, size and spacing on both layers keeps the colours under the right letters */
	font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "DejaVu Sans Mono", monospace !important;
	font-size: 12.5px !important;
	line-height: 20px !important;
	letter-spacing: 0 !important;
	padding: 8px 10px;
	white-space: pre-wrap;
	overflow-wrap: anywhere;
	tab-size: 4;
}
.code-layer.code-input {
	background: transparent;
	color: transparent;
	caret-color: var(--ink-gray-9, #111);
	border: 0;
	outline: none;
}
.code-layer.code-input::selection { background: rgba(146, 12, 36, 0.18); color: transparent; }
.code-layer :deep(.tpl-tag) { color: #a1182f; }
.code-layer :deep(.tpl-string) { color: #1d7a3a; }
.code-layer :deep(.tpl-field) { color: #b25d00; font-weight: 600; }
.code-layer :deep(.tpl-logic) { color: #6d3bbf; font-weight: 600; }
.code-layer :deep(.tpl-comment) { color: #8a8a8a; font-style: italic; }
</style>
<style scoped>
/* the app's font rule reaches every element: the coloured pieces follow the editor's font */
.code-layer :deep(span) {
	font-family: inherit !important;
	font-size: inherit !important;
	line-height: inherit !important;
	letter-spacing: inherit !important;
}
</style>
