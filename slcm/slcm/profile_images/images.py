# Copyright (c) 2026, TFSS and contributors
# For license information, please see license.txt

"""Read a profile image from where its field points: a file of this site, or a
link (S3, Google Drive). image_source() runs in the job's main thread (it needs
the site); read() can then run in a worker thread, so it uses no frappe.local.
Reasons in ImageError are plain English for the same reason."""

import ipaddress
import os
import re
import socket
from urllib.parse import unquote, urljoin, urlparse

import frappe
import requests

MAX_IMAGE_BYTES = 25 * 1024 * 1024
TIMEOUT = 30
MAX_REDIRECTS = 5
DRIVE_ID = re.compile(r"drive\.google\.com/(?:open\?(?:.*&)?id=|file/d/|uc\?(?:.*&)?id=)([\w-]+)")
SIGNATURES = (
	(b"\xff\xd8\xff", ".jpg"),
	(b"\x89PNG\r\n\x1a\n", ".png"),
	(b"GIF8", ".gif"),
)


class ImageError(Exception):
	"""Why one image could not be read (shown in the export report)."""


def image_source(url):
	"""A reader for the image at `url` (a field value)."""
	url = (url or "").strip()
	for prefix, folder in (("/private/files/", "private"), ("/files/", "public")):
		if url.startswith(prefix):
			return LocalImage(_site_file(folder, unquote(url[len(prefix) :])))
	drive = DRIVE_ID.search(url)
	if drive:
		return RemoteImage(f"https://drive.google.com/uc?export=download&id={drive.group(1)}", drive=True)
	if url.startswith(("https://", "http://")):
		return RemoteImage(url)
	raise ImageError("Not a file of this site or a web link")


def is_drive_link(url):
	return bool(DRIVE_ID.search(url or ""))


def image_extension(data):
	""".jpg / .png / .gif / .webp from the bytes (links often say octet-stream)."""
	for signature, ext in SIGNATURES:
		if data.startswith(signature):
			return ext
	if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
		return ".webp"
	return None


class LocalImage:
	def __init__(self, path):
		self.path = path

	def read(self):
		if not os.path.isfile(self.path):
			raise ImageError("The file is missing from the server")
		if os.path.getsize(self.path) > MAX_IMAGE_BYTES:
			raise ImageError("The file is larger than 25 MB")
		# path comes from _site_file, which keeps it inside the site's files folders
		with open(self.path, "rb") as f:  # nosemgrep: frappe-security-file-traversal
			return f.read()


class RemoteImage:
	def __init__(self, url, drive=False):
		self.url = url
		self.drive = drive

	def read(self):
		response = self._get()
		with response:
			data = _read_capped(response)
		if not image_extension(data):
			# Google answers a file that isn't shared with its sign-in page
			raise ImageError(
				"Google Drive file is not shared publicly" if self.drive else "The link is not an image"
			)
		return data

	def _get(self):
		"""GET that checks every redirect, so a link can't lead to the server's own network."""
		url = self.url
		for _hop in range(MAX_REDIRECTS + 1):
			_check_public_host(url)
			try:
				response = requests.get(url, timeout=TIMEOUT, stream=True, allow_redirects=False)
			except requests.RequestException as e:
				raise ImageError(f"The link could not be reached ({type(e).__name__})") from e
			if not response.is_redirect:
				if response.status_code != 200:
					response.close()
					raise ImageError(f"The link returned HTTP {response.status_code}")
				return response
			url = urljoin(url, response.headers.get("Location", ""))
			response.close()
		raise ImageError("The link redirects too many times")


def _site_file(folder, relative):
	# realpath, so a symlink inside the folder can't lead out of it either
	base = os.path.realpath(frappe.get_site_path(folder, "files"))
	path = os.path.realpath(os.path.join(base, relative))
	if not path.startswith(base + os.sep):
		raise ImageError("Not a file of this site")
	return path


def _check_public_host(url):
	parsed = urlparse(url)
	if parsed.scheme not in ("https", "http") or not parsed.hostname:
		raise ImageError("Not a web link")
	try:
		addresses = {info[4][0] for info in socket.getaddrinfo(parsed.hostname, None)}
	except socket.gaierror as e:
		raise ImageError("The link's server was not found") from e
	if not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in addresses):
		raise ImageError("The link points to a private network")


def _read_capped(response):
	data = bytearray()
	for chunk in response.iter_content(64 * 1024):
		data += chunk
		if len(data) > MAX_IMAGE_BYTES:
			raise ImageError("The image is larger than 25 MB")
	return bytes(data)
