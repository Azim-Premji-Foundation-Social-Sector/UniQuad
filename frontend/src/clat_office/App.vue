<template>
	<FrappeUIProvider>
		<div v-if="!session.ready" class="mx-auto mt-[15vh] max-w-md px-4">
			<SectionCard v-if="session.error" title="We could not open the CLAT office">
				<ErrorMessage :message="session.error" />
				<Button class="mt-4" variant="solid" label="Try again" icon-left="lucide-refresh-cw" @click="loadBoot" />
			</SectionCard>
			<LoadingText v-else text="Loading..." />
		</div>
		<OfficeLayout v-else>
			<RouterView :key="`${String($route.name)}:${$route.params.name || ''}`" />
		</OfficeLayout>
	</FrappeUIProvider>
</template>

<script setup>
import { Button, ErrorMessage, FrappeUIProvider, LoadingText } from "frappe-ui";
import { onMounted } from "vue";
import SectionCard from "./components/common/SectionCard.vue";
import OfficeLayout from "./layouts/OfficeLayout.vue";
import { loadBoot, session } from "./stores/session";

onMounted(loadBoot);
</script>
