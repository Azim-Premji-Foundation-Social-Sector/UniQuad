// A page's tab kept in the URL (?tab=...), so a row click can open a record on a given tab and
// Back / reload return to the same tab.
import { ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";

export function useTabQuery(allowed, fallback) {
	const route = useRoute();
	const router = useRouter();
	const pick = (t) => (allowed.includes(t) ? t : fallback);
	const tab = ref(pick(route.query.tab));
	watch(tab, (t) => {
		if (route.query.tab !== t) router.replace({ query: { ...route.query, tab: t === fallback ? undefined : t } });
	});
	watch(() => route.query.tab, (t) => (tab.value = pick(t)));
	return tab;
}
