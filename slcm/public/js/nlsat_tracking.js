// NLSAT ad tracking: Meta pixel + Google Ads tag, with the codes the marketing team gave (2026-12-15).
// NLSAT Domestic and International pages only, never PACE. Loaded by templates/includes/nlsat_tracking.html
// (login pages, NLSAT pages on admission_base.html) and by the applicant-form Web Form JS.
//
// Every page: Google tag + Google "Page view" conversion, Meta base code (PageView).
// Events (call after the success message, not on click):
//   nlsatTrack.registration(programme)   registration completed  → Meta CompleteRegistration + Google lead conversion
//   nlsatTrack.submitApplication(name)   application submitted   → Meta SubmitApplication (once per application)
(function () {
	if (window.nlsatTrack) return; // loaded once per page

	var GOOGLE_ID = "AW-17781995890";
	var GOOGLE_PAGE_VIEW = "AW-17781995890/Vs1zCLjBw8wbEPLyjp9C";
	var GOOGLE_REGISTRATION = "AW-17781995890/u3U9CJWQvcwbEPLyjp9C";
	var META_PIXEL = "849183767856505";

	// Google tag (gtag.js)
	var g = document.createElement("script");
	g.async = true;
	g.src = "https://www.googletagmanager.com/gtag/js?id=" + GOOGLE_ID;
	document.head.appendChild(g);
	window.dataLayer = window.dataLayer || [];
	window.gtag =
		window.gtag ||
		function () {
			window.dataLayer.push(arguments);
		};
	window.gtag("js", new Date());
	window.gtag("config", GOOGLE_ID);
	// Event snippet for Page view conversion page
	window.gtag("event", "conversion", { send_to: GOOGLE_PAGE_VIEW, value: 1.0, currency: "INR" });

	// Meta Pixel Code (the marketing team's base code)
	/* eslint-disable */
	!function(f,b,e,v,n,t,s)
	{if(f.fbq)return;n=f.fbq=function(){n.callMethod?
	n.callMethod.apply(n,arguments):n.queue.push(arguments)};
	if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';
	n.queue=[];t=b.createElement(e);t.async=!0;
	t.src=v;s=b.getElementsByTagName(e)[0];
	s.parentNode.insertBefore(t,s)}(window, document,'script',
	'https://connect.facebook.net/en_US/fbevents.js');
	/* eslint-enable */
	window.fbq("init", META_PIXEL);
	window.fbq("track", "PageView");

	function once(key) {
		// a candidate who submits, then pays later from the dashboard, runs the submit again: count it once
		try {
			if (window.localStorage.getItem(key)) return false;
			window.localStorage.setItem(key, "1");
		} catch (e) {
			// storage blocked (private mode): still count it
		}
		return true;
	}

	window.nlsatTrack = {
		registration: function (programme) {
			try {
				window.fbq("track", "CompleteRegistration", programme ? { content_name: programme } : {});
				// the "Submit lead form" conversion, fired after the success message (not on click)
				window.gtag("event", "conversion", { send_to: GOOGLE_REGISTRATION, value: 1.0, currency: "INR" });
			} catch (e) {
				// tracking never breaks registration
			}
		},
		submitApplication: function (applicant) {
			try {
				if (applicant && !once("nlsat_submit_tracked:" + applicant)) return;
				window.fbq("track", "SubmitApplication");
			} catch (e) {
				// tracking never breaks the submission
			}
		},
	};
})();
