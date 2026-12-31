// Cross-page state: who is signed in, what they may do, the rounds and the status list
// (slcm.admission.clat.office.get_boot). A plain reactive store, as the other slcm apps.
import { reactive } from "vue";
import { officeApi } from "../services/office";
import { errorMessage } from "../../shared/clat/notify";
import { applyAppearance } from "../utils/theme";

export const session = reactive({ ready: false, error: "", boot: null });

export async function loadBoot() {
	session.error = "";
	try {
		session.boot = await officeApi.boot();
		applyAppearance(session.boot.appearance);
		session.ready = true;
	} catch (err) {
		session.error = errorMessage(err);
	}
}

export const can = (key) => !!session.boot?.can?.[key];
