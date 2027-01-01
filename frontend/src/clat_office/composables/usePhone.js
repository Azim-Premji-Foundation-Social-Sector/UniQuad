// True on phone-width screens, where tables become a list of cards.
import { onScopeDispose, ref } from "vue";

export function usePhone() {
	const query = window.matchMedia("(max-width: 767px)");
	const phone = ref(query.matches);
	const update = () => (phone.value = query.matches);
	query.addEventListener("change", update);
	onScopeDispose(() => query.removeEventListener("change", update));
	return phone;
}
