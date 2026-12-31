// Transport helpers. Only files in services/ import from here.
/** URL for a whitelisted method, for useCall({ url }). Frappe v15+ /api/v2 endpoint. */
export function method(path) {
	return `/api/v2/method/${path}`;
}

/**
 * Imperative GET of a read-only whitelisted method, for code that runs OUTSIDE component setup
 * (the session store, event handlers). Inside setup, use useCall via a service instead.
 * (frappe-ui's call() always POSTs, which GET-only methods refuse.)
 */
export async function getMethod(path, params = {}) {
	let res;
	try {
		res = await fetch(fileUrl(path, params), {
			credentials: "same-origin",
			headers: { Accept: "application/json", "X-Frappe-CSRF-Token": window.csrf_token || "" },
		});
	} catch {
		throw Object.assign(new Error("We couldn't reach the server. Check your internet connection."), { network: true });
	}
	const json = await res.json().catch(() => ({}));
	if (!res.ok) throw toError(json, res.status);
	return json.message;
}

/** GET URL of a whitelisted method that streams a file (PDF receipts and invoices). */
export function fileUrl(path, params = {}) {
	const query = new URLSearchParams();
	for (const [key, value] of Object.entries(params)) {
		if (value !== undefined && value !== null && value !== "") query.set(key, value);
	}
	return `/api/method/${path}?${query}`;
}

/** POST form-encoded to a whitelisted method (the payment endpoints), resolving with `message`. */
export async function postMethod(path, params = {}) {
	const body = new URLSearchParams();
	for (const [key, value] of Object.entries(params)) body.append(key, value == null ? "" : value);
	let res;
	try {
		res = await fetch(`/api/method/${path}`, {
			method: "POST",
			credentials: "same-origin",
			headers: { Accept: "application/json", "X-Frappe-CSRF-Token": window.csrf_token || "" },
			body,
		});
	} catch {
		throw Object.assign(new Error("We couldn't reach the server. Check your internet connection."), { network: true });
	}
	const json = await res.json().catch(() => ({}));
	if (!res.ok) throw toError(json, res.status);
	return json.message;
}

/** An Error carrying the server's messages, exception type and HTTP status. */
function toError(json, status) {
	const messages = serverMessages(json);
	const error = new Error(messages[0] || "Request failed");
	error.messages = messages;
	error.exc_type = json.exc_type;
	error.status = status;
	return error;
}

function serverMessages(body) {
	try {
		if (body._server_messages) {
			return JSON.parse(body._server_messages).map((m) => {
				try {
					return JSON.parse(m).message;
				} catch {
					return m;
				}
			});
		}
	} catch {
		/* fall through */
	}
	return body.exception ? [body.exception] : [];
}
