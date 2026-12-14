// Mail templates: colour the template text (HTML tags, {{ fields }}, {% instructions %}) and map an
// edit made in the rendered preview back into the template text.

const PART = /(\{\{[\s\S]*?\}\}|\{%[\s\S]*?%\}|<\/?[A-Za-z][^>]*>|<!--[\s\S]*?-->)/g;

/** [{ text, cls }] pieces of the template, for a coloured copy under the text box (no HTML injected). */
export function highlight(src) {
	const out = [];
	for (const piece of String(src || "").split(PART)) {
		if (!piece) continue;
		if (piece.startsWith("{{")) out.push({ text: piece, cls: "tpl-field" });
		else if (piece.startsWith("{%")) out.push({ text: piece, cls: "tpl-logic" });
		else if (piece.startsWith("<!--")) out.push({ text: piece, cls: "tpl-comment" });
		else if (piece.startsWith("<")) {
			// a tag: the name, then attributes with their quoted values in another colour
			for (const t of piece.split(/("[^"]*"|'[^']*')/)) {
				if (!t) continue;
				out.push({ text: t, cls: /^["']/.test(t) ? "tpl-string" : "tpl-tag" });
			}
		} else out.push({ text: piece, cls: "" });
	}
	return out;
}

const escapeText = (t) => t.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const ENTITY = /&(?:[a-zA-Z]+|#\d+|#x[0-9a-fA-F]+);/;

/** The one fitting piece: the longest (a lone "," beside a field must not win over "Sincerely,"); a tie is unsafe. */
function pickFit(fits) {
	if (!fits.length) return null;
	const sorted = [...fits].sort((a, b) => b.run.text.length - a.run.text.length);
	return sorted.length > 1 && sorted[0].run.text.length === sorted[1].run.text.length ? null : sorted[0];
}

/** The template's fixed text pieces (between tags, {{ fields }} and {% instructions %}) with their place. */
function textRuns(src) {
	const runs = [];
	let at = 0;
	for (const piece of String(src).split(PART)) {
		if (piece && !PART.test(piece) && piece.trim()) runs.push({ text: piece, start: at });
		PART.lastIndex = 0;
		at += piece.length;
	}
	return runs;
}

/**
 * A text change in the preview (one text node: `before` → `after`) written into the template, or null
 * when it cannot be placed safely. The change must lie inside one fixed piece of the template's text
 * that appears once in that line: words filled in per candidate (name, dates, links) never qualify.
 */
export function applyPreviewEdit(src, before, after) {
	if (before === after) return src;
	let p = 0;
	while (p < before.length && p < after.length && before[p] === after[p]) p++;
	let s = 0;
	while (s < before.length - p && s < after.length - p && before[before.length - 1 - s] === after[after.length - 1 - s]) s++;
	const end = before.length - s; // the changed part of `before` is [p, end)
	const newMid = after.slice(p, after.length - s);
	const fits = [];
	for (const run of textRuns(src)) {
		if (ENTITY.test(run.text)) continue; // &amp; and the like: the preview shows other characters
		const k = before.indexOf(run.text);
		if (k < 0 || before.indexOf(run.text, k + 1) >= 0) continue;
		if (p >= k && end <= k + run.text.length) fits.push({ run, k });
	}
	const best = pickFit(fits);
	if (!best) return null;
	const { run, k } = best;
	const text = run.text.slice(0, p - k) + escapeText(newMid) + run.text.slice(end - k);
	return src.slice(0, run.start) + text + src.slice(run.start + run.text.length);
}

/**
 * Enter pressed in the preview: a line break (<br>) at that point of the template, or null when the
 * cursor is not inside the template's own wording (e.g. inside a name filled in per candidate).
 * `text` is the preview's text node, `offset` the cursor position in it.
 */
export function insertLineBreak(src, text, offset) {
	const fits = [];
	for (const run of textRuns(src)) {
		if (ENTITY.test(run.text)) continue;
		const k = text.indexOf(run.text);
		if (k < 0 || text.indexOf(run.text, k + 1) >= 0) continue;
		if (offset >= k && offset <= k + run.text.length) fits.push({ run, k });
	}
	const best = pickFit(fits);
	if (!best) return null;
	const { run, k } = best;
	const at = run.start + (offset - k);
	return src.slice(0, at) + "<br>" + src.slice(at);
}
