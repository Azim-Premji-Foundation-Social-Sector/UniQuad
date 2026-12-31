<template>
	<Badge :label="status || '-'" :theme="statusTheme(status)" variant="subtle" />
</template>

<script setup>
import { Badge } from "frappe-ui";
import { statusTheme } from "../../config/statuses";

defineProps({ status: { type: String, default: "" } });
</script>
