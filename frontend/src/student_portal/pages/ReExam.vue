<template>
	<div class="space-y-4">
		<PageHeader title="Re-Exam" />
		<PageSkeleton v-if="page.loading && !data" :blocks="['table-5']" what="re-exam applications" />
		<LoadError v-else-if="page.error && !data" what="your re-exam courses" :error="page.error" :loading="page.loading" @retry="page.reload()" />

		<template v-else-if="data">
			<div v-if="!data.courses.length" class="sp-card">
				<EmptyState ok icon="lucide-party-popper" title="Congratulations!" description="You have passed all your assessments so far. Keep up the excellent work!" />
			</div>

			<template v-else>
				<div class="sp-card flex items-center gap-2 bg-sp-warning-soft px-4 py-3 text-sp-warning">
					<span class="lucide-triangle-alert size-5 shrink-0" aria-hidden="true" />
					<span class="text-base-semibold">Courses eligible for re-exam: {{ data.courses.length }}</span>
				</div>
				<div class="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
					<ReExamCard
						v-for="fc in data.courses"
						:key="keyOf(fc)"
						:fc="fc"
						:counter-enabled="data.counter_enabled"
						:busy="actions.busy.value === keyOf(fc) || actions.checkout.state.busy === keyOf(fc)"
						:receipt-url="fc.registration_name ? examsApi.reExamReceipt(fc.registration_name) : ''"
						@pay="actions.pay"
						@counter="actions.counter"
						@register="actions.register"
						@refresh="page.reload()"
					/>
				</div>
			</template>
		</template>

		<PaymentOverlay :message="actions.checkout.state.overlay" />
	</div>
</template>

<script setup>
import { computed } from "vue";
import PageHeader from "../components/common/PageHeader.vue";
import PageSkeleton from "../components/common/PageSkeleton.vue";
import LoadError from "../components/common/LoadError.vue";
import EmptyState from "../components/common/EmptyState.vue";
import ReExamCard from "../components/exams/ReExamCard.vue";
import PaymentOverlay from "../components/exams/PaymentOverlay.vue";
import { keyOf, useReExam } from "../composables/useReExam";
import { useExamPaymentReturn } from "../composables/useExamPaymentReturn";
import { examsApi } from "../services/exams";

const page = examsApi.reExam();
const data = computed(() => page.data);
const actions = useReExam(() => page.reload());
useExamPaymentReturn(() => page.reload());
</script>
