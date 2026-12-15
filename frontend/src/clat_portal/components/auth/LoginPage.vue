<template>
	<!-- The page a candidate sees before logging in: a welcome band with the login card, the
	     admission steps as a timeline, then the public documents and where to get help.
	     Full width (App.vue drops the page padding while no one is logged in). -->
	<div>
		<!-- welcome band -->
		<section class="clat-hero relative overflow-hidden text-clat-on-accent">
			<div class="clat-hero-pattern pointer-events-none absolute inset-0" aria-hidden="true" />
			<div class="relative mx-auto grid max-w-6xl items-center gap-8 px-4 py-10 sm:px-6 sm:py-14 lg:grid-cols-[minmax(0,1fr)_26rem] lg:gap-12 lg:py-16">
				<div class="space-y-5">
					<p class="inline-flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-sm-medium ring-1 ring-white/20">
						<span class="lucide-scale size-4" aria-hidden="true" />
						Admissions through CLAT
					</p>
					<h1 class="clat-serif text-3xl-semibold leading-tight sm:text-[2.6rem] sm:leading-[1.15]">
						Welcome to the {{ boot.short_name || "NLSIU" }} admission portal
					</h1>
					<p class="max-w-xl text-p-lg opacity-90">
						Candidates allotted a seat through CLAT counselling complete their admission here: the application form, documents,
						online interview and University Fee.
					</p>
					<ul class="hidden max-w-xl gap-3 pt-1 sm:grid sm:grid-cols-3">
						<li v-for="p in POINTS" :key="p.label" class="flex items-start gap-2.5">
							<span class="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-full bg-white/15">
								<span :class="p.icon" class="size-4" aria-hidden="true" />
							</span>
							<span class="text-p-sm opacity-90">{{ p.label }}</span>
						</li>
					</ul>
				</div>
				<!-- the login card, raised on the band -->
				<div class="clat-login-card text-ink-gray-8">
					<AuthCard />
				</div>
			</div>
		</section>

		<div class="mx-auto max-w-6xl space-y-10 px-4 py-10 sm:px-6 sm:py-12">
			<!-- the steps, as after login (components/layout/ProcessSteps.vue) -->
			<section aria-labelledby="clat-steps-title">
				<div class="mb-6 text-center">
					<p class="text-sm-medium uppercase tracking-wider text-clat-accent">The process</p>
					<h2 id="clat-steps-title" class="clat-serif mt-1 text-2xl-semibold text-ink-gray-9">How admission works</h2>
				</div>
				<ol class="relative grid gap-6 lg:grid-cols-5 lg:gap-4">
					<!-- the line joining the steps (desktop) -->
					<span class="absolute left-[10%] right-[10%] top-5 hidden h-px bg-outline-gray-2 lg:block" aria-hidden="true" />
					<li v-for="(s, i) in STEPS" :key="s.label" class="relative flex gap-4 lg:flex-col lg:items-center lg:text-center">
						<span class="relative z-[1] flex size-10 shrink-0 items-center justify-center rounded-full border-2 border-clat-accent bg-surface-base text-base-semibold text-clat-accent">
							{{ i + 1 }}
						</span>
						<div class="min-w-0 lg:px-2">
							<p class="flex items-center gap-1.5 text-base-semibold text-ink-gray-9 lg:justify-center">
								<span :class="s.icon" class="size-4 text-clat-accent" aria-hidden="true" />
								<span><span class="sr-only">Step {{ i + 1 }}: </span>{{ s.label }}</span>
							</p>
							<p class="mt-1 text-p-sm text-ink-gray-5">{{ s.note }}</p>
						</div>
					</li>
				</ol>
			</section>

			<!-- documents and help -->
			<div class="grid items-start gap-5" :class="hasDocs ? 'lg:grid-cols-[minmax(0,1fr)_20rem]' : 'mx-auto max-w-xl'">
				<!-- stays mounted while hidden: it loads the list and reports whether there is one -->
				<PublicDocuments v-model:visible="hasDocs" card class="min-w-0" />
				<aside class="rounded-6 border border-outline-gray-1 bg-surface-base p-5 shadow-sm">
					<span class="mb-3 flex size-10 items-center justify-center rounded-full bg-clat-accent-soft text-clat-accent">
						<span class="lucide-life-buoy size-5" aria-hidden="true" />
					</span>
					<h2 class="clat-serif text-lg-semibold text-ink-gray-9">Need help?</h2>
					<p class="mt-1 text-p-sm text-ink-gray-6">
						Write to the Admissions Office from the email you registered with CLAT, and quote your CLAT Admit Card Number.
					</p>
					<a
						v-if="boot.admissions_email"
						:href="`mailto:${boot.admissions_email}`"
						class="mt-3 inline-flex items-center gap-1.5 text-base-medium text-clat-accent hover:underline"
					>
						<span class="lucide-mail size-4" aria-hidden="true" />{{ boot.admissions_email }}
					</a>
					<p class="mt-3 border-t border-outline-gray-1 pt-3 text-p-sm text-ink-gray-5">After you log in, you can also raise a ticket from the Helpdesk tab.</p>
				</aside>
			</div>
		</div>
	</div>
</template>

<script setup>
import { ref } from "vue";
import { boot } from "../../stores/portal";
import PublicDocuments from "../common/PublicDocuments.vue";
import AuthCard from "./AuthCard.vue";

const POINTS = [
	{ label: "Log in with your CLAT Admit Card Number", icon: "lucide-id-card" },
	{ label: "First visit: we email you a link to set a password", icon: "lucide-mail-check" },
	{ label: "Save your form as a draft and come back any time", icon: "lucide-save" },
];

// the same five steps as the progress list after login (components/layout/ProcessSteps.vue)
const STEPS = [
	{ label: "Application form", note: "Fill in the form and upload your documents", icon: "lucide-file-pen-line" },
	{ label: "Online interview", note: "Your slot is emailed after you submit", icon: "lucide-video" },
	{ label: "Documents verified", note: "Provisional verification by the office", icon: "lucide-badge-check" },
	{ label: "University Fee", note: "Pay online on this portal", icon: "lucide-indian-rupee" },
	{ label: "Reporting", note: "On campus, on the reporting date", icon: "lucide-school" },
];

const hasDocs = ref(false);
</script>
