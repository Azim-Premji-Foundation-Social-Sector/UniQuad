<template>
	<!-- FrappeUIProvider once: it renders toasts and dialog.* -->
	<FrappeUIProvider>
		<NotAParent v-if="session.notAParent" />
		<PortalLayout v-else>
			<RouterView v-slot="{ Component, route }">
				<!-- Keyed by ward too: switching student remounts the page, so nothing of the
				     previous student's data can stay on screen -->
				<component :is="Component" :key="`${route.name}:${session.activeWard}`" />
			</RouterView>
		</PortalLayout>
	</FrappeUIProvider>
</template>

<script setup>
import { FrappeUIProvider } from "frappe-ui";
import NotAParent from "./components/layout/NotAParent.vue";
import PortalLayout from "./layouts/PortalLayout.vue";
import { session } from "./stores/session";
</script>
