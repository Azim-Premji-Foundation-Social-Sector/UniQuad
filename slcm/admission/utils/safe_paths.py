"""Map Frappe file URLs to disk paths without letting the URL leave the site's files folders.

A file URL like "/files/../../site_config.json" joined straight onto the site path would read
files outside public/files or private/files; these helpers resolve the path and return None
when it lands anywhere else.
"""

import os

import frappe


def _files_roots():
	return (
		os.path.realpath(frappe.get_site_path("public", "files")),
		os.path.realpath(frappe.get_site_path("private", "files")),
	)


def is_site_file_path(path):
	"""True when path resolves to something inside the site's public or private files folder."""
	if not path or not isinstance(path, str):
		return False
	real = os.path.realpath(path)
	return any(real.startswith(root + os.sep) for root in _files_roots())


def site_file_path(file_url):
	"""Disk path for a "/files/..." or "/private/files/..." URL, or None when the URL is not one
	or its resolved path would fall outside the matching files folder."""
	if not file_url or not isinstance(file_url, str):
		return None
	file_url = file_url.split("?", 1)[0]
	if file_url.startswith("/private/files/"):
		root = frappe.get_site_path("private", "files")
		rel = file_url[len("/private/files/") :]
	elif file_url.startswith("/files/"):
		root = frappe.get_site_path("public", "files")
		rel = file_url[len("/files/") :]
	else:
		return None
	if not rel or ".." in rel.replace("\\", "/").split("/"):
		return None
	root = os.path.realpath(root)
	path = os.path.realpath(os.path.join(root, rel))
	if not path.startswith(root + os.sep):
		return None
	return path
