<template>
	<!-- The faculty member's own preferences (Faculty Portal User Preferences), only the ones the
	     admin unlocked in Faculty Portal Settings > Self-Service Permissions. Saved on the server, so
	     they follow the faculty member to every device. -->
	<SectionCard title="Appearance & dashboard" icon="lucide-palette" description="Personal settings; the admin decides which ones you can change.">
		<div class="space-y-6">
			<div v-if="gates.allow_theme_override" class="grid gap-4 sm:grid-cols-2">
				<FormControl v-model="form.theme_mode" type="select" label="Theme" :options="['Follow Portal', 'Light', 'Dark'].map(o)" description="Follow Portal: use the moon button in the navbar on each device." />
				<div>
					<span class="mb-1.5 block text-xs text-ink-gray-5">Accent colour</span>
					<div class="flex items-center gap-2">
						<input :value="form.primary_color_override || portalColour" type="color" class="h-8 w-12 shrink-0 cursor-pointer rounded-3 border border-outline-gray-2 bg-transparent" aria-label="Accent colour" @input="form.primary_color_override = $event.target.value" />
						<span class="min-w-0 truncate font-mono text-sm text-ink-gray-7">{{ form.primary_color_override || "Portal default" }}</span>
						<Button v-if="form.primary_color_override" size="sm" variant="ghost" label="Use portal colour" @click="form.primary_color_override = ''" />
					</div>
				</div>
			</div>
			<div v-if="gates.allow_font_size_override || gates.allow_density_override" class="grid gap-4 sm:grid-cols-2">
				<FormControl v-if="gates.allow_font_size_override" v-model="form.font_size_pref" type="select" label="Text size" :options="sizeOptions" />
				<FormControl v-if="gates.allow_density_override" v-model="form.layout_density_pref" type="select" label="Layout density" :options="densityOptions" />
			</div>
			<fieldset v-if="gates.allow_dashboard_customization" class="space-y-3">
				<legend class="mb-2 text-sm-semibold text-ink-gray-9">Dashboard panels</legend>
				<Switch v-for="p in panels" :key="p.field" v-model="shown[p.field]" :label="p.label" :description="p.description" />
			</fieldset>
			<div class="flex justify-end gap-2 border-t border-fp-border pt-4">
				<Button label="Reset" :disabled="!dirty" @click="load" />
				<Button variant="solid" class="fp-btn-brand" icon-left="lucide-save" label="Save preferences" :loading="saving" :disabled="!dirty || session.isPreview" @click="save" />
			</div>
		</div>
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
// The admin's Primary Colour (shown on the swatch until the faculty member picks their own)
const portalColour = computed(() => session.settings.primary_color || "#920c24");
const form = reactive({});
const shown = reactive({});
let saved = "";
function snapshot() {
	return JSON.stringify({ ...form, ...shown });
}
function load() {
	const p = session.prefs;
	Object.assign(form, {
		theme_mode: p.theme_mode || "Follow Portal",
		primary_color_override: p.primary_color_override || "",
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
		if (gates.value.allow_theme_override) Object.assign(payload, { theme_mode: form.theme_mode, primary_color_override: form.primary_color_override });
		if (gates.value.allow_font_size_override) payload.font_size_pref = form.font_size_pref;
		if (gates.value.allow_density_override) payload.layout_density_pref = form.layout_density_pref;
		if (gates.value.allow_dashboard_customization) for (const x of panels) payload[x.field] = shown[x.field] ? 0 : 1;
		const boot = await facultyPortalApi.savePreferences(payload);
		applyBoot(boot);
		applyTheme(session.settings);
		applyThemeMode(form.theme_mode);
		load();
		toast.success("Preferences saved");
	} catch (err) {
		notify.error(err, "Couldn't save your preferences.");
	} finally {
		saving.value = false;
	}
}

// Light / Dark become this device's choice too; Follow Portal hands it back to the moon button
function applyThemeMode(mode) {
	try {
		if (mode === "Dark" || mode === "Light") localStorage.setItem("fp-dark", mode === "Dark" ? "1" : "0");
		else localStorage.removeItem("fp-dark");
	} catch {
		/* storage blocked */
	}
	if (mode === "Dark" || mode === "Light") document.documentElement.setAttribute("data-theme", mode === "Dark" ? "dark" : "light");
}
</script>
