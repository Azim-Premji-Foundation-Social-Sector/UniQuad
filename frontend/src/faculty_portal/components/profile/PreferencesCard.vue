<template>
	<!-- The faculty member's own preferences (Faculty Portal User Preferences), only the ones the
	     admin unlocked in Faculty Portal Settings > Self-Service Permissions. Saved on the server, so
	     they follow the faculty member to every device. -->
	<SectionCard title="Display & dashboard" icon="lucide-sliders-horizontal" description="Personal settings; the admin decides which ones you can change.">
		<!-- View as Faculty shows the faculty member's preferences; they are theirs to change -->
		<fieldset class="min-w-0 space-y-6" :disabled="!!session.viewAs">
			<div v-if="gates.allow_font_size_override || gates.allow_density_override" class="grid gap-4 sm:grid-cols-2">
				<FormControl v-if="gates.allow_font_size_override" v-model="form.font_size_pref" type="select" label="Text size" :options="sizeOptions" />
				<FormControl v-if="gates.allow_density_override" v-model="form.layout_density_pref" type="select" label="Layout density" :options="densityOptions" />
			</div>
			<fieldset v-if="gates.allow_dashboard_customization" class="space-y-3">
				<legend class="mb-2 text-sm-semibold text-ink-gray-9">Dashboard panels</legend>
				<Switch v-for="p in panels" :key="p.field" v-model="shown[p.field]" :label="p.label" :description="p.description" />
			</fieldset>
			<p v-if="session.viewAs" class="flex items-center gap-2 border-t border-fp-border pt-4 text-sm text-ink-gray-6">
				<span class="lucide-lock size-4 shrink-0" aria-hidden="true" />
				These are {{ session.viewAs.faculty_name }}'s own settings. They can't be changed in faculty view.
			</p>
			<div v-else class="flex justify-end gap-2 border-t border-fp-border pt-4">
				<Button label="Reset" :disabled="!dirty" @click="load" />
				<Button variant="solid" class="fp-btn-brand" icon-left="lucide-save" label="Save preferences" :loading="saving" :disabled="!dirty || session.isPreview" @click="save" />
			</div>
		</fieldset>
	</SectionCard>
</template>

<script setup>
import { computed, reactive, ref } from "vue";
import { Button, FormControl, Switch, toast } from "frappe-ui";
import SectionCard from "../common/SectionCard.vue";
import { facultyPortalApi } from "../../services/facultyPortal";
import { applyBoot, session } from "../../stores/session";
import { applyTheme } from "../../utils/theme";
import { notify } from "../../utils/notify";

const o = (v) => ({ label: v, value: v });
const sizeOptions = [{ label: "Portal default", value: "" }, ...["Small", "Normal", "Large"].map(o)];
const densityOptions = [{ label: "Portal default", value: "" }, ...["Compact", "Normal"].map(o)];
const panels = [
	{ field: "hide_today_schedule", label: "Today's schedule", description: "Today's and upcoming sessions" },
	{ field: "hide_pending_evaluations", label: "Pending tasks", description: "Attendance and participation still to record" },
	{ field: "hide_class_statistics", label: "Class statistics", description: "Courses, students and attendance task tiles" },
];

const gates = computed(() => session.prefs.gates || {});
const form = reactive({});
const shown = reactive({});
let saved = "";
function snapshot() {
	return JSON.stringify({ ...form, ...shown });
}
function load() {
	const p = session.prefs;
	Object.assign(form, {
		font_size_pref: p.font_size_pref || "",
		layout_density_pref: p.layout_density_pref || "",
	});
	for (const x of panels) shown[x.field] = !p[x.field];
	saved = snapshot();
	tick.value++;
}
const tick = ref(0);
load();
const dirty = computed(() => (tick.value, snapshot() !== saved));

const saving = ref(false);
async function save() {
	saving.value = true;
	try {
		const payload = {};
		if (gates.value.allow_font_size_override) payload.font_size_pref = form.font_size_pref;
		if (gates.value.allow_density_override) payload.layout_density_pref = form.layout_density_pref;
		if (gates.value.allow_dashboard_customization) for (const x of panels) payload[x.field] = shown[x.field] ? 0 : 1;
		const boot = await facultyPortalApi.savePreferences(payload);
		applyBoot(boot);
		applyTheme(session.settings);
		load();
		toast.success("Preferences saved");
	} catch (err) {
		notify.error(err, "Couldn't save your preferences.");
	} finally {
		saving.value = false;
	}
}
</script>
