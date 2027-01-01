// Whether the screen matches a media query, kept up to date.
import { onScopeDispose, ref } from "vue";

export function useMedia(text) {
	const query = window.matchMedia(text);
	const matches = ref(query.matches);
	const update = () => (matches.value = query.matches);
	query.addEventListener("change", update);
	onScopeDispose(() => query.removeEventListener("change", update));
	return matches;
}

/** True on phone-width screens, where tables become a list of cards. */
export const usePhone = () => useMedia("(max-width: 767px)");
