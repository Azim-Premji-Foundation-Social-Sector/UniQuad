<template>
	<!-- Student photo (Show Student Photos in Attendance), else the initial -->
	<span class="flex size-10 shrink-0 items-center justify-center overflow-hidden rounded-full bg-fp-accent-soft text-sm-bold text-fp-accent sm:size-11">
		<img v-if="photo" :src="photo" alt="" class="size-full object-cover" loading="lazy" @error="failed = true" />
		<span v-else aria-hidden="true">{{ (student.student_name || "?")[0].toUpperCase() }}</span>
	</span>
</template>

<script setup>
import { computed, ref } from "vue";
import { session } from "../../stores/session";

const props = defineProps({ student: { type: Object, required: true } });
const failed = ref(false);
const photo = computed(() => (session.settings.show_student_photos_attendance && !failed.value ? props.student.student_image : ""));
</script>
