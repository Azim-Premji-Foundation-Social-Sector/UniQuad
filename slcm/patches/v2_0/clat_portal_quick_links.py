"""Portal Overview quick links (2026-12-28): each default programme's Admission and Fees pages on the
NLSIU website (BA LLB, LLM) and the Financial Aid Policy and FAQs (CLAT Admission Settings). Fills only
empty fields; the financial aid application form is left for the office to set once it is final.
Idempotent; safe on a site without CLAT programmes."""

from slcm.admission.clat.defaults import apply_portal_links


def execute():
	apply_portal_links()
