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
BYLINE_RE = re.compile(r'\s*<span[^>]*class="[^"]*byline[^"]*"[^>]*>[^<]*</span>')
WORD_PAPERLESS_RE = re.compile(r"\bPaperless\b(?!-)")


def brand_text(text: str) -> str:
    for old, new in REPLACEMENTS:
        text = text.replace(old, new)
    text = WORD_PAPERLESS_RE.sub(BRAND, text)
    text = text.replace('{% translate "ДокСорт is loading..." %}', "ДокСорт загружается…")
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
    new = brand_text(text)
    if path.suffix == ".html":
        new = BYLINE_RE.sub("", new)
    if (
        path.name == "index.html"
        and "{% load static i18n %}" in new
        and 'id="docsort-tour-host"' not in new
        and "</body>" in new
    ):
        new = new.replace("</body>", TOUR_SNIPPET + "\n</body>")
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
