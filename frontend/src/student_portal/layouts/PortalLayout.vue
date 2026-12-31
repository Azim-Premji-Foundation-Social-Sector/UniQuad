<template>
	<div class="min-h-dvh bg-sp-bg">
		<ViewAsBanner
			v-if="session.viewAs"
			label="Student view"
			:name="session.viewAs.student_name"
			:detail="session.viewAs.student_id"
			:viewer="session.viewAs.viewer"
			:on-exit="exitStudentView"
		/>
		<TopNav :menu-open="menuOpen" @toggle-menu="menuOpen = !menuOpen" />
		<div class="sp-body">
			<SideNav :open="menuOpen" :mini="compact" :can-expand="!isTablet" @close="menuOpen = false" @toggle-mini="toggleMini" />
			<main id="sp-main" class="sp-main min-w-0 pb-16 md:pb-0" :class="compact ? 'sp-main-mini' : ''">
				<div class="sp-main-inner mx-auto max-w-[1440px] pb-14">
					<slot />
				</div>
			</main>
		</div>
		<MobileTabs @more="menuOpen = true" />
		<InstallPrompt
			app-name="Student Portal"
			icon="/assets/slcm/pwa/student/icon-192.png"
			blurb="your courses, attendance, exams and fees in one tap."
			:brand="session.settings.primary_color || '#920c24'"
			:bottom-offset="isPhone ? '4.25rem' : '0.75rem'"
			:enabled="!session.viewAs && !!session.settings.show_install_app"
		/>
		<PushPrompt
			portal="student"
			:user="session.user.email"
			app-name="Student Portal"
			blurb="fee reminders, payments, announcements and attendance."
			:brand="session.settings.primary_color || '#920c24'"
			:bottom-offset="isPhone ? '4.25rem' : '0.75rem'"
			:enabled="!session.viewAs"
		/>
	</div>
</template>

<script setup>
import { computed, onBeforeUnmount, ref } from "vue";
import TopNav from "../components/layout/TopNav.vue";
import SideNav from "../components/layout/SideNav.vue";
import MobileTabs from "../components/layout/MobileTabs.vue";
import ViewAsBanner from "../../shared/ViewAsBanner.vue";
import { exitStudentView } from "../composables/useSignOut";
import InstallPrompt from "../../shared/InstallPrompt.vue";
import PushPrompt from "../../shared/notifications/PushPrompt.vue";
import { session } from "../stores/session";
import { useRouter } from "vue-router";
import { startNotifications } from "../../shared/notifications";

const menuOpen = ref(false);

// View as Student: the banner sits above the navbar (index.css .slcm-viewing)
if (session.viewAs) document.body.classList.add("slcm-viewing");

// Bell, live updates, ?n= read marking and push sync
const router = useRouter();
startNotifications("student", { user: session.user.email, router, portalPath: "/student-portal" });

// Desktop sidebar collapsed to icons (the old portal's "sp-sidebar-mini" preference)
const mini = ref(readMini());
function readMini() {
	try {
		return localStorage.getItem("sp-sidebar-mini") === "1";
	} catch {
		return false;
	}
}
function toggleMini() {
	mini.value = !mini.value;
	try {
		localStorage.setItem("sp-sidebar-mini", mini.value ? "1" : "0");
	} catch {
		// storage blocked: lasts for this page only
	}
}

const phoneQuery = window.matchMedia("(max-width: 767px)");
const isPhone = ref(phoneQuery.matches);
const onPhoneChange = (e) => (isPhone.value = e.matches);
phoneQuery.addEventListener("change", onPhoneChange);
onBeforeUnmount(() => phoneQuery.removeEventListener("change", onPhoneChange));

// Tablets (768–1023px): the full sidebar would leave the page ~500px, so it shows icons only
const tabletQuery = window.matchMedia("(min-width: 768px) and (max-width: 1023px)");
const isTablet = ref(tabletQuery.matches);
const onTabletChange = (e) => (isTablet.value = e.matches);
tabletQuery.addEventListener("change", onTabletChange);
onBeforeUnmount(() => tabletQuery.removeEventListener("change", onTabletChange));
const compact = computed(() => mini.value || isTablet.value);

// Close the phone drawer on Escape
function onKey(e) {
	if (e.key === "Escape") menuOpen.value = false;
}
window.addEventListener("keydown", onKey);
onBeforeUnmount(() => window.removeEventListener("keydown", onKey));
</script>
