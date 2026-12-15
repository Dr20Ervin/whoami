#!/usr/bin/env python3
"""Sync 205hlab ADRs and operational runbooks into site/projects.html."""

from __future__ import annotations

import argparse
import html
import pathlib
import re
import sys
import urllib.parse
import urllib.request

RAW_BASE_URL = "https://raw.githubusercontent.com/Dr20Ervin/205hlab/main"
BLOB_BASE_URL = "https://github.com/Dr20Ervin/205hlab/blob/main"
ADR_README_REL = "docs/adr/README.md"
RUNBOOKS_README_REL = "docs/runbooks/README.md"

ITEMS_PER_PAGE = 5
MAX_PAGES = 6

ADR_ROW_RE = re.compile(
    r"^\|\s*\*\*\[(?P<id>[^\]]+)\]\((?P<href>[^)]+)\)\*\*\s*"
    r"\|\s*(?P<title>[^|]+?)\s*"
    r"\|\s*(?P<domain>[^|]+?)\s*"
    r"\|\s*(?P<status>[^|]+?)\s*\|"
)

RUNBOOK_ROW_RE = re.compile(
    r"^\|\s*\*\*\[`?(?P<label>[^`\]\)]+)`?\]\((?P<href>[^)]+)\)\*\*\s*"
    r"\|\s*(?P<scope>[^|]+?)\s*"
    r"\|\s*(?P<trigger>[^|]+?)\s*"
    r"\|\s*(?P<sla>[^|]+?)\s*\|"
)


class DocEntry:
    __slots__ = ("doc_id", "title", "meta", "url")

    def __init__(self, doc_id: str, title: str, meta: str, url: str):
        self.doc_id = doc_id
        self.title = title
        self.meta = meta
        self.url = url


def _fetch_text(source_dir: pathlib.Path | None, rel_path: str) -> str:
    if source_dir is not None:
        return (source_dir / rel_path).read_text(encoding="utf-8")
    url = f"{RAW_BASE_URL}/{rel_path}"
    req = urllib.request.Request(url, headers={"User-Agent": "whoami-docs-sync/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data: bytes = resp.read()
    return data.decode("utf-8")


def _extract_section_lines(markdown: str, heading_fragment: str) -> list[str]:
    lines = markdown.splitlines()
    in_section = False
    section_lines: list[str] = []
    for line in lines:
        if not in_section:
            if line.lstrip().startswith("##") and heading_fragment in line:
                in_section = True
            continue
        stripped = line.strip()
        if stripped == "---" or stripped.startswith("##"):
            break
        section_lines.append(line)
    if not section_lines:
        raise ValueError(f"Section containing {heading_fragment!r} not found")
    return section_lines


def _clean_markdown(text: str) -> str:
    cleaned = re.sub(r"`([^`]+)`", r"\1", text)
    cleaned = cleaned.replace(" -> ", " \u2192 ")
    return " ".join(cleaned.split())


def _resolve_doc_url(href: str, rel_dir: str) -> str:
    """Validate and resolve a synced doc href to an HTTPS URL."""
    cleaned = href.strip()
    if not cleaned or any(ch.isspace() or ord(ch) < 32 for ch in cleaned):
        raise ValueError(f"Unsafe doc href: {href!r}")
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme or cleaned.startswith("//"):
        if parsed.scheme != "https" or not parsed.netloc:
            raise ValueError(f"Refusing non-HTTPS doc URL: {href!r}")
        return cleaned
    parts = cleaned.split("/")
    if cleaned.startswith("/") or ".." in parts or "" in parts:
        raise ValueError(f"Unsafe relative doc href: {href!r}")
    return f"{BLOB_BASE_URL}/{rel_dir}/{cleaned}"


def parse_adrs(markdown: str) -> list[DocEntry]:
    entries: list[DocEntry] = []
    for line in _extract_section_lines(markdown, "Architecture Decision Log"):
        match = ADR_ROW_RE.match(line.strip())
        if not match:
            continue
        status = match.group("status").strip().strip("`")
        if status.lower() != "accepted":
            continue
        domain = _clean_markdown(match.group("domain")).split("&")[0].strip()
        url = _resolve_doc_url(match.group("href"), "docs/adr")
        entries.append(
            DocEntry(
                doc_id=_clean_markdown(match.group("id")),
                title=_clean_markdown(match.group("title")),
                meta=domain,
                url=url,
            )
        )
    if not entries:
        raise ValueError("No accepted ADRs parsed from 205hlab ADR README")
    return entries


def _extract_sla_meta(sla_cell: str) -> str:
    rto_match = re.search(r"RTO:\s*([^`]+)", sla_cell)
    if rto_match:
        return f"RTO {rto_match.group(1).strip()}"
    rpo_match = re.search(r"RPO:\s*([^`]+)", sla_cell)
    if rpo_match:
        return f"RPO {rpo_match.group(1).strip()}"
    return "SOP"


def parse_runbooks(markdown: str) -> list[DocEntry]:
    entries: list[DocEntry] = []
    for idx, line in enumerate(
        (
            l
            for l in _extract_section_lines(markdown, "Master Runbook Catalog")
            if RUNBOOK_ROW_RE.match(l.strip())
        ),
        start=1,
    ):
        match = RUNBOOK_ROW_RE.match(line.strip())
        assert match is not None
        url = _resolve_doc_url(match.group("href"), "docs/runbooks")
        entries.append(
            DocEntry(
                doc_id=f"SOP-{idx:02d}",
                title=_clean_markdown(match.group("scope")),
                meta=_extract_sla_meta(match.group("sla")),
                url=url,
            )
        )
    if not entries:
        raise ValueError("No operational runbooks parsed from 205hlab runbooks README")
    return entries


def _chunk_entries(entries: list[DocEntry]) -> list[list[DocEntry]]:
    chunks = [
        entries[i : i + ITEMS_PER_PAGE]
        for i in range(0, len(entries), ITEMS_PER_PAGE)
    ]
    if len(chunks) > MAX_PAGES:
        overflow = [entry for group in chunks[MAX_PAGES:] for entry in group]
        chunks = chunks[: MAX_PAGES - 1] + [chunks[MAX_PAGES - 1] + overflow]
    return chunks


def _render_list_items(entries: list[DocEntry], indent: int = 14) -> str:
    pad = " " * indent
    blocks: list[str] = []
    for entry in entries:
        url = html.escape(entry.url, quote=True)
        doc_id = html.escape(entry.doc_id, quote=False)
        title = html.escape(entry.title, quote=False)
        meta = html.escape(entry.meta, quote=False)
        blocks.append(
            "\n".join(
                [
                    f"{pad}<li>",
                    f'{pad}  <a href="{url}" target="_blank" rel="noopener noreferrer" class="doc-item">',
                    f'{pad}    <span class="doc-id">{doc_id}</span>',
                    f'{pad}    <span class="doc-title">{title}</span>',
                    f'{pad}    <span class="doc-meta">{meta} &#8599;</span>',
                    f"{pad}  </a>",
                    f"{pad}</li>",
                ]
            )
        )
    return "\n".join(blocks)


def _render_paginated_body(
    entries: list[DocEntry], prefix: str, aria_label: str, popover_id: str
) -> str:
    pages = _chunk_entries(entries)
    total_pages = len(pages)
    escaped_label = html.escape(aria_label, quote=True)
    if total_pages == 1:
        return "\n".join(
            [
                '            <ul class="doc-list">',
                _render_list_items(pages[0], indent=14),
                "            </ul>",
                f'            <nav class="doc-pager-bar doc-pager-bar-single" aria-label="{escaped_label}">',
                '              <span class="pager-status">1 / 1</span>',
                f'              <button type="button" popovertarget="{popover_id}" class="pager-btn">[ All ]</button>',
                "            </nav>",
            ]
        )

    parts: list[str] = []
    for page_num in range(1, total_pages + 1):
        checked_attr = " checked" if page_num == 1 else ""
        parts.append(
            f'            <input type="radio" name="{prefix}-page" id="{prefix}-page-{page_num}" class="sr-only" data-page-radio="{page_num}" aria-label="{prefix.upper()} page {page_num}"{checked_attr}>'
        )

    for page_num, page_entries in enumerate(pages, start=1):
        parts.extend(
            [
                f'            <ul class="doc-list doc-page" data-page="{page_num}">',
                _render_list_items(page_entries, indent=14),
                "            </ul>",
            ]
        )

    for page_num in range(1, total_pages + 1):
        prev_ctrl = (
            '                <span class="pager-btn pager-btn-disabled" aria-disabled="true">&lt;</span>'
            if page_num == 1
            else f'                <label for="{prefix}-page-{page_num - 1}" class="pager-btn" aria-label="Previous page">&lt;</label>'
        )
        next_ctrl = (
            '                <span class="pager-btn pager-btn-disabled" aria-disabled="true">&gt;</span>'
            if page_num == total_pages
            else f'                <label for="{prefix}-page-{page_num + 1}" class="pager-btn" aria-label="Next page">&gt;</label>'
        )
        parts.extend(
            [
                f'            <nav class="doc-pager-bar" data-page="{page_num}" aria-label="{escaped_label}, page {page_num}">',
                '              <span class="doc-pager-nav">',
                prev_ctrl,
                f'                <span class="pager-status">{page_num} / {total_pages}</span>',
                next_ctrl,
                "              </span>",
                f'              <button type="button" popovertarget="{popover_id}" class="pager-btn">[ All ]</button>',
                "            </nav>",
            ]
        )

    return "\n".join(parts)


def _replace_once(content: str, pattern: str, replacement: str, label: str) -> str:
    updated, count = re.subn(pattern, replacement, content, flags=re.S)
    if count != 1:
        raise ValueError(f"Expected 1 match for {label}, found {count}")
    return updated


def sync_projects_html(
    target_path: pathlib.Path,
    adrs: list[DocEntry],
    runbooks: list[DocEntry],
    check_only: bool = False,
) -> bool:
    original = target_path.read_text(encoding="utf-8")
    updated = original

    adr_body = _render_paginated_body(
        adrs, "adr", "Architecture Decision Records pagination", "adr-all-popover"
    )
    runbook_body = _render_paginated_body(
        runbooks, "runbook", "Operational Runbooks pagination", "runbook-all-popover"
    )

    updated = _replace_once(
        updated,
        r'(<span class="cell-tag" data-sync="adr-count">)[^<]*(</span>)',
        rf"\g<1>{len(adrs)} ACCEPTED\g<2>",
        "adr-count",
    )
    updated = _replace_once(
        updated,
        r'(<div class="doc-pager" data-sync="adr-body">).*?(</div>)',
        lambda m: f"{m.group(1)}\n{adr_body}\n          {m.group(2)}",
        "adr-body",
    )
    updated = _replace_once(
        updated,
        r'(<span class="rail-index" data-sync="adr-popover-count">)[^<]*(</span>)',
        rf"\g<1>{len(adrs)} ACCEPTED\g<2>",
        "adr-popover-count",
    )
    updated = _replace_once(
        updated,
        r'(<ul class="doc-list" data-sync="adr-popover-list">).*?(</ul>)',
        lambda m: f"{m.group(1)}\n{_render_list_items(adrs, indent=12)}\n          {m.group(2)}",
        "adr-popover-list",
    )
    updated = _replace_once(
        updated,
        r'(<span class="cell-tag" data-sync="runbook-count">)[^<]*(</span>)',
        rf"\g<1>{len(runbooks)} PROCEDURES\g<2>",
        "runbook-count",
    )
    updated = _replace_once(
        updated,
        r'(<div class="doc-pager" data-sync="runbook-body">).*?(</div>)',
        lambda m: f"{m.group(1)}\n{runbook_body}\n          {m.group(2)}",
        "runbook-body",
    )
    updated = _replace_once(
        updated,
        r'(<span class="rail-index" data-sync="runbook-popover-count">)[^<]*(</span>)',
        rf"\g<1>{len(runbooks)} PROCEDURES\g<2>",
        "runbook-popover-count",
    )
    updated = _replace_once(
        updated,
        r'(<ul class="doc-list" data-sync="runbook-popover-list">).*?(</ul>)',
        lambda m: f"{m.group(1)}\n{_render_list_items(runbooks, indent=12)}\n          {m.group(2)}",
        "runbook-popover-list",
    )

    changed = updated != original
    if changed and not check_only:
        target_path.write_text(updated, encoding="utf-8", newline="\n")
    return changed


def sync_journey_html(
    target_path: pathlib.Path,
    adrs: list[DocEntry],
    runbooks: list[DocEntry],
    check_only: bool = False,
) -> bool:
    original = target_path.read_text(encoding="utf-8")
    updated = original

    updated = _replace_once(
        updated,
        r'(<span data-sync="adr-number">)[^<]*(</span>)',
        rf"\g<1>{len(adrs)}\g<2>",
        "adr-number",
    )
    updated = _replace_once(
        updated,
        r'(<span data-sync="runbook-number">)[^<]*(</span>)',
        rf"\g<1>{len(runbooks)}\g<2>",
        "runbook-number",
    )

    changed = updated != original
    if changed and not check_only:
        target_path.write_text(updated, encoding="utf-8", newline="\n")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-dir",
        type=pathlib.Path,
        default=None,
        help="Optional local 205hlab checkout directory instead of GitHub raw fetch",
    )
    parser.add_argument(
        "--target",
        type=pathlib.Path,
        default=pathlib.Path("site/projects.html"),
        help="Target HTML file to update (default: site/projects.html)",
    )
    parser.add_argument(
        "--journey-target",
        type=pathlib.Path,
        default=pathlib.Path("site/journey.html"),
        help="Target journey HTML file to update (default: site/journey.html)",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if site/projects.html or site/journey.html would change without writing",
    )
    args = parser.parse_args()

    adr_md = _fetch_text(args.source_dir, ADR_README_REL)
    runbook_md = _fetch_text(args.source_dir, RUNBOOKS_README_REL)

    adrs = parse_adrs(adr_md)
    runbooks = parse_runbooks(runbook_md)
    projects_changed = sync_projects_html(args.target, adrs, runbooks, check_only=args.check)
    journey_changed = (
        sync_journey_html(args.journey_target, adrs, runbooks, check_only=args.check)
        if args.journey_target.exists()
        else False
    )
    changed = projects_changed or journey_changed
    targets_label = (
        f"{args.target} & {args.journey_target}"
        if args.journey_target.exists()
        else str(args.target)
    )

    if args.check and changed:
        print(
            f"DRIFT: {targets_label} is out of sync with 205hlab ({len(adrs)} ADRs, {len(runbooks)} runbooks)",
            file=sys.stderr,
        )
        return 1

    status = "Updated" if changed else "Already up to date"
    print(f"{status}: {targets_label} ({len(adrs)} ADRs, {len(runbooks)} runbooks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
