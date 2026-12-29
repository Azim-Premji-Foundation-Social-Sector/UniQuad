<template>
	<div class="min-h-screen bg-pp-bg">
		<ViewAsBanner
			v-if="session.viewAs"
			label="Parent view"
			:name="session.viewAs.parent_name"
			:detail="[session.viewAs.relation, session.viewAs.email].filter(Boolean).join(' \u00b7 ')"
			:viewer="session.viewAs.viewer"
			:on-exit="exitParentView"
		/>
		<TopNav :menu-open="menuOpen" @toggle-menu="menuOpen = !menuOpen" />
		<div class="pp-body">
			<SideNav :open="menuOpen" @close="menuOpen = false" @select-ward="selectWard" />
			<main id="pp-main" class="pp-main min-w-0" :class="hasTabBar ? 'pb-16 md:pb-0' : ''" :aria-busy="!!session.switchingTo">
				<div class="pp-main-inner mx-auto max-w-[1400px] pb-14">
					<PreviewBar v-if="session.isPreview" @select-ward="selectWard" />
					<!-- While another ward loads, hide this ward's page at once: never a mix of two students -->
					<div v-if="session.switchingTo" role="status" aria-live="polite">
						<p class="mb-3 text-sm-medium text-ink-gray-6">Loading {{ switchingName }}'s information…</p>
						<PageSkeleton />
					</div>
					<slot v-else />
				</div>
			</main>
		</div>
		<MobileTabs />
		<InstallPrompt
			:app-name="installName"
			:brand="session.settings.primary_color || '#920c24'"
			:bottom-offset="hasTabBar && isPhone ? '4.25rem' : '0.75rem'"
			:enabled="!session.isPreview && !session.viewAs && !!session.settings.show_install_app"
		/>
		<PushPrompt
			portal="parent"
			:user="session.user.email"
			app-name="Parent Portal"
			blurb="attendance, fees and announcements for your ward."
			:brand="session.settings.primary_color || '#920c24'"
			:bottom-offset="hasTabBar && isPhone ? '4.25rem' : '0.75rem'"
			:enabled="!session.isPreview && !session.viewAs"
		/>
	</div>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import TopNav from "../components/layout/TopNav.vue";
import SideNav from "../components/layout/SideNav.vue";
import MobileTabs from "../components/layout/MobileTabs.vue";
import PreviewBar from "../components/layout/PreviewBar.vue";
import ViewAsBanner from "../../shared/ViewAsBanner.vue";
import { exitParentView } from "../composables/useSignOut";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import InstallPrompt from "../../shared/InstallPrompt.vue";
import PushPrompt from "../../shared/notifications/PushPrompt.vue";
import { session, switchWard } from "../stores/session";
import { notify } from "../utils/notify";
import { startNotifications } from "../../shared/notifications";

const route = useRoute();
const router = useRouter();
const menuOpen = ref(false);

// View as Parent: the banner sits above the navbar (index.css .slcm-viewing)
if (session.viewAs) document.body.classList.add("slcm-viewing");

// Bell, live updates, ?n= read marking and push sync (not for an admin's preview)
if (!session.isPreview) startNotifications("parent", { user: session.user.email, router, portalPath: "/parent-portal" });

const hasTabBar = computed(() => ["dashboard", "attendance", "results", "fees"].filter((k) => session.menu[k]).length > 1);
// The installed app is called "Parent Portal" (slcm/parent_portal/pwa.py app_names)
const installName = "Parent Portal";
const switchingName = computed(() => {
	const w = session.wards.find((x) => x.name === session.switchingTo);
	return w?.full_name || "the student";
});

const phoneQuery = window.matchMedia("(max-width: 767px)");
const isPhone = ref(phoneQuery.matches);
const onPhoneChange = (e) => (isPhone.value = e.matches);
phoneQuery.addEventListener("change", onPhoneChange);
onBeforeUnmount(() => phoneQuery.removeEventListener("change", onPhoneChange));

/** Switch student, then put the ward the server settled on in the address bar. */
async function selectWard(ward) {
	try {
		const active = await switchWard(ward);
		if (active && route.query.ward !== active) router.replace({ query: { ...route.query, ward: active } });
	} catch (err) {
		notify.error(err, "Couldn't load that student's information. Please try again.");
	}
}

// Back / forward, an edited address, or a first load whose ?ward= isn't the active ward (e.g. not
// this parent's): load that ward; the server falls back to the parent's own first ward.
watch(
	() => route.query.ward,
	(ward) => {
		if (ward && ward !== session.activeWard && ward !== session.switchingTo) selectWard(String(ward));
	},
);

// Close the phone drawer on Escape
function onKey(e) {
	if (e.key === "Escape") menuOpen.value = false;
}
window.addEventListener("keydown", onKey);
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
</script>
