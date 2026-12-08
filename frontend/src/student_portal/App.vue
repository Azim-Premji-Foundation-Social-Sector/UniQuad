<template>
	<!-- FrappeUIProvider once: it renders toasts and dialog.* -->
	<FrappeUIProvider>
		<NotAStudent v-if="session.notAStudent" />
		<PortalLayout v-else>
			<RouterView />
		</PortalLayout>
	</FrappeUIProvider>
</template>

<script setup>
import { FrappeUIProvider } from "frappe-ui";
import NotAStudent from "./components/layout/NotAStudent.vue";
import PortalLayout from "./layouts/PortalLayout.vue";
import { session } from "./stores/session";
</script>
