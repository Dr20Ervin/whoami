#!/usr/bin/env python3
"""Sync 205hlab compose stacks, container counts, and service icons into whoami."""

from __future__ import annotations

import argparse
import html
import json
import os
import pathlib
import re
import struct
import sys
import urllib.error
import urllib.parse
import urllib.request
from xml.etree import ElementTree

REPO = "Dr20Ervin/205hlab"
BRANCH = "main"
TREE_API_URL = f"https://api.github.com/repos/{REPO}/git/trees/{BRANCH}?recursive=1"
RAW_BASE_URL = f"https://raw.githubusercontent.com/{REPO}/{BRANCH}"
COMPOSE_TREE_BASE = f"https://github.com/{REPO}/tree/{BRANCH}/compose"
ICON_EXTENSIONS = {".svg", ".png", ".webp"}
SVG_NS = "http://www.w3.org/2000/svg"
XLINK_NS = "http://www.w3.org/1999/xlink"
XML_NS = "http://www.w3.org/XML/1998/namespace"

DISPLAY_NAMES: dict[str, str] = {
    "bentopdf": "BentoPDF",
    "cadvisor": "cAdvisor",
    "changedetection": "ChangeDetection",
    "crowdsec": "CrowdSec",
    "draw-io": "draw.io",
    "freshrss": "FreshRSS",
    "it-tools": "IT-Tools",
    "mariadb": "MariaDB",
    "metube": "MeTube",
    "myip": "MyIP",
    "omnitools": "Omni-Tools",
    "openspeedtest": "OpenSpeedTest",
    "paperless-ngx": "Paperless-ngx",
    "peanut": "PeaNUT",
    "postgres": "PostgreSQL",
    "qbittorrent": "qBittorrent",
    "qui": "qui",
    "rustfs": "RustFS",
    "searxng": "SearXNG",
    "tika": "Apache Tika",
    "timescaledb": "TimescaleDB",
    "whoami": "whoami",
}

ICON_STACK_ALIASES: dict[str, str] = {
    "draw-io": "web-tools",
    "mariadb": "uptime-kuma",
    "omnitools": "web-tools",
    "paperless-ngx": "paperless",
    "prometheus": "prom-exporters",
    "prometheus-node-exporter": "prom-exporters",
    "redis": "paperless",
    "timescaledb": "tracearr",
    "valkey": "reactive-resume",
}


class ServiceIcon:
    __slots__ = ("filename", "stem", "name", "url", "width", "height")

    def __init__(
        self, filename: str, stem: str, name: str, url: str, width: int, height: int
    ):
        self.filename = filename
        self.stem = stem
        self.name = name
        self.url = url
        self.width = width
        self.height = height


def _is_github_api_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    return (
        parsed.scheme == "https"
        and parsed.hostname == "api.github.com"
        and parsed.port in (None, 443)
    )


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Reject non-HTTPS redirects and strip Authorization off api.github.com."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urllib.parse.urlparse(newurl)
        if parsed.scheme != "https":
            raise urllib.error.HTTPError(
                newurl,
                code,
                f"Refusing non-HTTPS redirect to {newurl!r}",
                headers,
                fp,
            )
        new_req = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new_req is not None and not _is_github_api_url(new_req.full_url):
            for hdr_map in (new_req.headers, new_req.unredirected_hdrs):
                for key in [k for k in hdr_map if k.lower() == "authorization"]:
                    del hdr_map[key]
        return new_req


_URL_OPENER = urllib.request.build_opener(_SafeRedirectHandler)


def _build_request(url: str, accept: str | None = None) -> urllib.request.Request:
    headers = {"User-Agent": "whoami-services-sync/1.0"}
    if accept:
        headers["Accept"] = accept
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and _is_github_api_url(url):
        headers["Authorization"] = f"Bearer {token}"
    return urllib.request.Request(url, headers=headers)


def _http_get_bytes(url: str, accept: str | None = None) -> bytes:
    with _URL_OPENER.open(_build_request(url, accept=accept), timeout=25) as resp:
        data: bytes = resp.read()
    return data


def parse_compose_services(yaml_text: str) -> list[str]:
    """Extract top-level service names under `services:` without external YAML deps."""
    services: list[str] = []
    in_services = False
    service_indent: str | None = None

    for raw_line in yaml_text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if not in_services:
            if raw_line.startswith("services:"):
                in_services = True
            continue

        if not raw_line[0].isspace():
            break

        match = re.match(r"^([ \t]+)([A-Za-z0-9._-]+)\s*:(?:\s|$)", raw_line)
        if not match:
            continue

        indent, key = match.group(1), match.group(2)
        if service_indent is None:
            service_indent = indent
        if indent == service_indent:
            services.append(key)

    return services


def _load_tree_from_github() -> tuple[list[str], list[str]]:
    payload = json.loads(
        _http_get_bytes(TREE_API_URL, accept="application/vnd.github+json").decode("utf-8")
    )
    compose_paths: list[str] = []
    icon_paths: list[str] = []

    for item in payload.get("tree", []):
        if item.get("type") != "blob":
            continue
        path = item["path"]
        if re.fullmatch(r"compose/[^/]+/compose\.ya?ml", path):
            compose_paths.append(path)
        elif re.fullmatch(r"assets/icons/[^/]+", path):
            suffix = pathlib.Path(path).suffix.lower()
            if suffix in ICON_EXTENSIONS:
                icon_paths.append(path)

    return sorted(compose_paths), sorted(icon_paths)


def _load_tree_from_local(source_dir: pathlib.Path) -> tuple[list[str], list[str]]:
    compose_paths = sorted(
        p.relative_to(source_dir).as_posix()
        for p in (source_dir / "compose").glob("*/compose.y*ml")
        if p.is_file()
    )
    icon_paths = sorted(
        p.relative_to(source_dir).as_posix()
        for p in (source_dir / "assets" / "icons").iterdir()
        if p.is_file() and p.suffix.lower() in ICON_EXTENSIONS
    )
    return compose_paths, icon_paths


def _read_repo_bytes(source_dir: pathlib.Path | None, rel_path: str) -> bytes:
    if source_dir is not None:
        return (source_dir / rel_path).read_bytes()
    encoded_path = "/".join(urllib.parse.quote(part) for part in rel_path.split("/"))
    return _http_get_bytes(f"{RAW_BASE_URL}/{encoded_path}")


def _display_name(stem: str) -> str:
    if stem in DISPLAY_NAMES:
        return DISPLAY_NAMES[stem]
    return " ".join(part.capitalize() for part in stem.split("-") if part)


def _resolve_stack_url(
    stem: str, stacks: set[str], service_to_stack: dict[str, str]
) -> str:
    alias = ICON_STACK_ALIASES.get(stem)
    if alias and alias in stacks:
        return f"{COMPOSE_TREE_BASE}/{alias}"
    if stem in stacks:
        return f"{COMPOSE_TREE_BASE}/{stem}"
    normalized = stem.replace("-", "_")
    for key in (stem, normalized):
        if key in service_to_stack:
            return f"{COMPOSE_TREE_BASE}/{service_to_stack[key]}"
    return COMPOSE_TREE_BASE


def _raster_dimensions(content: bytes, suffix: str) -> tuple[int, int]:
    if suffix == ".png" and len(content) >= 24 and content[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", content[16:24])
        if w > 0 and h > 0:
            return w, h
    elif suffix == ".webp" and len(content) >= 30 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        chunk = content[12:16]
        if chunk == b"VP8X" and len(content) >= 30:
            w = 1 + int.from_bytes(content[24:27], "little")
            h = 1 + int.from_bytes(content[27:30], "little")
            return w, h
        if chunk == b"VP8L" and len(content) >= 25:
            b0, b1, b2, b3 = content[21:25]
            w = 1 + (((b1 & 0x3F) << 8) | b0)
            h = 1 + (((b3 & 0x0F) << 10) | (b2 << 2) | ((b1 & 0xC0) >> 6))
            return w, h
        if chunk == b"VP8 " and len(content) >= 30:
            w, h = struct.unpack("<HH", content[26:30])
            return w & 0x3FFF, h & 0x3FFF
    return 34, 34


BLOCKED_SVG_TAGS = {
    "a",
    "animate",
    "animatecolor",
    "animatemotion",
    "animatetransform",
    "discard",
    "embed",
    "foreignobject",
    "handler",
    "iframe",
    "mpath",
    "object",
    "script",
    "set",
}
URL_BEARING_SVG_ATTRS = {
    "href",
    "src",
    "action",
    "formaction",
    "poster",
    "to",
    "from",
    "values",
}
ALLOWED_RASTER_DATA_PREFIXES = (
    "data:image/png;",
    "data:image/jpeg;",
    "data:image/webp;",
    "data:image/gif;",
    "data:img/png;",
)


def _local_name(name: str) -> str:
    return name.rsplit("}", 1)[-1].lower()


def _is_blocked_svg_tag(tag: str) -> bool:
    return ("}" in tag and not tag.startswith(f"{{{SVG_NS}}}")) or (
        _local_name(tag) in BLOCKED_SVG_TAGS
    )


FRAGMENT_REF_RE = re.compile(r"^#[A-Za-z0-9_.:-]+$")
UNSAFE_CSS_RE = re.compile(
    r"(?:javascript|vbscript|https?|file|ftp|data)\s*:"
    r"|//"
    r"|@(?:import|font-face|namespace)\b"
    r"|(?:(?:-webkit-)?image-set|expression|src)\s*\("
    r"|(?:-moz-binding|behavior)\s*:",
    flags=re.IGNORECASE,
)


def _has_unsafe_css_text(text: str) -> bool:
    if "\\" in text or "/*" in text or "*/" in text:
        return True
    if UNSAFE_CSS_RE.search(text):
        return True
    for match in re.finditer(r"\burl\s*\(([^)]*)\)?", text, flags=re.IGNORECASE):
        target = match.group(1).strip().strip("\"'").strip()
        if not FRAGMENT_REF_RE.fullmatch(target):
            return True
    return False


def _is_unsafe_style_element(element: ElementTree.Element) -> bool:
    return _local_name(element.tag) == "style" and _has_unsafe_css_text(
        "".join(element.itertext())
    )


def _is_clean_svg_attr(attr_name: str, attr_value: str) -> bool:
    if attr_name.startswith("data-"):
        return False
    if "}" in attr_name:
        if not (
            attr_name.startswith(f"{{{XLINK_NS}}}")
            or attr_name.startswith(f"{{{XML_NS}}}")
        ):
            return False
    local = _local_name(attr_name)
    if local.startswith("on"):
        return False
    if "\\" in attr_value or "/*" in attr_value or "*/" in attr_value:
        return False
    if local in URL_BEARING_SVG_ATTRS:
        val = attr_value.strip()
        val_lower = val.lower()
        return bool(FRAGMENT_REF_RE.fullmatch(val)) or val_lower.startswith(
            ALLOWED_RASTER_DATA_PREFIXES
        )
    if _has_unsafe_css_text(attr_value):
        return False
    return True


def _strip_svg_metadata(element: ElementTree.Element) -> None:
    for child in list(element):
        if _is_blocked_svg_tag(child.tag) or _is_unsafe_style_element(child):
            element.remove(child)
        else:
            _strip_svg_metadata(child)

    for attr_name, attr_value in list(element.attrib.items()):
        if not _is_clean_svg_attr(attr_name, attr_value):
            del element.attrib[attr_name]


def _sanitize_svg(content: bytes) -> bytes:
    raw_text = content.decode("utf-8", errors="ignore")
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", raw_text, flags=re.IGNORECASE):
        raise ValueError("Refusing SVG containing DOCTYPE or ENTITY declaration")
    if re.search(r"<\?(?!xml(?:\s|\?>))", raw_text, flags=re.IGNORECASE):
        raise ValueError("Refusing SVG containing XML processing instruction")

    has_extra_ns = bool(re.search(r"\bxmlns:(?!xlink\b)[A-Za-z0-9_-]+=", raw_text))
    has_unused_xlink = "xmlns:xlink=" in raw_text and "xlink:" not in raw_text.replace(
        "xmlns:xlink=", ""
    )

    root = ElementTree.fromstring(content)
    if (
        _local_name(root.tag) != "svg"
        or _is_blocked_svg_tag(root.tag)
        or _is_unsafe_style_element(root)
    ):
        raise ValueError(f"Refusing SVG with invalid root tag: {root.tag!r}")

    needs_attr_or_tag_strip = any(
        _is_blocked_svg_tag(el.tag)
        or _is_unsafe_style_element(el)
        or any(not _is_clean_svg_attr(k, v) for k, v in el.attrib.items())
        for el in root.iter()
    )
    if not (has_extra_ns or has_unused_xlink or needs_attr_or_tag_strip):
        return content

    ElementTree.register_namespace("", SVG_NS)
    ElementTree.register_namespace("xlink", XLINK_NS)
    _strip_svg_metadata(root)
    return ElementTree.tostring(root, encoding="utf-8") + b"\n"


def _mirror_icons(
    icon_paths: list[str],
    source_dir: pathlib.Path | None,
    icons_dir: pathlib.Path,
    check_only: bool,
) -> tuple[bool, dict[str, bytes]]:
    desired_bytes: dict[str, bytes] = {}
    for rel_path in icon_paths:
        path_obj = pathlib.Path(rel_path)
        raw_bytes = _read_repo_bytes(source_dir, rel_path)
        if path_obj.suffix.lower() == ".svg":
            raw_bytes = _sanitize_svg(raw_bytes)
        desired_bytes[path_obj.name] = raw_bytes

    changed = False
    existing_files = (
        {p.name: p for p in icons_dir.iterdir() if p.is_file()}
        if icons_dir.exists()
        else {}
    )

    for stale_name, stale_path in existing_files.items():
        if stale_name not in desired_bytes:
            changed = True
            if not check_only:
                stale_path.unlink()

    if not check_only:
        icons_dir.mkdir(parents=True, exist_ok=True)

    for filename, content in desired_bytes.items():
        target_file = icons_dir / filename
        current = target_file.read_bytes() if target_file.exists() else None
        if current != content:
            changed = True
            if not check_only:
                target_file.write_bytes(content)

    return changed, desired_bytes


def _render_group(icons: list[ServiceIcon], duplicate: bool = False) -> str:
    group_attrs = (
        'class="marquee-group" aria-hidden="true"'
        if duplicate
        else 'class="marquee-group"'
    )
    lines = [f"              <div {group_attrs}>"]
    for icon in icons:
        href = html.escape(icon.url, quote=True)
        src = html.escape(f"assets/icons/205hlab/{icon.filename}", quote=True)
        label = html.escape(icon.name, quote=False)
        alt_attr = "" if duplicate else html.escape(icon.name, quote=True)
        tab_attr = ' tabindex="-1"' if duplicate else ""
        lines.extend(
            [
                f'                <a href="{href}" target="_blank" rel="noopener noreferrer" class="service-tile"{tab_attr}>',
                f'                  <img src="{src}" alt="{alt_attr}" width="{icon.width}" height="{icon.height}" decoding="async" class="service-icon">',
                f'                  <span class="service-name">{label}</span>',
                "                </a>",
            ]
        )
    lines.append("              </div>")
    return "\n".join(lines)


def _render_marquee(icons: list[ServiceIcon]) -> str:
    mid = (len(icons) + 1) // 2
    rows = [
        ("marquee-row-left", icons[:mid]),
        ("marquee-row-right", icons[mid:] or icons[:mid]),
    ]
    parts: list[str] = []
    for row_class, row_icons in rows:
        parts.extend(
            [
                f'            <div class="marquee-row {row_class}">',
                '              <div class="marquee-track">',
                _render_group(row_icons, duplicate=False),
                _render_group(row_icons, duplicate=True),
                "              </div>",
                "            </div>",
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
    compose_count: int,
    container_count: int,
    icons: list[ServiceIcon],
    check_only: bool = False,
) -> bool:
    original = target_path.read_text(encoding="utf-8")
    updated = original

    updated = _replace_once(
        updated,
        r'(<span class="selfhost-stats" data-sync="selfhost-stats">)[^<]*(</span>)',
        rf"\g<1>{compose_count} Compose &middot; {container_count} Containers\g<2>",
        "selfhost-stats",
    )
    updated = _replace_once(
        updated,
        r'(<figure class="selfhost-marquee" data-sync="selfhost-marquee">).*?(</figure>)',
        lambda m: f"{m.group(1)}\n{_render_marquee(icons)}\n          {m.group(2)}",
        "selfhost-marquee",
    )

    changed = updated != original
    if changed and not check_only:
        target_path.write_text(updated, encoding="utf-8")
    return changed


def sync_journey_html(
    target_path: pathlib.Path,
    compose_count: int,
    check_only: bool = False,
) -> bool:
    original = target_path.read_text(encoding="utf-8")
    updated = _replace_once(
        original,
        r'(<span data-sync="compose-count">)[^<]*(</span>)',
        rf"\g<1>{compose_count}\g<2>",
        "compose-count",
    )

    changed = updated != original
    if changed and not check_only:
        target_path.write_text(updated, encoding="utf-8")
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-dir",
        type=pathlib.Path,
        default=None,
        help="Optional local 205hlab checkout directory instead of GitHub API fetch",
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
        "--icons-dir",
        type=pathlib.Path,
        default=pathlib.Path("site/assets/icons/205hlab"),
        help="Target directory for mirrored service icons",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Exit non-zero if icons or site/projects.html would change without writing",
    )
    args = parser.parse_args()

    if args.source_dir is not None:
        compose_paths, icon_paths = _load_tree_from_local(args.source_dir)
    else:
        compose_paths, icon_paths = _load_tree_from_github()

    if not compose_paths:
        raise ValueError("No compose files discovered in 205hlab")
    if not icon_paths:
        raise ValueError("No service icons discovered in 205hlab/assets/icons")

    stacks: set[str] = set()
    service_to_stack: dict[str, str] = {}
    container_count = 0

    for rel_path in compose_paths:
        stack_name = pathlib.Path(rel_path).parent.name
        stacks.add(stack_name)
        yaml_text = _read_repo_bytes(args.source_dir, rel_path).decode("utf-8")
        services = parse_compose_services(yaml_text)
        container_count += len(services)
        for svc in services:
            service_to_stack.setdefault(svc, stack_name)

    icons_changed, icon_bytes = _mirror_icons(
        icon_paths, args.source_dir, args.icons_dir, check_only=args.check
    )

    icons: list[ServiceIcon] = []
    for p in sorted(icon_paths, key=lambda item: pathlib.Path(item).stem.lower()):
        path_obj = pathlib.Path(p)
        width, height = _raster_dimensions(
            icon_bytes[path_obj.name], path_obj.suffix.lower()
        )
        icons.append(
            ServiceIcon(
                filename=path_obj.name,
                stem=path_obj.stem,
                name=_display_name(path_obj.stem),
                url=_resolve_stack_url(path_obj.stem, stacks, service_to_stack),
                width=width,
                height=height,
            )
        )

    html_changed = sync_projects_html(
        args.target, len(compose_paths), container_count, icons, check_only=args.check
    )
    journey_changed = (
        sync_journey_html(args.journey_target, len(compose_paths), check_only=args.check)
        if args.journey_target.exists()
        else False
    )
    changed = icons_changed or html_changed or journey_changed

    if args.check and changed:
        print(
            f"DRIFT: self-host panel out of sync ({len(compose_paths)} Compose, {container_count} Containers, {len(icons)} icons)",
            file=sys.stderr,
        )
        return 1

    status = "Updated" if changed else "Already up to date"
    print(
        f"{status}: {len(compose_paths)} Compose, {container_count} Containers, {len(icons)} icons"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
