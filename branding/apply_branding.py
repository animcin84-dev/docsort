#!/usr/bin/env python3
"""Apply DocSort branding to the official Paperless-ngx image at build time.

The image is a derived layer only: no source compilation, no upstream git
checkout. Run inside the webserver container during `docker build`.
"""
from __future__ import annotations

import gzip
import json
import os
import re
import shutil
import sys
from pathlib import Path

import brotli

BRAND = "ДокСорт"

SRC = Path("/usr/src/paperless/src")
STATIC = Path("/usr/src/paperless/static")
ASSETS = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/tmp/docsort-assets")

BRAND_CSS = """
/* DocSort brand overrides */
/* Palette: deep indigo primary + turquoise accent. */
:root,
[data-bs-theme=light],
[data-bs-theme=dark],
[data-bs-theme=auto] {
  --docsort-accent: #2ec4b6;
  --pngx-primary: 251, 46% !important;
  --pngx-primary-lightness: 24% !important;
  --bs-primary: hsl(var(--pngx-primary), var(--pngx-primary-lightness)) !important;
  --bs-primary-rgb: 33, 43, 89 !important;
}
body,
[data-bs-theme=dark] body:not(.primary-light):not(.primary-dark),
[data-bs-theme=auto] body:not(.primary-light):not(.primary-dark) {
  --pngx-primary: 251, 46% !important;
  --pngx-primary-lightness: 24% !important;
  --bs-primary: hsl(var(--pngx-primary), var(--pngx-primary-lightness)) !important;
}
.navbar.bg-primary,
[data-bs-theme=dark] body:not(.primary-light):not(.primary-dark) .navbar.bg-primary,
[data-bs-theme=auto] body:not(.primary-light):not(.primary-dark) .navbar.bg-primary {
  --pngx-primary: 251, 46% !important;
  --pngx-primary-lightness: 24% !important;
  background-image: linear-gradient(90deg, hsl(251, 46%, 24%) 0%, hsl(196, 52%, 24%) 100%) !important;
}
.navbar.bg-primary .dropdown-menu,
[data-bs-theme=dark] body:not(.primary-light):not(.primary-dark) .navbar.bg-primary .dropdown-menu,
[data-bs-theme=auto] body:not(.primary-light):not(.primary-dark) .navbar.bg-primary .dropdown-menu {
  --pngx-primary: 251, 46% !important;
  --pngx-primary-lightness: 30% !important;
}
:root,
[data-bs-theme=light] {
  --bs-link-color: #0f766e !important;
  --bs-link-color-rgb: 15, 118, 110 !important;
  --bs-link-hover-color: #115e59 !important;
  --bs-link-hover-color-rgb: 17, 94, 89 !important;
}
[data-bs-theme=dark] {
  --bs-link-color: #5eead4 !important;
  --bs-link-color-rgb: 94, 234, 212 !important;
  --bs-link-hover-color: #99f6e4 !important;
  --bs-link-hover-color-rgb: 153, 246, 228 !important;
}
@media (prefers-color-scheme: dark) {
  [data-bs-theme=auto] {
    --bs-link-color: #5eead4 !important;
    --bs-link-color-rgb: 94, 234, 212 !important;
    --bs-link-hover-color: #99f6e4 !important;
    --bs-link-hover-color-rgb: 153, 246, 228 !important;
  }
}
.card { --bs-card-border-radius: .8rem; }
.btn { --bs-btn-border-radius: .55rem; }
.brand-copy .byline { display: none !important; }
a[href*="accounts/logout"] { display: none !important; }
a[href^="#docsort-"] { display: none !important; }
body.tour-active #docsort-tour-button { display: none !important; }

/* DocSort: inherited update-check and community reminders are removed. */
.welcome-widget,
pngx-welcome-widget,
.btn-whats-new,
#update-checking,
.form-check:has(#sidebar-item-setting-documentation),
li.nav-item:has(pngx-input-switch input[aria-label="Документация"]),
li.nav-item:has(pngx-input-switch input[aria-label="Documentation"]) { display: none !important; }

/* DocSort: prominent document type chips on previews. */
pngx-document-card-small .document-card,
pngx-document-card-large .document-card { position: relative; }
.docsort-type-badge {
  --docsort-chip-bg: linear-gradient(135deg, #64748b 0%, #475569 100%);
  --docsort-chip-fg: #ffffff;
  --docsort-chip-border: rgba(255, 255, 255, .42);
  position: absolute;
  top: 8px;
  left: 8px;
  z-index: 6;
  display: inline-flex;
  align-items: center;
  gap: .38rem;
  box-sizing: border-box;
  max-width: calc(100% - 16px);
  margin: 0;
  padding: .36rem .64rem .36rem .52rem;
  border: 1px solid var(--docsort-chip-border);
  border-radius: 999px;
  background: var(--docsort-chip-bg);
  color: var(--docsort-chip-fg) !important;
  font: 700 12px/1.15 system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
  letter-spacing: .01em;
  text-decoration: none !important;
  white-space: nowrap;
  box-shadow: 0 8px 18px rgba(13, 10, 42, .34), inset 0 1px 0 rgba(255, 255, 255, .34);
  cursor: pointer;
  transition: transform .15s ease, filter .15s ease, box-shadow .15s ease;
}
.docsort-type-badge:hover {
  transform: translateY(-1px);
  filter: saturate(1.06) brightness(1.04);
  box-shadow: 0 10px 22px rgba(13, 10, 42, .42), inset 0 1px 0 rgba(255, 255, 255, .4);
}
.docsort-type-badge:focus-visible { outline: 2px solid #2ec4b6; outline-offset: 2px; }
.docsort-type-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 1.05em;
  height: 1.05em;
  flex: 0 0 auto;
}
.docsort-type-icon svg { display: block; width: 100%; height: 100%; }
.docsort-type-label { overflow: hidden; text-overflow: ellipsis; }
.docsort-type-badge--dogovor {
  --docsort-chip-bg: linear-gradient(135deg, #5b4bdb 0%, #3b2f9f 100%);
  --docsort-chip-fg: #ffffff;
  --docsort-chip-border: rgba(221, 214, 254, .55);
}
.docsort-type-badge--schet {
  --docsort-chip-bg: linear-gradient(135deg, #fde047 0%, #f59e0b 100%);
  --docsort-chip-fg: #3b1d00;
  --docsort-chip-border: rgba(255, 251, 235, .72);
}
.docsort-type-badge--otchet {
  --docsort-chip-bg: linear-gradient(135deg, #7ff0e2 0%, #2ec4b6 100%);
  --docsort-chip-fg: #053b38;
  --docsort-chip-border: rgba(236, 254, 255, .75);
}
.docsort-type-badge--pending {
  --docsort-chip-bg: linear-gradient(135deg, rgba(30, 27, 75, .9) 0%, rgba(15, 23, 42, .9) 100%);
  --docsort-chip-fg: #f8fafc;
  --docsort-chip-border: rgba(255, 255, 255, .25);
  cursor: default;
}
.docsort-type-badge--pending:hover { transform: none; filter: none; }
.docsort-type-spinner {
  display: inline-block;
  width: .78em;
  height: .78em;
  box-sizing: border-box;
  flex: 0 0 auto;
  border: 2px solid rgba(255, 255, 255, .3);
  border-top-color: #5eead4;
  border-radius: 50%;
  animation: docsort-type-spin 1s linear infinite;
}
@keyframes docsort-type-spin { to { transform: rotate(360deg); } }
.docsort-type-badge--inline {
  position: static !important;
  transform: none !important;
  max-width: none;
  padding: .24rem .56rem .24rem .44rem;
  font-size: 11.5px;
  vertical-align: middle;
  box-shadow: 0 4px 10px rgba(13, 10, 42, .22), inset 0 1px 0 rgba(255, 255, 255, .34);
}
.docsort-native-type { display: none !important; }
"""

TOUR_SNIPPET = """
	<style type="text/css">
		/* DocSort: replayable guided tour button */
		#docsort-tour-button {
			position: fixed;
			right: 18px;
			bottom: 18px;
			z-index: 1035;
			display: inline-flex;
			align-items: center;
			gap: .4rem;
			padding: .5rem .95rem;
			border: 1px solid rgba(255, 255, 255, .28);
			border-radius: 999px;
			background: linear-gradient(135deg, hsl(251, 46%, 30%), hsl(190, 52%, 28%));
			color: #fff;
			font: 600 13px/1.2 system-ui, -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
			letter-spacing: .02em;
			box-shadow: 0 6px 18px rgba(26, 20, 56, .32);
			cursor: pointer;
		}
		#docsort-tour-button:hover { filter: brightness(1.12); }
		#docsort-tour-button:focus-visible { outline: 2px solid #2ec4b6; outline-offset: 2px; }
	</style>
	<div id="docsort-tour-host"></div>
	<script type="text/javascript">
		(function () {
			var mounted = false;
			function mountTourButton() {
				if (mounted || !window.__docsortTour) { return; }
				var host = document.getElementById("docsort-tour-host");
				if (!host) { return; }
				mounted = true;
				var btn = document.createElement("button");
				btn.type = "button";
				btn.id = "docsort-tour-button";
				btn.title = "Пройти обучающий тур заново";
				btn.setAttribute("aria-label", "Пройти обучающий тур заново");
				btn.innerHTML = '<svg width="14" height="14" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><path d="M8 15A7 7 0 1 1 8 1a7 7 0 0 1 0 14zm0 1A8 8 0 1 0 8 0a8 8 0 0 0 0 16z"/><path d="M5.255 5.786a.237.237 0 0 0 .241.247h.825c.138 0 .248-.113.266-.25.09-.656.54-1.134 1.342-1.134.686 0 1.314.343 1.314 1.168 0 .635-.374.927-.965 1.371-.673.489-1.206 1.06-1.168 1.987l.003.217a.25.25 0 0 0 .25.246h.811a.25.25 0 0 0 .25-.25v-.105c0-.718.273-.927 1.01-1.486.609-.463 1.244-.977 1.244-2.056 0-1.511-1.276-2.241-2.673-2.241-1.267 0-2.655.59-2.75 2.286zm1.557 5.763c0 .533.425.927 1.01.927.609 0 1.028-.394 1.028-.927 0-.552-.42-.94-1.029-.94-.584 0-1.009.388-1.009.94z"/></svg><span>Тур</span>';
				btn.addEventListener("click", function () {
					var tour = window.__docsortTour;
					if (tour && typeof tour.start === "function") { tour.start(); }
				});
				host.appendChild(btn);
			}
			var timer = setInterval(function () { mountTourButton(); if (mounted) { clearInterval(timer); } }, 300);
			if (document.readyState !== "loading") { mountTourButton(); }
			document.addEventListener("DOMContentLoaded", mountTourButton);
		})();
	</script>
"""

TYPE_BADGE_SNIPPET = r"""
	<div id="docsort-type-runtime" hidden></div>
	<script type="text/javascript">
		(function () {
			"use strict";
			var ICONS = {
				dogovor: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 3.5h6.6L18 7.9V20.5H7z"/><path d="M13.4 3.5v4.6H18"/><path d="M9.6 13.6l1.9 1.9 3.6-3.9"/></svg>',
				schet: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 3.5h12v17l-2.4-1.5-2.4 1.5-2.4-1.5L8.4 20.5 6 19z"/><path d="M9 8.5h6M9 12.5h6M9 16.5h3.5"/></svg>',
				otchet: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20.5h16"/><rect x="6" y="12" width="3" height="8.5" rx=".6"/><rect x="10.5" y="8" width="3" height="12.5" rx=".6"/><rect x="15" y="4" width="3" height="16.5" rx=".6"/></svg>',
				other: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M7 3.5h6.6L18 7.9V20.5H7z"/><path d="M13.4 3.5v4.6H18"/><path d="M9.6 12h6M9.6 15.5h6"/></svg>'
			};
			var pendingDocs = Object.create(null);
			var pollTimer = null;
			var scheduled = false;
			var observing = false;

			function clean(value) {
				return (value || "").replace(/\s+/g, " ").trim();
			}

			function kindOf(name) {
				var n = (name || "").toLowerCase();
				if (n.indexOf("договор") !== -1 || n.indexOf("contract") !== -1 || n.indexOf("agreement") !== -1) { return "dogovor"; }
				if (n.indexOf("счет") !== -1 || n.indexOf("счёт") !== -1 || n.indexOf("инвойс") !== -1 || n.indexOf("invoice") !== -1) { return "schet"; }
				if (n.indexOf("отчет") !== -1 || n.indexOf("отчёт") !== -1 || n.indexOf("report") !== -1) { return "otchet"; }
				return "other";
			}

			function isUnassigned(name) {
				return !name || /^(не установлен|not assigned|not set|unknown|none)$/i.test(name);
			}

			function fillBadge(el, kind, label) {
				el.textContent = "";
				var icon = document.createElement("span");
				icon.className = "docsort-type-icon";
				icon.setAttribute("aria-hidden", "true");
				icon.innerHTML = ICONS[kind] || ICONS.other;
				var text = document.createElement("span");
				text.className = "docsort-type-label";
				text.textContent = label;
				el.appendChild(icon);
				el.appendChild(text);
			}

			function elementDocId(el) {
				if (!el) { return null; }
				var img = el.querySelector("img[src*='/api/documents/']");
				if (img) {
					var match = (img.getAttribute("src") || "").match(/\/api\/documents\/(\d+)\//);
					if (match) { return match[1]; }
				}
				var boxes = el.querySelectorAll("input[id^='smallCardCheck'], input[id^='docCheck'], input[id^='largeCardCheck']");
				for (var i = 0; i < boxes.length; i++) {
					var idMatch = (boxes[i].id || "").match(/(\d+)$/);
					if (idMatch) { return idMatch[1]; }
				}
				var link = el.querySelector("a[href^='/documents/']");
				if (link) {
					var linkMatch = (link.getAttribute("href") || "").match(/^\/documents\/(\d+)/);
					if (linkMatch) { return linkMatch[1]; }
				}
				return null;
			}

			function nativeControl(card) {
				var nodes = card.querySelectorAll("button.list-group-item, a.list-group-item");
				for (var i = 0; i < nodes.length; i++) {
					var title = nodes[i].getAttribute("title") || "";
					if (/документ|document\s*type/i.test(title)) { return nodes[i]; }
				}
				return null;
			}

			function nativeName(ctrl) {
				if (!ctrl) { return ""; }
				var small = ctrl.querySelector("small");
				var name = clean(small ? small.textContent : ctrl.textContent);
				return isUnassigned(name) ? "" : name;
			}

			function overlayHost(card) {
				return card.querySelector(".document-card") || card;
			}

			function findOverlay(host) {
				var list = host.querySelectorAll('.docsort-type-badge[data-docsort-overlay="1"]');
				for (var i = 0; i < list.length; i++) {
					if (list[i].parentNode === host) { return list[i]; }
				}
				return null;
			}

			function makePendingBadge(docId, inline) {
				var span = document.createElement("span");
				span.className = "docsort-type-badge docsort-type-badge--pending" + (inline ? " docsort-type-badge--inline" : "");
				span.setAttribute("data-docsort-overlay", inline ? "0" : "1");
				span.setAttribute("data-docsort-doc", docId);
				if (inline) { span.setAttribute("data-docsort-table", "1"); }
				span.setAttribute("role", "status");
				span.setAttribute("aria-live", "polite");
				span.title = "Тип документа ещё определяется";
				var spinner = document.createElement("span");
				spinner.className = "docsort-type-spinner";
				spinner.setAttribute("aria-hidden", "true");
				var text = document.createElement("span");
				text.className = "docsort-type-label";
				text.textContent = "Определяется…";
				span.appendChild(spinner);
				span.appendChild(text);
				return span;
			}

			function makeTypedButton(kind, label, inline, onActivate) {
				var btn = document.createElement("button");
				btn.type = "button";
				btn.className = "docsort-type-badge docsort-type-badge--" + kind + (inline ? " docsort-type-badge--inline" : "");
				btn.setAttribute("data-docsort-overlay", inline ? "0" : "1");
				if (inline) { btn.setAttribute("data-docsort-table", "1"); }
				btn.setAttribute("data-docsort-kind", kind);
				btn.setAttribute("data-docsort-label", label);
				btn.title = "Тип документа: " + label + " — нажмите, чтобы отфильтровать";
				btn.setAttribute("aria-label", btn.title);
				fillBadge(btn, kind, label);
				btn.addEventListener("click", function (ev) {
					ev.preventDefault();
					ev.stopPropagation();
					onActivate();
				});
				return btn;
			}

			function navigateType(typeId) {
				window.location.href = "/documents?document_type__id=" + encodeURIComponent(String(typeId));
			}

			function resolvePendingNode(oldNode, typeId, typeName) {
				var inline = oldNode.getAttribute("data-docsort-table") === "1";
				var kind = kindOf(typeName);
				var btn = makeTypedButton(kind, typeName, inline, function () {
					if (!inline) {
						var card = btn.closest("pngx-document-card-small, pngx-document-card-large");
						var ctrl = card ? nativeControl(card) : null;
						if (ctrl) { ctrl.click(); return; }
					}
					navigateType(typeId);
				});
				if (oldNode.parentNode) { oldNode.parentNode.replaceChild(btn, oldNode); }
			}

			function applyResolvedType(docId, typeId, typeName) {
				var nodes = document.querySelectorAll('.docsort-type-badge--pending[data-docsort-doc="' + docId + '"]');
				for (var i = 0; i < nodes.length; i++) {
					resolvePendingNode(nodes[i], typeId, typeName);
				}
			}

			function schedulePoll() {
				if (pollTimer || !Object.keys(pendingDocs).length) { return; }
				pollTimer = window.setTimeout(pollPending, 6000);
			}

			function pollPending() {
				pollTimer = null;
				var ids = Object.keys(pendingDocs);
				if (!ids.length) { return; }
				var url = "/api/documents/?fields=id,document_type&page_size=100&ordering=-id&id__in=" + encodeURIComponent(ids.join(","));
				fetch(url, { credentials: "same-origin", headers: { "Accept": "application/json" } })
					.then(function (response) { return response.ok ? response.json() : null; })
					.then(function (data) {
						if (!data || !Array.isArray(data.results)) { return; }
						var found = Object.create(null);
						var updates = Object.create(null);
						for (var i = 0; i < data.results.length; i++) {
							var item = data.results[i];
							var id = String(item.id);
							found[id] = true;
							if (item.document_type) { updates[id] = item.document_type; }
						}
						for (var j = 0; j < ids.length; j++) {
							if (!found[ids[j]]) { delete pendingDocs[ids[j]]; }
						}
						var updateIds = Object.keys(updates);
						if (!updateIds.length) { schedulePoll(); return; }
						fetch("/api/document_types/?page_size=100", { credentials: "same-origin", headers: { "Accept": "application/json" } })
							.then(function (response) { return response.ok ? response.json() : null; })
							.then(function (types) {
								var names = Object.create(null);
								var list = types && Array.isArray(types.results) ? types.results : [];
								for (var k = 0; k < list.length; k++) { names[String(list[k].id)] = list[k].name; }
								for (var u = 0; u < updateIds.length; u++) {
									var did = updateIds[u];
									var tid = updates[did];
									var label = names[String(tid)];
									delete pendingDocs[did];
									if (label) { applyResolvedType(did, tid, label); }
								}
								schedulePoll();
							})
							.catch(function () { schedulePoll(); });
					})
					.catch(function () { schedulePoll(); });
			}

			function enhanceCard(card, seen) {
				var host = overlayHost(card);
				if (!host) { return; }
				var ctrl = nativeControl(card);
				var name = nativeName(ctrl);
				var docId = elementDocId(card);
				var overlay = findOverlay(host);
				if (name) {
					if (ctrl) { ctrl.classList.add("docsort-native-type"); }
					var kind = kindOf(name);
					if (overlay && !overlay.classList.contains("docsort-type-badge--pending")) {
						if (overlay.getAttribute("data-docsort-kind") !== kind || overlay.getAttribute("data-docsort-label") !== name) {
							overlay.className = "docsort-type-badge docsort-type-badge--" + kind;
							overlay.setAttribute("data-docsort-overlay", "1");
							overlay.setAttribute("data-docsort-kind", kind);
							overlay.setAttribute("data-docsort-label", name);
							overlay.title = "Тип документа: " + name + " — нажмите, чтобы отфильтровать";
							overlay.setAttribute("aria-label", overlay.title);
							fillBadge(overlay, kind, name);
						}
						if (docId) { delete pendingDocs[docId]; }
						return;
					}
					if (overlay && overlay.parentNode) { overlay.parentNode.removeChild(overlay); }
					var btn = makeTypedButton(kind, name, false, function () {
						var cur = nativeControl(card);
						if (cur) { cur.click(); }
					});
					host.appendChild(btn);
					if (docId) { delete pendingDocs[docId]; card.setAttribute("data-docsort-doc", docId); }
					return;
				}
				if (overlay && !overlay.classList.contains("docsort-type-badge--pending") && overlay.getAttribute("data-docsort-kind")) {
					return;
				}
				if (!docId) { return; }
				if (ctrl) { ctrl.classList.add("docsort-native-type"); }
				seen[docId] = true;
				pendingDocs[docId] = true;
				if (overlay && overlay.classList.contains("docsort-type-badge--pending")) { return; }
				if (overlay && overlay.parentNode) { overlay.parentNode.removeChild(overlay); }
				host.appendChild(makePendingBadge(docId, false));
			}

			function typeColumnIndex(table) {
				var ths = table.querySelectorAll("thead th");
				for (var i = 0; i < ths.length; i++) {
					var label = clean(ths[i].textContent).toLowerCase();
					if (label === "тип документа" || label === "document type") { return i; }
				}
				return -1;
			}

			function enhanceTableRow(row, col, seen) {
				var cell = row.cells && row.cells[col];
				if (!cell) { return; }
				var docId = elementDocId(row);
				var badge = cell.querySelector(".docsort-type-badge");
				if (badge && !badge.classList.contains("docsort-type-badge--pending")) { return; }
				var anchor = cell.querySelector("a");
				var name = anchor ? clean(anchor.textContent) : "";
				if (anchor && name && !isUnassigned(name)) {
					var kind = kindOf(name);
					anchor.classList.add("docsort-type-badge", "docsort-type-badge--inline");
					anchor.classList.add("docsort-type-badge--" + kind);
					anchor.setAttribute("data-docsort-kind", kind);
					anchor.setAttribute("data-docsort-label", name);
					fillBadge(anchor, kind, name);
					anchor.title = "Тип документа: " + name + " — нажмите, чтобы отфильтровать";
					anchor.setAttribute("aria-label", anchor.title);
					if (badge && badge.parentNode) { badge.parentNode.removeChild(badge); }
					if (docId) { delete pendingDocs[docId]; }
					return;
				}
				if (anchor) { anchor.classList.add("docsort-native-type"); }
				if (!docId) { return; }
				seen[docId] = true;
				pendingDocs[docId] = true;
				if (badge && badge.classList.contains("docsort-type-badge--pending")) { return; }
				if (badge && badge.parentNode) { badge.parentNode.removeChild(badge); }
				cell.appendChild(makePendingBadge(docId, true));
			}

			function enhanceAll() {
				cleanupLegacyUi();
				var seen = Object.create(null);
				var cards = document.querySelectorAll("pngx-document-card-small, pngx-document-card-large");
				for (var i = 0; i < cards.length; i++) { enhanceCard(cards[i], seen); }
				var tables = document.querySelectorAll("pngx-document-list table");
				for (var t = 0; t < tables.length; t++) {
					var col = typeColumnIndex(tables[t]);
					if (col < 0) { continue; }
					var rows = tables[t].querySelectorAll("tbody tr");
					for (var r = 0; r < rows.length; r++) { enhanceTableRow(rows[r], col, seen); }
				}
				for (var id in pendingDocs) {
					if (!seen[id]) { delete pendingDocs[id]; }
				}
				if (Object.keys(pendingDocs).length) { schedulePoll(); }
			}

			function cleanupLegacyUi() {
				var removable = document.querySelectorAll('a[href^="#docsort-"], .btn-whats-new, .welcome-widget, pngx-welcome-widget');
				for (var i = 0; i < removable.length; i++) {
					if (removable[i].parentNode) { removable[i].parentNode.removeChild(removable[i]); }
				}
				var sidebarOption = document.getElementById("sidebar-item-setting-documentation");
				if (sidebarOption) {
					var optionRow = sidebarOption.closest ? sidebarOption.closest(".form-check") : null;
					if (optionRow && optionRow.parentNode) { optionRow.parentNode.removeChild(optionRow); }
					else if (sidebarOption.parentNode) { sidebarOption.parentNode.removeChild(sidebarOption); }
				}
				var sidebarSwitches = document.querySelectorAll('input[aria-label="Документация"], input[aria-label="Documentation"]');
				for (var sw = 0; sw < sidebarSwitches.length; sw++) {
					var navItem = sidebarSwitches[sw].closest ? sidebarSwitches[sw].closest("li.nav-item") : null;
					if (navItem && navItem.parentNode) { navItem.parentNode.removeChild(navItem); }
				}
				var tooltips = document.querySelectorAll('[title*="PAPERLESS_"]');
				for (var tp = 0; tp < tooltips.length; tp++) {
					var tip = tooltips[tp].getAttribute("title") || "";
					tip = tip.replace(/PAPERLESS_[A-Z0-9_]+\s+установлено\s+вне\s+ДокСорт/g, "Значение задано вне ДокСорт");
					tip = tip.replace(/PAPERLESS_[A-Z0-9_]+\s+is set externally/gi, "Value is set externally");
					tip = tip.replace(/PAPERLESS_/g, "");
					tooltips[tp].setAttribute("title", tip);
				}
				var headings = document.querySelectorAll("h1, h2, h3, h4, h5, h6");
				for (var h = 0; h < headings.length; h++) {
					var heading = headings[h];
					var text = clean(heading.textContent);
					if (heading.id !== "update-checking" && text !== "Проверка обновлений" && text !== "Update checking") { continue; }
					var next = heading.nextElementSibling;
					if (next && next.querySelector && next.querySelector('[formcontrolname="updateCheckingEnabled"]')) {
						if (next.parentNode) { next.parentNode.removeChild(next); }
					}
					if (heading.parentNode) { heading.parentNode.removeChild(heading); }
				}
				var controls = document.querySelectorAll('[formcontrolname="updateCheckingEnabled"]');
				for (var c = 0; c < controls.length; c++) {
					var control = controls[c];
					var row = control.closest ? control.closest(".row") : null;
					if (row && row.parentNode) { row.parentNode.removeChild(row); }
					else if (control.parentNode) { control.parentNode.removeChild(control); }
				}
			}

			function scheduleEnhance() {
				if (scheduled) { return; }
				scheduled = true;
				window.requestAnimationFrame(function () {
					scheduled = false;
					enhanceAll();
				});
			}

			function init() {
				if (!document.body || observing) { return; }
				observing = true;
				enhanceAll();
				new MutationObserver(scheduleEnhance).observe(document.body, { childList: true, subtree: true });
				window.addEventListener("popstate", scheduleEnhance);
			}

			if (document.readyState === "loading") {
				document.addEventListener("DOMContentLoaded", init);
			} else {
				init();
			}
		})();
	</script>
"""

TEXT_EXTS = {
    ".py", ".html", ".txt", ".js", ".mjs", ".cjs", ".json", ".webmanifest",
    ".css", ".svg", ".md", ".po", ".xml", ".yml", ".yaml", ".toml", ".cfg",
    ".ini", ".example",
}
SKIP_PARTS = {".git", "node_modules", "__pycache__", ".venv", ".mypy_cache"}

REPLACEMENTS = [
    ("The Paperless-ngx Team", BRAND),
    ("Paperless-ngx project and contributors", BRAND),
    ("Paperless-ngx Contributors", BRAND),
    ("https://docs.paperless-ngx.com", "#docsort-help"),
    ("https://github.com/paperless-ngx", "#docsort-source"),
    ("https://api.github.com/repos/paperless-ngx", "#docsort-source"),
    ("github.com/paperless-ngx", "#docsort-source"),
    ("Paperless-ngx", BRAND),
    ("paperless-ngx", "docsort"),
]
# Old author traces, update-check reminders and community promos are stripped
# from every text asset at build time, in addition to the runtime cleanup.
CLEANUP_REPLACEMENTS = [
    ("Star ДокСорт on GitHub", ""),
    ("All releases", ""),
    ("Need support? Ask in Discussions", ""),
    ("View on GitHub", ""),
    ("How to update", ""),
    ("What's new in ДокСорт", ""),
    ("See what's new in this version", ""),
    ("What's new", ""),
    (
        "Проверка обновлений работает путем обращения к публичному GitHub API для определения новой версии. "
        "Фактическое обновление приложения по-прежнему должно выполняться вручную.",
        "",
    ),
    (
        "Update checking works by pinging the public GitHub API for the latest release to determine whether a new version is available. "
        "Actual updating of the app must still be performed manually.",
        "",
    ),
    ("ДокСорт can automatically check for updates and show release notes here, fetched from GitHub.", ""),
    ("Release notes are fetched from GitHub when update checking is enabled.", ""),
    ("Release notes could not be loaded.", ""),
    ("Loading release notes...", ""),
    ("Проверка обновлений", ""),
    ("Включить проверку обновлений", ""),
    ("Настроить проверку обновлений", ""),
    ("Configure update checking", ""),
    ("Enable update checking", ""),
    ("Update checking", ""),
    ("An error occurred while saving update checking settings.", ""),
    ("Error migrating update checking setting", ""),
    # Welcome widget and guided-tour promo text.
    (
        "Есть <em>множество</em> других функций и возможностей, которые мы не рассмотрели, но этого должно быть достаточно для начала. "
        "Посмотрите документацию или посетите проект на GitHub, чтобы узнать больше или сообщить о проблемах.",
        "Это основные возможности ДокСорт. Теперь вы можете загружать документы и работать с ними в обычном режиме.",
    ),
    ("Наконец, от имени каждого участника этого поддерживаемого сообществом проекта, благодарим вас за использование ДокСорт!", ""),
    (
        "There are <em>tons</em> more features and info we didn't cover here, but this should get you started. "
        "Check out the documentation or visit the project on GitHub to learn more or to report issues.",
        "That covers the essentials. You can now upload documents and use ДокСорт day to day.",
    ),
    ("Lastly, on behalf of every contributor to this community-supported project, thank you for using ДокСорт!", ""),
    (
        "Вы готовы начать загружать документы! Изучите различные функции этого веб-приложения самостоятельно, или начните короткий тур с помощью кнопки ниже.",
        "Загружайте документы: ДокСорт распознает текст и определит тип каждого документа.",
    ),
    (
        "You're ready to start uploading documents! Explore the various features of this web app on your own, or start a quick tour using the button below.",
        "Upload documents: ДокСорт recognizes text and assigns the document type automatically.",
    ),
    ("Спасибо, что являетесь частью сообщества ДокСорт!", ""),
    ("Thanks for being a part of the ДокСорт community!", ""),
    ("ДокСорт работает!", "ДокСорт"),
    ("ДокСорт is running!", "ДокСорт"),
    (
        "Более подробная информация о том, как использовать и настроить ДокСорт всегда доступна в",
        "Подробнее о работе с ДокСорт — в",
    ),
    (
        "More detail on how to use and configure ДокСорт is always available in the",
        "More detail on using ДокСорт is available in the",
    ),
    (
        '<a href="#docsort-help">{% translate "Here\'s a link to the docs." %}</a>',
        "",
    ),
]
RU_LOCALE_REPLACEMENTS = [
    ("OCR Templates", "Шаблоны OCR"),
    ("Upload Files", "Загрузить файлы"),
    ("Set externally", "Задано извне"),
    ("Show document processing status", "Показать статус обработки документа"),
    ("No OCR templates defined.", "Шаблоны OCR не добавлены."),
]
BYLINE_RE = re.compile(r'\s*<span[^>]*class="[^"]*byline[^"]*"[^>]*>[^<]*</span>')
WORD_PAPERLESS_RE = re.compile(r"\bPaperless\b(?!-)")


def brand_text(text: str, *, ru: bool = False) -> str:
    for old, new in REPLACEMENTS:
        text = text.replace(old, new)
    text = WORD_PAPERLESS_RE.sub(BRAND, text)
    text = text.replace('{% translate "ДокСорт is loading..." %}', "ДокСорт загружается…")
    for old, new in CLEANUP_REPLACEMENTS:
        text = text.replace(old, new)
    if ru:
        for old, new in RU_LOCALE_REPLACEMENTS:
            text = text.replace(old, new)
    # Expose the Angular tour service so the replay button can start the tour.
    text = text.replace(
        "this.tourService=M(el),this.renderer=M(oo)",
        "this.tourService=M(el),window.__docsortTour=this.tourService,this.renderer=M(oo)",
    )
    return text


changed: list[str] = []


def patch_text(path: Path, *, css: bool = False) -> None:
    try:
        if not path.is_file() or path.stat().st_size > 40 * 1024 * 1024:
            return
        raw = path.read_bytes()
        if b"\x00" in raw[:4096]:
            return
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError):
        return
    new = brand_text(text, ru=("ru-RU" in path.parts))
    if path.suffix == ".html":
        new = BYLINE_RE.sub("", new)
    if path.name == "index.html" and "</body>" in new:
        if "{% load static i18n %}" in new and 'id="docsort-tour-host"' not in new:
            new = new.replace("</body>", TOUR_SNIPPET + "\n</body>")
        if 'id="docsort-type-runtime"' not in new:
            new = new.replace("</body>", TYPE_BADGE_SNIPPET + "\n</body>")
    if css and "/* DocSort brand overrides */" not in new:
        new += BRAND_CSS
    if new != text:
        path.write_text(new, encoding="utf-8")
        changed.append(str(path))


def patch_manifest(path: Path) -> None:
    try:
        if not path.is_file() or path.is_symlink():
            return
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    data["name"] = BRAND
    data["short_name"] = BRAND
    data["description"] = "ДокСорт — учёт, OCR и классификация PDF-документов"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    changed.append(str(path))


def patch_tree(root: Path) -> None:
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        dirnames[:] = [d for d in dirnames if d not in SKIP_PARTS]
        dp = Path(dirpath)
        for name in filenames:
            p = dp / name
            if p.suffix in TEXT_EXTS:
                patch_text(p, css=(p.name == "styles.css"))


def apply_assets() -> None:
    # App/header logo, favicons and PWA icons for every locale.
    icon_names = [
        "logo.png", "favicon.ico", "icon-192.png", "icon-512.png",
        "icon-512-maskable.png", "apple-touch-icon.png",
    ]
    for loc_dir in sorted((SRC / "documents/static/frontend").glob("*")):
        if not loc_dir.is_dir():
            continue
        for name in icon_names:
            if name == "logo.png" or name == "favicon.ico":
                continue
            shutil.copyfile(ASSETS / name, loc_dir / name)
    # favicon served by FaviconView
    fav_target = SRC / "paperless/static/paperless/img/favicon.ico"
    fav_target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ASSETS / "favicon.ico", fav_target)
    # Static copy (usually a symlink, but handle a regular copy too).
    fav_static = STATIC / "paperless/img/favicon.ico"
    if fav_static.exists() and not fav_static.is_symlink():
        shutil.copyfile(ASSETS / "favicon.ico", fav_static)

    # Inline SVG used by the loading screen and account pages.
    snippets = SRC / "documents/templates/docsort/snippets"
    shutil.copyfile(ASSETS / "logo-inline.svg", snippets / "svg_logo.html")
    shutil.copyfile(ASSETS / "favicon-inline.svg", snippets / "svg_leaf.html")


def rebuild_precompressed() -> None:
    count = 0
    # Rebuild every precompressed frontend asset from its patched plain source.
    frontend = STATIC / "frontend"
    if not frontend.is_dir():
        return
    for dirpath, _dirnames, filenames in os.walk(frontend, followlinks=False):
        dp = Path(dirpath)
        for name in filenames:
            p = dp / name
            if name.endswith(".br"):
                base = p.with_name(name[:-3])
                if not base.is_file():
                    continue
                data = base.read_bytes()
                tmp = p.with_name(p.name + ".tmp")
                tmp.write_bytes(brotli.compress(data, quality=4))
                os.replace(tmp, p)
                count += 1
            elif name.endswith(".gz"):
                base = p.with_name(name[:-3])
                if not base.is_file():
                    continue
                data = base.read_bytes()
                tmp = p.with_name(p.name + ".tmp")
                tmp.write_bytes(gzip.compress(data, compresslevel=6, mtime=0))
                os.replace(tmp, p)
                count += 1
    print(f"[docsort] rebuilt {count} precompressed assets")


def main() -> int:
    if not ASSETS.is_dir():
        print(f"assets directory not found: {ASSETS}", file=sys.stderr)
        return 1

    # 1. Patch every backend/template/frontend text file in the source tree.
    patch_tree(SRC)

    # 2. Patch plain files in the collectstatic tree as well (in case some are
    #    independent copies rather than symlinks into SRC).
    for loc_dir in sorted((STATIC / "frontend").glob("*")):
        if not loc_dir.is_dir():
            continue
        for p in [loc_dir / "index.html", loc_dir / "main.js", loc_dir / "styles.css",
                  loc_dir / "manifest.webmanifest", loc_dir / "polyfills.js"]:
            patch_text(p, css=(p.name == "styles.css"))

    # 3. Manifests: replace the old app name and marketing description.
    for mf in list((SRC / "documents/static/frontend").glob("*/manifest.webmanifest")) + \
              list((STATIC / "frontend").glob("*/manifest.webmanifest")):
        patch_manifest(mf)

    # 3b. Template includes were renamed from paperless-ngx/ to docsort/, so
    #     move the template directory to match the patched include paths.
    old_tpl = SRC / "documents/templates/paperless-ngx"
    new_tpl = SRC / "documents/templates/docsort"
    if old_tpl.is_dir() and not new_tpl.exists():
        shutil.move(str(old_tpl), str(new_tpl))

    # 4. Logos, icons and inline SVG.
    apply_assets()

    # 5. Rebuild WhiteNoise .br/.gz files from patched plain files.
    rebuild_precompressed()

    print(f"[docsort] patched {len(changed)} text files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
