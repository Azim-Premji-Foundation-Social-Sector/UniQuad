<template>
	<!-- Candidate card, the steps and the progress on the left (top on phones); the open step on the right -->
	<div class="grid gap-5 lg:grid-cols-[290px_minmax(0,1fr)] lg:items-start lg:pb-11">
		<aside class="min-w-0 space-y-4 lg:sticky lg:top-4">
			<ProfileCard :profile="portal.state.profile" />
			<TabNav class="hidden lg:block" />
			<ProcessSteps class="hidden lg:block" />
		</aside>
		<!-- phones / tablets: the steps as a bottom tab bar (fixed, so it takes no grid space) -->
		<MobileTabs />
		<!-- desktop: the open step runs down to the bottom of the left column. The page's last card grows:
		     the one before StepFooter (Submit has two cards; Overview ends with a phone-only progress card),
		     or the only one. Taller content just makes the row taller. StepFooter hangs below (lg:pb-11). -->
		<div
			class="min-w-0 lg:flex lg:flex-col lg:self-stretch lg:[&>section:nth-last-child(2)]:flex-1 lg:[&>section:only-child]:flex-1"
		>
			<slot />
		</div>
	</div>
</template>

<script setup>
import MobileTabs from "../components/layout/MobileTabs.vue";
import ProcessSteps from "../components/layout/ProcessSteps.vue";
import ProfileCard from "../components/layout/ProfileCard.vue";
import TabNav from "../components/layout/TabNav.vue";
import { portal } from "../stores/portal";
</script>
