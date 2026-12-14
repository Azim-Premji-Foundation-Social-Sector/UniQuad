<template>
	<!-- The rendered mail, editable in place: a frame without scripts (sandbox), whose text changes this
	     page reads and hands to the parent to write back into the template -->
	<iframe ref="frame" :srcdoc="srcdoc" sandbox="allow-same-origin" title="Mail preview" class="h-[640px] w-full rounded-4 border border-outline-gray-2 bg-white" @load="wire" />
</template>

<script setup>
import { computed, onBeforeUnmount, ref } from "vue";

const props = defineProps({
	html: { type: String, default: "" }, // the rendered mail body
	editable: { type: Boolean, default: false },
});
// edit: { before, after, revert() } for one changed piece of text; focus / blur: the office is typing here
const emit = defineEmits(["edit", "newline", "undo", "redo", "focus", "blur"]);
const frame = ref(null);
let observer = null;
let reverting = false;

const srcdoc = computed(
	() =>
		`<!doctype html><html><head><meta charset="utf-8"><style>body{font-family:Arial,Helvetica,sans-serif;font-size:14px;color:#1f1f1f;line-height:1.5;margin:16px;outline:none}${
			props.editable ? "body:hover{cursor:text}" : ""
		}</style></head><body>${props.html}</body></html>`,
);

function wire() {
	observer?.disconnect();
	const doc = frame.value?.contentDocument;
	if (!doc?.body || !props.editable) return;
	doc.body.contentEditable = "true";
	doc.addEventListener("focusin", () => emit("focus"));
	doc.addEventListener("focusout", () => emit("blur"));
	// Enter: a line break at the cursor, written into the template by the parent (pasted formatting is dropped)
	doc.addEventListener("keydown", (e) => {
		// undo / redo: the editor's own history of the template (the browser's would not reach it)
		const key = e.key.toLowerCase();
		if ((e.ctrlKey || e.metaKey) && (key === "z" || key === "y")) {
			e.preventDefault();
			emit(key === "y" || e.shiftKey ? "redo" : "undo");
			return;
		}
		if (e.key !== "Enter") return;
		e.preventDefault();
		const sel = doc.getSelection();
		const node = sel?.anchorNode;
		if (node?.nodeType === 3) emit("newline", { text: node.data, offset: sel.anchorOffset });
		else emit("newline", null);
	});
	doc.addEventListener("paste", (e) => {
		e.preventDefault();
		doc.execCommand("insertText", false, (e.clipboardData?.getData("text/plain") || "").replace(/\s+/g, " "));
	});
	doc.addEventListener("click", (e) => e.target.closest?.("a") && e.preventDefault());
	observer = new MutationObserver((list) => {
		if (reverting) return;
		// keystrokes come in batches: one change per text node, from its first old text to its text now
		const first = new Map();
		for (const m of list) if (m.type === "characterData" && !first.has(m.target)) first.set(m.target, m.oldValue ?? "");
		for (const [node, before] of first) {
			emit("edit", {
				before,
				after: node.data,
				revert: () => {
					reverting = true;
					node.data = before;
					Promise.resolve().then(() => (reverting = false));
				},
			});
		}
	});
	observer.observe(doc.body, { characterData: true, characterDataOldValue: true, subtree: true });
}
onBeforeUnmount(() => observer?.disconnect());
</script>
