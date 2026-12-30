"""App icon of the installable portals (Student, Parent, Faculty), set from the desk.

Each portal's Settings has an **App Icon** (`pwa_icon`, Attach Image). On save, the uploaded
image is turned into the six files an installed web app needs and written to the site's public
files:

	/files/pwa/<portal>/<version>/icon-192.png        home screen (Android, desktop)
	                              icon-512.png        splash screen, app stores
	                              maskable-192.png    Android adaptive icon (logo in the safe zone)
	                              maskable-512.png
	                              apple-touch-icon.png  iPhone / iPad home screen (180, no transparency)
	                              favicon-32.png      browser tab

`<version>` comes from the uploaded file's address, so a new upload gets new URLs and browsers
and installed apps fetch it instead of a cached copy. Without an App Icon (or if the files are
missing, e.g. a site restored without its files), the portal keeps its built-in icons under
/assets/slcm/pwa/<portal>.
"""

import hashlib
import io
import os
import shutil

import frappe
from frappe import _

SETTINGS = {
	"student": "Student Portal Settings",
	"parent": "Parent Portal Settings",
	"faculty": "Faculty Portal Settings",
}
FIELD = "pwa_icon"
MIN_SIDE = 192
MAX_PIXELS = 40_000_000  # refuse decompression bombs long before Pillow's own limit
BACKGROUND = (255, 255, 255, 255)  # the manifests' background_color (#FFFFFF)

# file name → (size, kind)
FILES = {
	"icon-192.png": (192, "any"),
	"icon-512.png": (512, "any"),
	"maskable-192.png": (192, "maskable"),
	"maskable-512.png": (512, "maskable"),
	"apple-touch-icon.png": (180, "apple"),
	"favicon-32.png": (32, "any"),
}


def default_dir(portal: str) -> str:
	return f"/assets/slcm/pwa/{portal}"


def icon_dir(portal: str) -> str:
	"""URL folder of the portal's icons: the desk-uploaded set when there is one, else the built-in."""
	try:
		file_url = frappe.db.get_single_value(SETTINGS[portal], FIELD)
	except Exception:
		return default_dir(portal)  # e.g. during install, before the field exists
	if not file_url:
		return default_dir(portal)
	version = _version(file_url)
	if os.path.exists(os.path.join(_root(portal), version, "icon-192.png")):
		return f"/files/pwa/{portal}/{version}"
	return default_dir(portal)


def validate_upload(file_url: str) -> None:
	"""Raise a readable error when the upload can't be an app icon."""
	if file_url:
		_open(file_url)


def sync(portal: str, file_url: str | None) -> None:
	"""Make the portal's icon files match its App Icon: generate them for a new upload, remove
	them when the App Icon is cleared."""
	root = _root(portal)
	if not file_url:
		shutil.rmtree(root, ignore_errors=True)
		return
	version = _version(file_url)
	target = os.path.join(root, version)
	if not os.path.exists(os.path.join(target, "icon-192.png")):
		source = _open(file_url)
		tmp = target + ".tmp"
		shutil.rmtree(tmp, ignore_errors=True)
		os.makedirs(tmp, exist_ok=True)
		for name, (size, kind) in FILES.items():
			render(source, size, kind).save(os.path.join(tmp, name), format="PNG", optimize=True)
		shutil.rmtree(target, ignore_errors=True)
		os.replace(tmp, target)
	# Only the current set is kept
	for entry in os.listdir(root):
		if entry != version:
			shutil.rmtree(os.path.join(root, entry), ignore_errors=True)


def render(source, size: int, kind: str):
	"""One icon. `any`: the logo fills the square (transparent margins if it isn't square).
	`maskable`: the logo inside the central safe zone on a solid background, so Android's circle or
	squircle mask never cuts it. `apple`: like `any` but on a solid background (iOS turns
	transparency black)."""
	from PIL import Image

	canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0) if kind == "any" else BACKGROUND)
	# Maskable safe zone is a circle of 80 % of the width; a square logo inside it is ~57 %
	box = round(size * (0.6 if kind == "maskable" else 1.0))
	logo = source.copy()
	logo.thumbnail((box, box), Image.Resampling.LANCZOS)
	if logo.width < box and logo.height < box:  # small source: scale up to fill the box
		scale = box / max(logo.width, logo.height)
		logo = logo.resize(
			(max(1, round(logo.width * scale)), max(1, round(logo.height * scale))), Image.Resampling.LANCZOS
		)
	canvas.alpha_composite(logo, ((size - logo.width) // 2, (size - logo.height) // 2))
	return canvas if kind == "any" else canvas.convert("RGB")


def _open(file_url: str):
	from PIL import Image, ImageOps, UnidentifiedImageError

	try:
		content = frappe.get_doc("File", {"file_url": file_url}).get_content()
	except frappe.DoesNotExistError:
		frappe.throw(_("The App Icon file could not be found. Please upload it again."))
	if isinstance(content, str):
		content = content.encode()
	try:
		img = Image.open(io.BytesIO(content))
		if img.width * img.height > MAX_PIXELS:
			frappe.throw(_("The App Icon image is too large. Use an image of at most 4000 × 4000 pixels."))  # noqa: RUF001
		img = ImageOps.exif_transpose(img)
		img.load()
	except (UnidentifiedImageError, OSError):
		frappe.throw(_("The App Icon must be a PNG, JPG or WebP image (SVG is not supported)."))
	if min(img.width, img.height) < MIN_SIDE:
		frappe.throw(
			_(
				"The App Icon must be at least {0} × {0} pixels; this one is {1} × {2}. A square image of 512 × 512 or more works best."  # noqa: RUF001
			).format(MIN_SIDE, img.width, img.height)
		)
	return img.convert("RGBA")


def _root(portal: str) -> str:
	if portal not in SETTINGS:
		raise ValueError(portal)
	return frappe.get_site_path("public", "files", "pwa", portal)


def _version(file_url: str) -> str:
	return hashlib.sha1(file_url.encode()).hexdigest()[:12]
