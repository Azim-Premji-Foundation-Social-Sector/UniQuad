<template>
	<div>
		<PageHeader title="Settings" subtitle="University details, fee structure, documents, verifier teams, reminder rules and mail options for CLAT admissions" />
		<RecordEditor record-key="settings" name="CLAT Admission Settings" />
	</div>
</template>

<script setup>
import PageHeader from "../components/layout/PageHeader.vue";
import RecordEditor from "../components/records/RecordEditor.vue";
</script>
