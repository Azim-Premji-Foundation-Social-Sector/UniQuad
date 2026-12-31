// After a deploy (bench build) the old lazily loaded page files are deleted. A tab opened before it
// still asks for them, the import fails and the menu silently stops switching until a refresh.
// On that error, load the clicked address in full instead: it gets the new files.
const STALE = /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module|Unable to preload CSS|Loading (CSS )?chunk .* failed/i;
const KEY = "slcm-stale-chunk-reload";

export const isStaleChunkError = (err) => STALE.test(String(err?.message || err || ""));

/** Reload `href` once; a second failure on the same address within 10 s is left alone (no loop). */
function reloadOnce(href) {
	try {
		const last = JSON.parse(sessionStorage.getItem(KEY) || "null");
		if (last && last.href === href && Date.now() - last.at < 10_000) return;
		sessionStorage.setItem(KEY, JSON.stringify({ href, at: Date.now() }));
	} catch {
		// no sessionStorage (private mode): still reload once
	}
	window.location.assign(href);
}

export function reloadOnStaleChunks(router) {
	router.onError((err, to) => {
		if (isStaleChunkError(err)) reloadOnce(to ? router.resolve(to).href : window.location.href);
	});
}
