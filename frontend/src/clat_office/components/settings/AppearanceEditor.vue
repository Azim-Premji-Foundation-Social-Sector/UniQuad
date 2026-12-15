<template>
	<!-- Settings → Appearance: the office app's name, logo, colour and fonts, with a preview.
	     Edits the settings record (`doc`); the page's Save stores them and applies them app-wide. -->
	<div class="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,1fr)_18rem]">
		<div class="flex flex-col gap-5">
			<div class="grid grid-cols-[auto_minmax(0,1fr)] items-end gap-4">
				<div>
					<span class="mb-1.5 block text-sm text-ink-gray-7">Logo</span>
					<div class="flex size-14 items-center justify-center overflow-hidden rounded-7 border border-outline-gray-2 bg-surface-gray-1">
						<img v-if="doc.app_logo" :src="doc.app_logo" alt="" class="size-full object-contain p-1" />
						<span v-else class="lucide-image size-5 text-ink-gray-4" aria-hidden="true" />
					</div>
				</div>
				<div class="flex flex-col gap-2">
					<FormControl v-model="doc.app_name" label="App name" :placeholder="DEFAULT_APPEARANCE.app_name" :disabled="!canWrite" maxlength="60" />
					<div v-if="canWrite" class="flex flex-wrap items-center gap-2">
						<input ref="fileEl" type="file" accept="image/png,image/jpeg,image/svg+xml,image/webp" class="hidden" @change="upload" />
						<Button size="sm" icon-left="lucide-upload" :loading="uploading" :label="doc.app_logo ? 'Replace logo' : 'Upload logo'" @click="fileEl.click()" />
						<Button v-if="doc.app_logo" size="sm" variant="ghost" label="Use the default mark" @click="doc.app_logo = ''" />
						<span v-if="uploadError" class="text-sm text-ink-red-4">{{ uploadError }}</span>
					</div>
				</div>
			</div>

			<div>
				<span class="mb-1.5 block text-sm text-ink-gray-7">Brand colour</span>
				<div class="flex flex-wrap items-center gap-2">
					<button
						v-for="p in COLOR_PRESETS"
						:key="p.value"
						type="button"
						class="size-8 rounded-full ring-offset-2 transition disabled:cursor-not-allowed"
						:class="same(doc.brand_color, p.value) ? 'ring-2 ring-outline-gray-5' : 'hover:ring-2 hover:ring-outline-gray-3'"
						:style="{ backgroundColor: p.value }"
						:title="p.name"
						:aria-label="p.name"
						:aria-pressed="same(doc.brand_color, p.value)"
						:disabled="!canWrite"
						@click="doc.brand_color = p.value"
					/>
					<label class="ml-2 flex items-center gap-2 rounded-5 border border-outline-gray-2 px-2 py-1">
						<input v-model="picker" type="color" class="h-6 w-8 cursor-pointer border-0 bg-transparent p-0" aria-label="Pick a colour" :disabled="!canWrite" />
						<input v-model.lazy="doc.brand_color" class="w-20 border-0 bg-transparent p-0 font-mono text-sm uppercase focus:ring-0" maxlength="7" aria-label="Colour as #RRGGBB" :readonly="!canWrite" />
					</label>
				</div>
				<div class="mt-3 flex overflow-hidden rounded-5 border border-outline-gray-2" aria-hidden="true">
					<div v-for="(c, i) in strip" :key="i" class="h-6 flex-1" :style="{ backgroundColor: c }" />
				</div>
				<p v-if="!validColour" class="mt-1.5 text-sm text-ink-red-4">Enter the colour as #RRGGBB, for example #920C24.</p>
				<p v-else-if="contrast < 4.5" class="mt-1.5 text-sm text-ink-amber-4">
					White text on this colour is hard to read (contrast {{ contrast.toFixed(1) }}:1). A darker shade works better for the top bar and buttons.
				</p>
			</div>

			<div class="grid grid-cols-1 gap-4 sm:grid-cols-2">
				<FormControl v-model="doc.body_font" type="select" label="Body font" :options="FONT_NAMES" :disabled="!canWrite" />
				<FormControl v-model="doc.heading_font" type="select" label="Heading font" :options="FONT_NAMES" :disabled="!canWrite" />
			</div>
			<p class="-mt-2 text-p-sm text-ink-gray-5">
				The preview shows your changes. Press Save at the top to use them for everyone; Discard undoes them.
			</p>
		</div>

		<!-- Preview -->
		<div class="self-start overflow-hidden rounded-xl border border-outline-gray-2 bg-surface-gray-1 text-sm shadow-sm" :style="{ fontFamily: fontStack(doc.body_font) }">
			<div class="flex items-center gap-2 px-3 py-2" :style="{ backgroundColor: shades.accent, color: shades.onAccent }">
				<span class="flex size-6 shrink-0 items-center justify-center overflow-hidden rounded bg-white" :style="{ color: shades.accent }">
					<img v-if="doc.app_logo" :src="doc.app_logo" alt="" class="size-full object-contain p-0.5" />
					<span v-else class="lucide-scale size-3.5" aria-hidden="true" />
				</span>
				<span class="truncate font-bold" :style="{ fontFamily: fontStack(doc.heading_font) }">{{ doc.app_name || DEFAULT_APPEARANCE.app_name }}</span>
			</div>
			<div class="flex flex-col gap-3 p-3">
				<div class="rounded-7 border border-outline-gray-2 bg-surface-base p-3">
					<h3 class="text-base font-bold" :style="{ color: shades.accent, fontFamily: fontStack(doc.heading_font) }">Section heading</h3>
					<p class="mt-1 text-xs text-ink-gray-6">Body text in the chosen font. The quick brown fox jumps over the lazy dog.</p>
					<div class="mt-3 flex flex-wrap gap-2">
						<span class="rounded-5 px-2.5 py-1 text-xs font-medium" :style="{ backgroundColor: shades.accent, color: shades.onAccent }">Primary</span>
						<span class="rounded-5 border bg-surface-base px-2.5 py-1 text-xs font-medium" :style="{ borderColor: shades.accent, color: shades.accent }">Outline</span>
						<span class="rounded-full px-2 py-1 text-xs font-semibold" :style="{ backgroundColor: shades.soft, color: shades.accent }">12 to verify</span>
					</div>
				</div>
				<div class="flex items-center gap-2 rounded-7 px-3 py-2 text-xs font-semibold" :style="{ backgroundColor: shades.soft, color: shades.accent }">
					<span class="lucide-circle-check size-4" aria-hidden="true" /> Highlighted menu item
				</div>
			</div>
		</div>
	</div>
</template>

<script setup>
import { Button, FormControl } from "frappe-ui";
import { computed, ref, watch } from "vue";
import { errorMessage } from "../../../shared/clat/notify";
import { recordsApi } from "../../services/records";
import { loadMeta } from "../../stores/meta";
import { COLOR_PRESETS, DEFAULT_APPEARANCE, FONTS, accentShades, fontStack, isValidHex, loadFont, shadeStrip, whiteTextContrast } from "../../utils/theme";

const props = defineProps({
	doc: { type: Object, required: true }, // the CLAT Admission Settings record being edited
});

const FONT_NAMES = Object.keys(FONTS);
const MAX_LOGO_MB = 2;

const canWrite = ref(false);
loadMeta("settings").then((m) => (canWrite.value = !!m?.can?.write)).catch(() => (canWrite.value = false));

const validColour = computed(() => isValidHex(props.doc.brand_color));
const shades = computed(() => accentShades(props.doc.brand_color));
const strip = computed(() => shadeStrip(props.doc.brand_color));
const contrast = computed(() => whiteTextContrast(props.doc.brand_color));
const same = (a, b) => String(a || "").toLowerCase() === String(b || "").toLowerCase();

// <input type="color"> only takes a valid lower-case hex
const picker = computed({
	get: () => (validColour.value ? props.doc.brand_color.toLowerCase() : DEFAULT_APPEARANCE.brand_color.toLowerCase()),
	set: (v) => (props.doc.brand_color = v.toUpperCase()),
});

// the preview needs the fonts too
watch(() => [props.doc.body_font, props.doc.heading_font], (names) => names.forEach(loadFont), { immediate: true });

const fileEl = ref(null);
const uploading = ref(false);
const uploadError = ref("");

async function upload(event) {
	const file = event.target.files?.[0];
	event.target.value = "";
	if (!file) return;
	uploadError.value = "";
	if (!file.type.startsWith("image/")) return (uploadError.value = "Choose an image (PNG, JPG, SVG or WebP).");
	if (file.size > MAX_LOGO_MB * 1024 * 1024) return (uploadError.value = `The logo can be up to ${MAX_LOGO_MB} MB.`);
	uploading.value = true;
	try {
		// public: every staff user's top bar shows it (the server refuses a private logo)
		props.doc.app_logo = await recordsApi.uploadFile(file, {
			isPrivate: false,
			doctype: "CLAT Admission Settings",
			docname: "CLAT Admission Settings",
			fieldname: "app_logo",
		});
	} catch (err) {
		uploadError.value = errorMessage(err);
	} finally {
		uploading.value = false;
	}
}
</script>
