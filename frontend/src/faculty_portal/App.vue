<template>
	<!-- FrappeUIProvider once: it renders toasts and dialog.* -->
	<FrappeUIProvider>
		<NotAFaculty v-if="session.notAFaculty" />
		<PortalLayout v-else>
			<RouterView />
		</PortalLayout>
	</FrappeUIProvider>
</template>

<script setup>
import { FrappeUIProvider } from "frappe-ui";
import NotAFaculty from "./components/layout/NotAFaculty.vue";
import PortalLayout from "./layouts/PortalLayout.vue";
import { session } from "./stores/session";
</script>
