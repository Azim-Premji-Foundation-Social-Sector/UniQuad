// Transport helpers. Only files in services/ import from here.
//
// The CLAT portal endpoints are guest methods that take the candidate's session token
// (slcm.admission.clat.portal). They take JSON bodies; GET for the read-only ones.

/** Call a whitelisted method; resolves with `message`, rejects with an Error carrying the server text. */
export async function callMethod(path, args = {}, { get = false } = {}) {
	const headers = { Accept: "application/json" };
	let url = `/api/method/${path}`;
	const opts = { method: get ? "GET" : "POST", credentials: "same-origin", headers };
	if (get) {
		url += `?${query(args)}`;
	} else {
		headers["Content-Type"] = "application/json";
		if (window.csrf_token) headers["X-Frappe-CSRF-Token"] = window.csrf_token;
		opts.body = JSON.stringify(args);
	}
	let res;
	try {
		res = await fetch(url, opts);
	} catch {
		throw Object.assign(new Error("We couldn't reach the server. Check your internet connection."), { network: true });
	}
	const json = await res.json().catch(() => ({}));
	if (!res.ok) throw toError(json, res.status);
	return json.message;
}

/** GET URL of a method that streams a file (documents, receipts, forms). */
export function fileUrl(path, params = {}) {
	return `/api/method/${path}?${query(params)}`;
}

function query(params) {
	const q = new URLSearchParams();
	for (const [key, value] of Object.entries(params)) {
		if (value !== undefined && value !== null && value !== "") q.set(key, value);
	}
	return q;
}

function toError(json, status) {
	const messages = serverMessages(json);
	const error = new Error(messages[0] || (json.exception ? "Something went wrong. Please try again." : "Request failed."));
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
	return [];
}
