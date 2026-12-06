"""HTML / URL to PDF with headless Chromium (Playwright).

Every network request the page makes is checked: only public http(s)
addresses load, so a page can't reach internal services (SSRF).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from app.core.errors import AppError
from app.security.ssrf import check_public_url, is_public_url

NAV_TIMEOUT_MS = 30_000


def _guard(route: Any) -> None:
    url = route.request.url
    if url.startswith(("data:", "blob:", "about:")) or is_public_url(url):
        route.continue_()
    else:
        route.abort("blockedbyclient")


def render_pdf(
    out: Path,
    *,
    html: str | None = None,
    url: str | None = None,
    page_format: str = "A4",
    landscape: bool = False,
    margin_mm: int = 15,
    print_background: bool = True,
    header: str = "",
    footer: str = "",
) -> Path:
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright

    if url:
        check_public_url(url)
    margin = f"{margin_mm}mm"
    template = '<div style="font-size:9px;width:100%;text-align:center;color:#555">{}</div>'
    executable = os.environ.get("CHROMIUM_PATH") or None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=executable, args=["--no-sandbox"])
            try:
                context = browser.new_context(java_script_enabled=True, accept_downloads=False)
                page = context.new_page()
                page.route("**/*", _guard)
                page.set_default_timeout(NAV_TIMEOUT_MS)
                if url:
                    page.goto(url, wait_until="networkidle")
                else:
                    page.set_content(html or "", wait_until="networkidle")
                page.emulate_media(media="print")
                page.pdf(
                    path=str(out),
                    format=page_format,
                    landscape=landscape,
                    print_background=print_background,
                    margin={"top": margin, "bottom": margin, "left": margin, "right": margin},
                    display_header_footer=bool(header or footer),
                    header_template=template.format(_escape(header)) if header else "<span></span>",
                    footer_template=(
                        template.format(_escape(footer).replace("{page}", '<span class="pageNumber"></span>')
                                        .replace("{pages}", '<span class="totalPages"></span>'))
                        if footer else "<span></span>"
                    ),
                    prefer_css_page_size=False,
                )
            finally:
                browser.close()
    except PlaywrightError as error:
        raise AppError(
            "The page couldn't be loaded and saved as PDF. Check the address or file and try again.",
            code="conversion_failed", status_code=422,
        ) from error
    return out


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
