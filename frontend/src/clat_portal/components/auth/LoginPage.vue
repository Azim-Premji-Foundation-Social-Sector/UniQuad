<template>
	<!-- The page a candidate sees before logging in: a short welcome, the login card with the public
	     documents beside it (below on a phone; the login card alone when there are none), and the
	     admission steps so a first-time visitor knows what the portal is for. -->
	<div class="mx-auto max-w-5xl space-y-6 sm:space-y-8">
		<div class="space-y-2" :class="hasDocs ? '' : 'mx-auto max-w-md'">
			<p class="text-sm-medium text-clat-accent">Candidate portal</p>
			<h1 class="clat-serif text-2xl-semibold text-ink-gray-9 sm:text-3xl-semibold">
				CLAT admission at {{ boot.short_name || "NLSIU" }}
			</h1>
			<p class="max-w-2xl text-p-base text-ink-gray-6">
				Log in with your CLAT Admit Card Number to fill the admission form, upload your documents,
				attend the online interview and pay the University Fee.
			</p>
		</div>

		<div :class="hasDocs ? 'grid items-start gap-5 lg:grid-cols-[minmax(0,28rem)_minmax(0,1fr)]' : 'mx-auto max-w-md'">
			<AuthCard class="w-full" />
			<!-- stays mounted while hidden: it loads the list and reports whether there is one -->
			<PublicDocuments v-model:visible="hasDocs" card class="min-w-0" />
		</div>

		<section aria-labelledby="clat-steps-title" :class="hasDocs ? '' : 'mx-auto max-w-md'">
			<h2 id="clat-steps-title" class="mb-3 text-base-semibold text-ink-gray-8">How admission works</h2>
			<ol class="grid gap-3" :class="hasDocs ? 'sm:grid-cols-2 lg:grid-cols-5' : ''">
				<li
					v-for="(s, i) in STEPS"
					:key="s.label"
					class="flex items-start gap-3 rounded-5 border border-outline-gray-1 bg-surface-base p-3"
				>
					<span class="flex size-8 shrink-0 items-center justify-center rounded-full bg-clat-accent-soft text-clat-accent">
						<span :class="s.icon" class="size-4" aria-hidden="true" />
					</span>
					<div class="min-w-0">
						<p class="text-sm-medium text-ink-gray-9"><span class="sr-only">Step {{ i + 1 }}: </span>{{ s.label }}</p>
						<p class="text-p-sm text-ink-gray-5">{{ s.note }}</p>
					</div>
				</li>
			</ol>
		</section>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { boot } from "../../stores/portal";
import PublicDocuments from "../common/PublicDocuments.vue";
import AuthCard from "./AuthCard.vue";

// the same five steps as the progress list after login (components/layout/ProcessSteps.vue)
const STEPS = [
	{ label: "Application form", note: "Fill the form and upload your documents", icon: "lucide-file-pen-line" },
	{ label: "Online interview", note: "The slot is emailed after you submit", icon: "lucide-video" },
	{ label: "Documents verified", note: "Provisional verification", icon: "lucide-badge-check" },
	{ label: "University Fee", note: "Pay online on this portal", icon: "lucide-indian-rupee" },
	{ label: "Reporting", note: "On campus, on the reporting date", icon: "lucide-school" },
];

const hasDocs = ref(false);
</script>
