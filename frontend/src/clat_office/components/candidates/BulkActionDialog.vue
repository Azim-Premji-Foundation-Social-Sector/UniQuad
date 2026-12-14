<template>
	<Dialog v-model:open="open" :title="`${count} candidate${count === 1 ? '' : 's'} selected`" size="lg">
		<div class="space-y-4">
			<FormControl v-model="action" type="select" label="Action" :options="session.boot.bulk_actions" placeholder="Choose an action" />
			<ActionFields v-if="action" v-model="values" :action="action" />
			<p class="text-p-sm text-ink-gray-5">Each candidate is checked on its own: one that is not at the right stage is reported and left as it is. More than 20 run in the background and you get a notification.</p>
			<ErrorMessage v-if="error" :message="error" />
			<div v-if="result" class="rounded-4 bg-surface-gray-1 p-3 text-p-sm">
				<template v-if="result.queued">Started in the background for {{ result.count }} candidates. You will get a notification when it is done.</template>
				<template v-else>
					<b>{{ result.done }} done</b><template v-if="result.failed.length">, {{ result.failed.length }} not changed:</template>
					<ul v-if="result.failed.length" class="mt-2 max-h-48 space-y-1 overflow-y-auto">
						<li v-for="f in result.failed" :key="f.name"><b>{{ f.name }}</b>: {{ f.error }}</li>
					</ul>
				</template>
			</div>
		</div>
		<template #actions>
			<div class="flex justify-end gap-2">
				<Button :label="result ? 'Close' : 'Cancel'" @click="open = false" />
				<Button v-if="!result" variant="solid" label="Run" :disabled="!action" :loading="running" @click="run" />
			</div>
		</template>
	</Dialog>
</template>

<script setup>
import { Button, Dialog, ErrorMessage, FormControl } from "frappe-ui";
import { ref, watch } from "vue";
import { errorMessage } from "../../../shared/clat/notify";
import { officeApi } from "../../services/office";
import { session } from "../../stores/session";
import ActionFields from "./ActionFields.vue";

const props = defineProps({ names: { type: Array, required: true } }); // candidate names (IDs)
const emit = defineEmits(["done"]);
const open = defineModel("open", { type: Boolean, default: false });
const count = ref(0);
const action = ref("");
const values = ref({ send_mail: true });
const running = ref(false);
const error = ref("");
const result = ref(null);

watch(open, (o) => {
	if (!o) return;
	count.value = props.names.length;
	action.value = "";
	values.value = { send_mail: true };
	error.value = "";
	result.value = null;
});
watch(action, () => {
	values.value = { send_mail: true };
	error.value = "";
});

async function run() {
	running.value = true;
	error.value = "";
	try {
		const params = { ...values.value, send_mail: values.value.send_mail ? 1 : 0 };
		result.value = await officeApi.bulk(props.names, action.value, params);
		emit("done");
	} catch (err) {
		error.value = errorMessage(err);
	} finally {
		running.value = false;
	}
}
</script>
