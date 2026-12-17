<template>
	<div class="flex min-h-screen items-center justify-center px-4 py-6" style="font-family: var(--login-font)">
		<main class="w-full max-w-[500px] login-card px-5 py-6 sm:px-8 sm:py-7">
			<!-- Brand: logo + institution name (Student Portal Settings), left-aligned with the form, two lines -->
			<div class="mb-5 flex items-center gap-4">
				<img v-if="brand.logo" :src="brand.logo" :alt="brand.title" class="h-14 w-auto shrink-0 object-contain sm:h-16" />
				<span v-else class="lucide-graduation-cap size-12 shrink-0 text-[var(--login-brand)]" aria-hidden="true" />
				<!-- One line per span: the name breaks evenly at its middle -->
				<div class="min-w-0 text-[1.45rem] leading-tight text-[var(--login-brand)] sm:text-[1.6rem]">
					<span v-for="(line, i) in titleLines" :key="i" class="block whitespace-nowrap max-sm:whitespace-normal">{{
						line
					}}</span>
				</div>
			</div>

			<h1 class="text-center text-xl font-semibold text-ink-gray-9">Sign in</h1>
			<p class="mb-4 mt-1 text-center text-sm text-ink-gray-6">{{ subtitle }}</p>

			<!-- Full width, lined up with the fields below; stacked on phones -->
			<TabButtons v-model="tab" :options="tabOptions" :vertical="narrow" fluid class="login-tabs mb-5 w-full" />

			<!-- Top banner for Google SSO / cross-tab notices so it is always visible above any form -->
			<div aria-live="polite" class="mb-4" v-if="pageError">
				<Alert
					:theme="pageAlert.theme"
					:title="pageAlert.title"
					:description="pageError"
					:role="pageAlert.theme === 'red' ? 'alert' : 'status'"
					dismissible
					@dismiss="clearPageError"
				/>
			</div>

			<!-- Staff: password and/or Google -->
			<section v-if="tab === 'staff'" class="space-y-4" aria-label="Staff sign-in">
				<PasswordSignIn
					v-if="tabs.staff.password"
					key="staff"
					ref="passwordForm"
					tab="staff"
					:redirect-to="redirectTo"
					@clear-external-error="clearPageError"
					@message-change="formHasMessage = $event"
					@wrong-tab="moveToTab"
				/>
				<Divider v-if="tabs.staff.password && tabs.staff.google" />
				<GoogleButton
					v-if="tabs.staff.google"
					tab="staff"
					:redirect-to="redirectTo"
					@start="onGoogleStart"
					@error="onGoogleError"
				/>
				<Alert
					v-if="!tabs.staff.password && !tabs.staff.google && !pageError"
					theme="amber"
					title="Not available"
					description="Staff sign-in is not available right now. Please contact the IT office."
				/>
			</section>

			<!-- Faculty & Student: password (when enabled in portal settings) and/or Google -->
			<section v-else-if="tab === 'faculty-student'" class="space-y-4" aria-label="Faculty and Student sign-in">
				<template v-if="fs.password || fs.google">
					<PasswordSignIn
						v-if="fs.password"
						key="faculty-student"
						ref="passwordForm"
						tab="faculty-student"
						:redirect-to="redirectTo"
						@clear-external-error="clearPageError"
						@message-change="formHasMessage = $event"
						@wrong-tab="moveToTab"
					/>
					<Divider v-if="fs.password && fs.google" />
					<div v-if="fs.google" class="space-y-2.5">
						<p v-if="!fs.password" class="text-center text-sm text-ink-gray-7">
							Please sign in with your institutional Google account<span v-if="domains">
								(<b class="font-semibold">{{ domains }}</b>)</span
							>.
						</p>
						<GoogleButton
							tab="faculty-student"
							:redirect-to="redirectTo"
							@start="onGoogleStart"
							@error="onGoogleError"
						/>
						<p v-if="fs.password && domains" class="text-center text-xs text-ink-gray-5">
							Institutional Google accounts: <span class="font-medium text-ink-gray-7">{{ domains }}</span>
						</p>
					</div>
					<Alert
						v-if="facultyStudentNote && !pageError && !formHasMessage"
						theme="amber"
						title="Please note"
						:description="facultyStudentNote"
					/>
				</template>
				<Alert
					v-else-if="!pageError"
					theme="amber"
					title="Sign-in disabled"
					description="Faculty and student sign-in is currently turned off. Please contact the administration office if you need access."
				/>
			</section>

			<!-- Parent & Guardian: password and/or Google -->
			<section v-else class="space-y-4" aria-label="Parent and Guardian sign-in">
				<PasswordSignIn
					v-if="tabs.parent.password"
					key="parent"
					ref="passwordForm"
					tab="parent"
					:redirect-to="redirectTo"
					@clear-external-error="clearPageError"
					@message-change="formHasMessage = $event"
					@wrong-tab="moveToTab"
				/>
				<Divider v-if="tabs.parent.password && tabs.parent.google" />
				<GoogleButton
					v-if="tabs.parent.google"
					tab="parent"
					:redirect-to="redirectTo"
					@start="onGoogleStart"
					@error="onGoogleError"
				/>
				<Alert
					v-if="!tabs.parent.password && !tabs.parent.google && !pageError"
					theme="amber"
					title="Not available"
					description="Parent sign-in is not available right now. Please contact the administration office."
				/>
			</section>

			<p class="mt-5 flex items-center justify-center gap-1.5 text-center text-xs text-[var(--login-brand)]">
				<span class="lucide-info size-3.5 shrink-0" aria-hidden="true" />
				<span>Cookies must be enabled in your browser to sign in.</span>
			</p>
		</main>
		<!-- /parent, /faculty and /student/login (the Portal apps' sign-in pages): offer to install the app when enabled -->
		<InstallPrompt
			v-if="pwa"
			:app-name="pwa.app_name"
			:icon="pwa.icon"
			:blurb="pwa.blurb"
			:brand="brand.primary"
			:enabled="pwa.enabled !== false"
		/>
	</div>
</template>

<script setup>
import { computed, h, nextTick, onUnmounted, ref, watch } from "vue";
import { Alert, TabButtons } from "frappe-ui";
import GoogleButton from "./components/GoogleButton.vue";
import PasswordSignIn from "./components/PasswordSignIn.vue";
import InstallPrompt from "../shared/InstallPrompt.vue";

const props = defineProps({
	config: { type: Object, required: true },
});

const brand = props.config.brand;
const tabs = props.config.tabs;
const redirectTo = props.config.redirect_to || "";
// Set by www/parent/index.py, www/faculty/index.py and www/student/login.py only: this page is an installable app's front door
const pwa = props.config.pwa || null;

// Split a long institution name at the space nearest its middle: two even lines.
const titleLines = (() => {
	const title = (brand.title || "").trim();
	if (title.length <= 24) return [title];
	const mid = title.length / 2;
	let best = -1;
	for (let i = 0; i < title.length; i++) {
		if (title[i] === " " && (best < 0 || Math.abs(i - mid) < Math.abs(best - mid))) best = i;
	}
	if (best < 0) return [title];
	let first = title.slice(0, best);
	let second = title.slice(best + 1);
	// A small connecting word ends the first line ("…School of / India University"), not starts the second.
	const [lead, ...rest] = second.split(" ");
	if (rest.length && /^(of|and|&|for|the|in|at)$/i.test(lead)) {
		first += " " + lead;
		second = rest.join(" ");
	}
	return [first, second];
})();

const tab = ref(props.config.tab);
const pageError = ref(props.config.error || "");
const pageErrorCode = ref(props.config.error_code || "");
const formHasMessage = ref(false);
const passwordForm = ref(null);
const fs = computed(() => tabs["faculty-student"]);
const isTabGuidance = computed(
	() => pageErrorCode.value.startsWith("wrong_tab_") || pageErrorCode.value === "extra_roles",
);
const pageAlert = computed(() => {
	if (!isTabGuidance.value) return { theme: "red", title: "Couldn't sign you in" };
	const tabTitles = {
		staff: "Please sign in on the Staff tab",
		"faculty-student": "Please sign in on the Faculty & Student tab",
		parent: "Please sign in on the Parent & Guardian tab",
	};
	return { theme: "amber", title: tabTitles[tab.value] || "Please sign in here" };
});

// Faculty & Student first: most people signing in are faculty or students
const tabOptions = [
	{ value: "faculty-student", label: "Faculty & Student", iconLeft: "lucide-graduation-cap" },
	{ value: "staff", label: "Staff", iconLeft: "lucide-briefcase" },
	{ value: "parent", label: "Parent & Guardian", iconLeft: "lucide-users" },
];

// Three labels don't fit side by side on a phone.
const phoneQuery = window.matchMedia("(max-width: 520px)");
const narrow = ref(phoneQuery.matches);
const onMediaChange = (e) => (narrow.value = e.matches);
phoneQuery.addEventListener("change", onMediaChange);
onUnmounted(() => phoneQuery.removeEventListener("change", onMediaChange));

function methodText(pw, google) {
	if (pw && google) return "credentials or Google";
	if (pw) return "email or username and password";
	if (google) return "Google";
	return "";
}

const subtitle = computed(() => {
	if (tab.value === "staff") return "Sign in with your staff account or institutional Google account.";
	if (tab.value === "parent") return "Sign in to follow your ward's attendance, results and fees.";
	const {
		google,
		faculty,
		student,
		faculty_google: fGoog = google && faculty,
		student_google: sGoog = google && student,
		faculty_password: fPw,
		student_password: sPw,
	} = fs.value;
	const fMethod = methodText(fPw, fGoog);
	const sMethod = methodText(sPw, sGoog);
	if (!fMethod && !sMethod) return "Faculty and student sign-in is currently unavailable.";
	if (fMethod && sMethod) {
		if (fMethod === sMethod) {
			return fPw && fGoog
				? "Sign in with your account credentials or Google."
				: fPw
					? "Sign in with your email or username and password."
					: "Faculty and students sign in with Google.";
		}
		return `Faculty sign in with ${fMethod}. Students sign in with ${sMethod}.`;
	}
	return fMethod ? `Faculty sign in with ${fMethod}.` : `Students sign in with ${sMethod}.`;
});

const domains = computed(() => fs.value.domains.map((d) => "@" + d).join(", "));

// Explain partial availability when one of the two groups has sign-in completely disabled.
const facultyStudentNote = computed(() => {
	const {
		faculty,
		student,
		google,
		faculty_google: fGoog = google && faculty,
		student_google: sGoog = google && student,
		faculty_password: fPw,
		student_password: sPw,
	} = fs.value;
	const facultyCanSignIn = Boolean(fGoog || fPw);
	const studentCanSignIn = Boolean(sGoog || sPw);

	if (!facultyCanSignIn && studentCanSignIn) {
		return "Faculty sign-in is currently disabled. Students can still sign in.";
	}
	if (!studentCanSignIn && facultyCanSignIn) {
		return "Student sign-in is currently disabled. Faculty can still sign in.";
	}
	return "";
});

const Divider = () =>
	h("div", { class: "my-4 flex items-center gap-3 text-xs text-ink-gray-5" }, [
		h("span", { class: "h-px flex-1 bg-outline-gray-2" }),
		"or",
		h("span", { class: "h-px flex-1 bg-outline-gray-2" }),
	]);

// Keep ?tab= in the address bar, so a refresh or a shared link opens the same tab.
// On arrival too: plain /login shows as /login?tab=staff (the server's default tab).
const startUrl = new URL(window.location.href);
if (startUrl.searchParams.get("tab") !== tab.value) {
	startUrl.searchParams.set("tab", tab.value);
	window.history.replaceState(null, "", startUrl.pathname + "?" + startUrl.searchParams);
}

function clearPageError() {
	pageError.value = "";
	pageErrorCode.value = "";
}

function onGoogleStart() {
	clearPageError();
	passwordForm.value?.clearMessage?.();
}

function onGoogleError(message) {
	passwordForm.value?.clearMessage?.();
	pageErrorCode.value = "";
	pageError.value = message;
}

// The server refused a sign-in made on the wrong tab: open the account's own
// tab and show why there (after the tab watcher below has cleared old errors).
async function moveToTab({ tab: target, message, code = "" }) {
	tab.value = target;
	await nextTick();
	pageErrorCode.value = code || "wrong_tab_" + target;
	pageError.value = message;
}

watch(tab, (value) => {
	clearPageError();
	formHasMessage.value = false;
	const url = new URL(window.location.href);
	url.searchParams.set("tab", value);
	url.searchParams.delete("error");
	window.history.replaceState(null, "", url.pathname + "?" + url.searchParams);
});
</script>
