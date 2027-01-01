// Rows per page of the office lists: one choice for every list, remembered in this browser.
import { ref, watch } from "vue";

export const PAGE_SIZES = [10, 25, 50, 100];
// A grid of three columns shows the nearest full rows instead: 12, 24, 48, 96
export const gridSize = (n) => ({ 10: 12, 25: 24, 50: 48, 100: 96 })[n];
const KEY = "clat_office_page_size";

function stored() {
	try {
		const n = Number(localStorage.getItem(KEY));
		return PAGE_SIZES.includes(n) ? n : PAGE_SIZES[0];
	} catch {
		return PAGE_SIZES[0]; // storage blocked
	}
}

const pageSize = ref(stored());
watch(pageSize, (n) => {
	try {
		localStorage.setItem(KEY, String(n));
	} catch {
		// storage blocked: the choice lasts until the page is closed
	}
});

export const usePageSize = () => pageSize;
