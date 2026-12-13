<template>
	<!-- Announcement text as plain blocks from the server (paragraphs, list items, headings, links):
	     no record HTML is put into the page. -->
	<div class="space-y-2 break-words text-p-base text-ink-gray-8">
		<template v-for="(b, i) in blocks" :key="i">
			<p v-if="b.kind === 'li'" class="flex gap-2 pl-1"><span class="text-ink-gray-5" aria-hidden="true">•</span><span><Runs :runs="b.runs" /></span></p>
			<p v-else :class="b.kind === 'h' ? 'text-base-semibold text-ink-gray-9' : ''"><Runs :runs="b.runs" /></p>
		</template>
	</div>
</template>

<script setup>
import { h } from "vue";

defineProps({
	// [{ kind: "p" | "li" | "h", runs: [{ t, href?, b? }] }]
	blocks: { type: Array, default: () => [] },
});

// Text runs: plain, bold or a link (only http(s) / mailto / site paths reach the page)
const Runs = (props) =>
	props.runs.map((r) => {
		const cls = r.b ? "font-semibold text-ink-gray-9" : undefined;
		if (r.href) return h("a", { href: r.href, target: "_blank", rel: "noopener noreferrer", class: ["text-sp-accent underline underline-offset-2", cls] }, r.t);
		return r.b ? h("strong", { class: cls }, r.t) : r.t;
	});
Runs.props = ["runs"];
</script>
