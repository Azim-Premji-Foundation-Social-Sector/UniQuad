"""Announcements page (and the dashboard ticker): Student Announcements the student may see.

Same rules as the old www/student-portal/announcements.py:
  - published (is_active, publish_date <= today),
  - audience: All Students, the student's programme, batch / academic year, or the student,
  - "active" = no expiry or expiry >= today, newest first within Urgent → Important → Normal,
  - "past" = expired in the last ARCHIVE_DAYS days (newest expiry first, at most ARCHIVE_LIMIT).

The body (Text Editor HTML) is returned as plain blocks of text and links, so the app never puts
record HTML into the page.
"""

import html
import re
from html.parser import HTMLParser

import frappe
from frappe.utils import add_days, formatdate, getdate, nowdate

PREVIEW_CHARS = 240  # characters of plain text shown before "Read more"
NEW_DAYS = 3  # published within this many days → "New"
ARCHIVE_DAYS = 180  # expired announcements kept in the "Past" list (~ one semester)
ARCHIVE_LIMIT = 100  # most past items returned (paged in the browser)
PAST_PAGE_SIZE = 5  # past items shown before "Show more"
ACTIVE_FETCH = 200  # rows fetched before audience filtering
PAST_FETCH = 400

PRIORITY_RANK = {"Urgent": 0, "Important": 1, "Normal": 2}
FIELDS = [
	"name",
	"title",
	"content",
	"announcement_type",
	"priority",
	"publish_date",
	"expiry_date",
	"target_audience",
]


# ── Audience ────────────────────────────────────────────────────────────────


def _targets(doctype, field, parents):
	"""{announcement: {target values}} for one target child table, in one query."""
	out = {}
	if not parents:
		return out
	for r in frappe.get_all(
		doctype, filters={"parent": ["in", list(parents)]}, fields=["parent", field], ignore_permissions=True
	):
		out.setdefault(r.parent, set()).add(str(r.get(field) or ""))
	return out


def _for_student(rows, student, student_name):
	"""Rows whose audience includes the student (same rules as the notification bell)."""
	by = {}
	for r in rows:
		by.setdefault(r.target_audience or "All Students", set()).add(r.name)
	programmes = _targets("Announcement Programme Target", "programme", by.get("Specific Programme(s)"))
	batches = _targets("Announcement Batch Target", "batch_year", by.get("Specific Batch Year(s)"))
	students = _targets("Announcement Student Target", "student", by.get("Specific Student(s)"))
	s_prog = str(student.programme_of_study or "")
	s_batch = str(student.batch or "")
	s_acyr = str(student.academic_year or "")

	out = []
	for r in rows:
		audience = r.target_audience or "All Students"
		if audience == "All Students":
			ok = True
		elif audience == "Specific Programme(s)":
			ok = bool(s_prog) and s_prog in programmes.get(r.name, set())
		elif audience == "Specific Batch Year(s)":
			t = batches.get(r.name, set())
			ok = s_batch in t or bool(s_acyr and s_acyr in t)
		elif audience == "Specific Student(s)":
			ok = student_name in students.get(r.name, set())
		else:
			ok = False
		if ok:
			out.append(r)
	return out


def _student(student_name):
	return (
		frappe.db.get_value(
			"Student Master", student_name, ["programme_of_study", "batch", "academic_year"], as_dict=True
		)
		or frappe._dict()
	)


# ── Body → text blocks ──────────────────────────────────────────────────────


def plain_text(content):
	"""Editor HTML → one line of text; tags become spaces so paragraphs don't run together."""
	text = re.sub(r"<[^>]+>", " ", content or "")
	return " ".join(html.unescape(text).split())


_BLOCK_TAGS = {"p", "div", "li", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "tr", "pre"}
_SAFE_HREF = re.compile(r"^(https?://|mailto:|/)", re.I)


class _Blocks(HTMLParser):
	"""Paragraphs / list items / headings, each a list of {t, href?, b?} text runs."""

	def __init__(self):
		super().__init__(convert_charrefs=True)
		self.blocks = []
		self.kind = "p"
		self.runs = []
		self.href = None
		self.bold = 0
		self.skip = 0

	def _flush(self):
		runs = [r for r in self.runs if r["t"].strip()]
		if runs:
			runs[0]["t"] = runs[0]["t"].lstrip()
			runs[-1]["t"] = runs[-1]["t"].rstrip()
			self.blocks.append({"kind": self.kind, "runs": runs})
		self.runs = []
		self.kind = "p"

	def handle_starttag(self, tag, attrs):
		if tag in ("script", "style"):
			self.skip += 1
		elif tag in _BLOCK_TAGS:
			self._flush()
			self.kind = "li" if tag == "li" else ("h" if tag[0] == "h" and len(tag) == 2 else "p")
		elif tag == "br":
			self._flush()
		elif tag == "a":
			href = (dict(attrs).get("href") or "").strip()
			self.href = href if _SAFE_HREF.match(href) else None
		elif tag in ("b", "strong"):
			self.bold += 1

	def handle_endtag(self, tag):
		if tag in ("script", "style"):
			self.skip = max(0, self.skip - 1)
		elif tag in _BLOCK_TAGS:
			self._flush()
		elif tag == "a":
			self.href = None
		elif tag in ("b", "strong"):
			self.bold = max(0, self.bold - 1)

	def handle_data(self, data):
		if self.skip:
			return
		text = re.sub(r"\s+", " ", data)
		if not text:
			return
		run = {"t": text}
		if self.href:
			run["href"] = self.href
		if self.bold or self.kind == "h":
			run["b"] = True
		self.runs.append(run)

	def close(self):
		super().close()
		self._flush()


def content_blocks(content):
	"""Text Editor HTML → [{kind: p|li|h, runs: [{t, href?, b?}]}] (no HTML reaches the page)."""
	if not content:
		return []
	if "<" not in content:  # plain text: one paragraph per line
		return [{"kind": "p", "runs": [{"t": line.strip()}]} for line in content.splitlines() if line.strip()]
	p = _Blocks()
	try:
		p.feed(content)
		p.close()
	except Exception:
		text = plain_text(content)
		return [{"kind": "p", "runs": [{"t": text}]}] if text else []
	return p.blocks


# ── Builders ────────────────────────────────────────────────────────────────


def _rows(student_name):
	today = getdate(nowdate())
	archive_from = add_days(today, -ARCHIVE_DAYS)
	base = [["is_active", "=", 1], ["publish_date", "<=", today]]
	# Two separate queries so a long archive can never crowd out active notices
	active = frappe.get_all(
		"Student Announcement",
		filters=base,
		or_filters=[["expiry_date", "is", "not set"], ["expiry_date", ">=", today]],
		fields=FIELDS,
		order_by="publish_date desc, creation desc",
		limit=ACTIVE_FETCH,
		ignore_permissions=True,
	)
	past = frappe.get_all(
		"Student Announcement",
		filters=[*base, ["expiry_date", "<", today], ["expiry_date", ">=", archive_from]],
		fields=FIELDS,
		order_by="expiry_date desc, creation desc",
		limit=PAST_FETCH,
		ignore_permissions=True,
	)
	visible = _for_student(active + past, _student(student_name), student_name)
	return visible, today, archive_from


def _shape(a, today, with_body=True):
	text = plain_text(a.content)
	published = getdate(a.publish_date)
	expiry = getdate(a.expiry_date) if a.expiry_date else None
	audience = a.target_audience or "All Students"
	out = {
		"name": a.name,
		"title": a.title or "",
		"announcement_type": a.announcement_type or "General",
		"priority": a.priority or "Normal",
		"publish_date": str(published),
		"publish_fmt": formatdate(published, "d MMM yyyy"),
		"expiry_date": str(expiry) if expiry else "",
		"expiry_fmt": formatdate(expiry, "d MMM yyyy") if expiry else "",
		"days_ago": (today - published).days,
		"is_new": (today - published).days <= NEW_DAYS,
		"days_left": (expiry - today).days if expiry else None,
		# "For you" for a personal notice; the audience name for a programme / batch one
		"audience": ""
		if audience == "All Students"
		else ("For you" if audience == "Specific Student(s)" else audience),
	}
	if with_body:
		out["preview"] = text[:PREVIEW_CHARS].rstrip() + ("…" if len(text) > PREVIEW_CHARS else "")
		out["has_more"] = len(text) > PREVIEW_CHARS
		out["search_text"] = f"{a.title or ''} {text}".lower()
		out["blocks"] = content_blocks(a.content)
	return out


def build(student_name: str) -> dict:
	rows, today, archive_from = _rows(student_name)
	active, past = [], []
	for a in rows:
		expiry = getdate(a.expiry_date) if a.expiry_date else None
		if expiry and expiry < today:
			if expiry >= archive_from:
				past.append(a)
		else:
			active.append(a)

	active = [_shape(a, today) for a in active]
	# Urgent → Important → Normal, newest first within each
	active.sort(key=lambda a: (PRIORITY_RANK.get(a["priority"], 3), a["days_ago"]))
	past.sort(key=lambda a: (getdate(a.expiry_date), getdate(a.publish_date)), reverse=True)
	past_out = []
	for a in past[:ARCHIVE_LIMIT]:
		item = _shape(a, today)
		item["month_label"] = getdate(a.expiry_date).strftime("%B %Y")
		past_out.append(item)

	return {
		"announcements": active,
		"past_announcements": past_out,
		"past_page_size": PAST_PAGE_SIZE,
		"archive_days": ARCHIVE_DAYS,
		"counts": {
			"total": len(active),
			"urgent": sum(1 for a in active if a["priority"] == "Urgent"),
			"important": sum(1 for a in active if a["priority"] == "Important"),
			"expiring": sum(1 for a in active if a["days_left"] is not None and a["days_left"] <= 7),
		},
		"categories": sorted({a["announcement_type"] for a in active}),
	}


def ticker(student_name: str, limit: int = 10) -> list[dict]:
	"""Active announcements for the dashboard ticker (titles only), Urgent first."""
	rows, today, _ = _rows(student_name)
	active = [
		_shape(a, today, with_body=False)
		for a in rows
		if not a.expiry_date or getdate(a.expiry_date) >= today
	]
	active.sort(key=lambda a: (PRIORITY_RANK.get(a["priority"], 3), a["days_ago"]))
	return [{k: a[k] for k in ("name", "title", "priority", "publish_fmt")} for a in active[:limit]]
