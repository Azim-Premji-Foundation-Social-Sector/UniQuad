<template>
	<!-- Push notifications on this device + the user's devices. The user can't pick categories:
	     the institution decides what is sent. No overlays, so it also works embedded in the
	     server-rendered Student Portal page. -->
	<div class="flex flex-col gap-4">
		<section class="rounded-6 border border-outline-gray-2 bg-surface-base p-4 sm:p-5">
			<div class="flex flex-wrap items-start justify-between gap-3">
				<div class="min-w-0">
					<h2 class="text-base font-semibold text-ink-gray-9">Push notifications on this device</h2>
					<p class="mt-1 max-w-prose text-p-sm text-ink-gray-6">{{ intro }}</p>
				</div>
				<span class="inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold" :class="statusClass">
					<span :class="[statusIcon, 'size-3.5']" aria-hidden="true" />{{ statusLabel }}
				</span>
			</div>

			<div v-if="state === 'needs-install'" class="mt-3 text-p-sm text-ink-gray-7">
				<ol class="list-decimal space-y-1 pl-5">
					<li>Tap the <b>Share</b> button in Safari.</li>
					<li>Choose <b>Add to Home Screen</b>.</li>
					<li>Open the {{ appName }} from the new icon and turn notifications on here.</li>
				</ol>
				<p class="mt-2 text-xs text-ink-gray-5">Needs iOS or iPadOS 16.4 or later.</p>
			</div>
			<div v-else-if="state === 'denied'" class="mt-3 text-p-sm text-ink-gray-7">
				<p>Your browser blocks notifications from this site. To allow them:</p>
				<ol class="mt-1 list-decimal space-y-1 pl-5">
					<li v-for="(step, i) in unblockSteps" :key="i">{{ step }}</li>
				</ol>
				<p class="mt-2 text-xs text-ink-gray-5">Then come back here and press Turn on.</p>
			</div>

			<div class="mt-4 flex flex-wrap gap-2">
				<button
					v-if="canTurnOn"
					type="button"
					class="nt-accent-bg inline-flex h-9 items-center gap-1.5 rounded-4 px-4 text-sm font-semibold disabled:opacity-60"
					:disabled="working"
					@click="turnOn"
				>
					<span :class="[working ? 'lucide-loader-circle animate-spin' : 'lucide-bell', 'size-4']" aria-hidden="true" />
					Turn on
				</button>
				<template v-if="state === 'on'">
					<button type="button" class="inline-flex h-9 items-center gap-1.5 rounded-4 border border-outline-gray-2 bg-surface-base px-3 text-sm font-medium text-ink-gray-8 hover:bg-surface-gray-1 disabled:opacity-60" :disabled="working" @click="test">
						<span class="lucide-send size-4" aria-hidden="true" />Send a test notification
					</button>
					<button type="button" class="inline-flex h-9 items-center gap-1.5 rounded-4 px-3 text-sm font-medium text-ink-gray-6 hover:bg-surface-gray-1 disabled:opacity-60" :disabled="working" @click="turnOff">
						Turn off on this device
					</button>
				</template>
			</div>
			<p v-if="message" class="mt-3 text-p-sm" :class="messageTone === 'error' ? 'text-ink-red-4' : 'text-ink-gray-7'" role="status">{{ message }}</p>
		</section>

		<section class="rounded-6 border border-outline-gray-2 bg-surface-base p-4 sm:p-5">
			<div class="flex flex-wrap items-baseline justify-between gap-2">
				<h2 class="text-base font-semibold text-ink-gray-9">Your devices</h2>
				<span class="text-xs text-ink-gray-5">{{ devices.length }} with push on</span>
			</div>
			<div v-if="!devicesLoaded" class="mt-3 h-12 animate-pulse rounded-4 bg-surface-gray-2" />
			<p v-else-if="!devices.length" class="mt-2 text-p-sm text-ink-gray-5">No device gets push notifications yet.</p>
			<ul v-else class="mt-2 divide-y divide-outline-gray-1">
				<li v-for="d in devices" :key="d.name" class="flex flex-wrap items-center gap-x-3 gap-y-2 py-3">
					<span :class="[/iphone|ipad|android/i.test(d.device_label) ? 'lucide-smartphone' : 'lucide-monitor', 'size-5 text-ink-gray-5']" aria-hidden="true" />
					<div class="min-w-0 flex-[1_1_12rem]">
						<div class="flex flex-wrap items-center gap-2 text-sm font-medium text-ink-gray-9">
							{{ d.device_label || "Browser" }}
							<span v-if="d.endpoint_hash === thisHash" class="nt-tone-accent rounded-full px-2 py-px text-2xs font-semibold">This device</span>
						</div>
						<div class="text-xs text-ink-gray-5">
							Added {{ formatDate(d.creation) }} · {{ d.last_success_on ? `last notification ${formatDate(d.last_success_on)}` : "no notifications yet" }}
						</div>
					</div>
					<div v-if="confirming === d.name" class="flex flex-wrap items-center gap-2">
						<span class="text-xs text-ink-gray-7">Stop notifications on this device?</span>
						<button type="button" class="h-8 rounded-4 bg-surface-red-5 px-3 text-xs font-semibold text-ink-white hover:bg-surface-red-6" @click="remove(d)">Remove</button>
						<button type="button" class="h-8 rounded-4 border border-outline-gray-2 px-3 text-xs font-medium text-ink-gray-7" @click="confirming = ''">Cancel</button>
					</div>
					<button v-else type="button" class="h-8 rounded-4 border border-outline-gray-2 px-3 text-xs font-medium text-ink-gray-7 hover:bg-surface-gray-1" @click="confirming = d.name">Remove</button>
				</li>
			</ul>
		</section>

		<p class="text-xs text-ink-gray-5">
			The institution decides which updates are sent. Turning push off never removes anything from your notification history.
		</p>
	</div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import { notificationsApi } from "./api";
import { currentSubscription, endpointHash, isIOS, permission, pushSubscribe, pushSupport, pushUnsubscribe } from "./push";

const props = defineProps({
	portal: { type: String, required: true },
	user: { type: String, default: "" },
	appName: { type: String, default: "portal" },
});

const api = notificationsApi(props.portal);
const support = pushSupport();
const perm = ref(permission());
const enabled = ref(true);
const subscribed = ref(false);
const working = ref(false);
const message = ref("");
const messageTone = ref("info");
const devices = ref([]);
const devicesLoaded = ref(false);
const thisHash = ref("");
const confirming = ref("");

// on | off | denied | needs-install | insecure | unsupported | disabled
const state = computed(() => {
	if (support !== "ok") return support;
	if (!enabled.value) return "disabled";
	if (perm.value === "denied") return "denied";
	return subscribed.value ? "on" : "off";
});
const canTurnOn = computed(() => state.value === "off" || state.value === "denied");

const STATUS = {
	on: ["On", "lucide-check", "nt-tone-success"],
	off: ["Off", "lucide-bell-off", "bg-surface-gray-2 text-ink-gray-7"],
	denied: ["Blocked in the browser", "lucide-circle-alert", "nt-tone-danger"],
	"needs-install": ["Install the app first", "lucide-smartphone", "nt-tone-warning"],
	insecure: ["Needs a secure (https) address", "lucide-lock", "bg-surface-gray-2 text-ink-gray-7"],
	unsupported: ["Not available in this browser", "lucide-info", "bg-surface-gray-2 text-ink-gray-7"],
	disabled: ["Switched off", "lucide-bell-off", "bg-surface-gray-2 text-ink-gray-7"],
};
const statusLabel = computed(() => STATUS[state.value][0]);
const statusIcon = computed(() => STATUS[state.value][1]);
const statusClass = computed(() => STATUS[state.value][2]);

const intro = computed(
	() =>
		({
			on: "You'll get alerts on this device even when the portal is closed.",
			off: "Push is on by default, but this device isn't getting notifications. Turn on to get alerts here even when the portal is closed. Your browser may ask for permission.",
			denied: "Notifications are blocked for this site. You'll still see everything on the bell and on the Notifications page.",
			"needs-install": "On iPhone and iPad, only apps added to the Home Screen can get notifications.",
			insecure: "Browsers only allow push notifications on a secure (https) address.",
			unsupported: "This browser can't receive push notifications. Use a recent Chrome, Edge, Firefox or Safari. Everything still appears on the bell and on the Notifications page.",
			disabled: "The institution has switched push notifications off. Everything still appears on the bell and on the Notifications page.",
		})[state.value],
);

const unblockSteps = computed(() => {
	const ua = navigator.userAgent;
	if (/android/i.test(ua)) return ["Tap ⋮ › Settings › Site settings › Notifications.", "Find this site and set it to Allow."];
	if (isIOS) return ["Open the Settings app › Notifications.", `Find ${props.appName} and turn on Allow Notifications.`];
	if (/firefox/i.test(ua)) return ["Click the lock icon in the address bar.", "Clear Blocked next to Send notifications."];
	if (/safari/i.test(ua) && !/chrome|edg/i.test(ua)) return ["Open Safari › Settings › Websites › Notifications.", "Set this site to Allow."];
	return ["Click the icon at the left of the address bar.", "Open Site settings and set Notifications to Allow."];
});

function say(text, tone = "info") {
	message.value = text;
	messageTone.value = tone;
}

function formatDate(value) {
	const d = new Date(String(value || "").replace(" ", "T"));
	return Number.isNaN(d.getTime()) ? "" : d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

async function loadDevices() {
	try {
		devices.value = await api.devices();
	} catch {
		devices.value = [];
	} finally {
		devicesLoaded.value = true;
	}
}

async function readThisDevice() {
	const sub = await currentSubscription(props.portal).catch(() => null);
	thisHash.value = sub ? await endpointHash(sub.endpoint) : "";
	subscribed.value = !!sub && devices.value.some((d) => d.endpoint_hash === thisHash.value);
}

onMounted(async () => {
	try {
		const config = await api.pushConfig();
		enabled.value = !!config.enabled;
	} catch {
		/* shown as unavailable below if it really is */
	}
	await loadDevices();
	await readThisDevice();
});

async function turnOn() {
	// No await before pushSubscribe: the permission prompt must come straight from this tap
	working.value = true;
	say("");
	try {
		const result = await pushSubscribe(props.portal, props.user);
		perm.value = permission();
		if (result === "denied") say("Notifications were blocked. Follow the steps above to allow them.", "error");
		else if (result === "dismissed") say("Permission wasn't given. Press Turn on to try again.");
		else say("Done. This device will now get notifications.");
	} catch (e) {
		say(e.message || "Couldn't turn on notifications. Please try again.", "error");
	} finally {
		await loadDevices();
		await readThisDevice();
		working.value = false;
	}
}

async function turnOff() {
	working.value = true;
	try {
		await pushUnsubscribe(props.portal, props.user);
		say("Push is off on this device. Notifications still appear in the portal.");
	} finally {
		await loadDevices();
		await readThisDevice();
		working.value = false;
	}
}

async function test() {
	working.value = true;
	try {
		const sub = await currentSubscription(props.portal);
		const outcome = sub ? await api.sendTest(sub.endpoint) : "Failed";
		if (outcome === "Sent") say("Test sent. It should appear on this device in a few seconds.");
		else if (outcome === "Expired") {
			say("This device's subscription has expired. Press Turn on again.", "error");
			await pushUnsubscribe(props.portal, props.user, { optOut: false });
		} else say("The push service didn't accept the test. Please try again later.", "error");
	} catch (e) {
		say(e.message, "error");
	} finally {
		await loadDevices();
		await readThisDevice();
		working.value = false;
	}
}

async function remove(device) {
	confirming.value = "";
	try {
		if (device.endpoint_hash === thisHash.value) await pushUnsubscribe(props.portal, props.user);
		else await api.unregister({ name: device.name });
		say(`${device.device_label || "Device"} removed.`);
	} catch (e) {
		say(e.message, "error");
	} finally {
		await loadDevices();
		await readThisDevice();
	}
}
</script>
