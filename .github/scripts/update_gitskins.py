"""Refresh both profile themes. Run from anywhere with Python 3 and curl."""
import json
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
OUTPUT = HERE.parents[1] / "assets/profile"
PALETTE = json.loads((HERE / "gitskins-palette.json").read_text())
AVATAR = "https://avatars.githubusercontent.com/u/127970190?u=f1bda991f3513504fefd1e5a355809209cfe8ec9&v=4"
SECTIONS = {
    "hero": ("hero", {"avatar": AVATAR}),
    "about": ("about", {}),
    "stack": ("stack", {}),
    "stats": ("stats", {}),
    "streak": ("streak", {}),
    "projects": ("title", {}),
    "python": ("repo", {"i": 0, "r": "python"}),
    "irusvn": ("repo", {"i": 1, "r": "IrusVN"}),
    "portfolio": ("repo", {"i": 2, "r": "Irus-Portfolio-Pages"}),
    "hoangmailaptrinh": ("repo", {"i": 3, "r": "HoangMaiLapTrinh.github.io"}),
    "github": ("link", {"title": "GitHub"}),
    "website": ("link", {"title": "Website"}),
    "push": ("push", {}),
}
SVG = "{http://www.w3.org/2000/svg}"
TAGS = {SVG + name for name in ("svg", "style", "g", "path", "rect", "text")}
# Match paint declarations only, never user text, geometry, or embedded fonts.
PAINT = re.compile(r'\b(?:fill|stroke)(?:="|:)#[0-9a-fA-F]{6}\b')


def fetch(url):
    return subprocess.check_output([
        "curl", "--fail", "--silent", "--show-error", "--retry", "2",
        "--max-time", "30", "--max-filesize", "2097152", url,
    ], encoding="utf-8")


def recolor(source, section, mode):
    if re.search(r"<!DOCTYPE|<\?|@import|url\((?!data:font/)", source, re.I):
        raise ValueError("Unexpected SVG dependency")
    root = ET.fromstring(source)
    if root.tag != SVG + "svg" or not root.get("viewBox") or "@keyframes" not in source:
        raise ValueError("Missing animated SVG")
    if root.find(SVG + "rect") is None or root.find(SVG + "rect").get("fill") != {
        "dark": "#0d0506", "light": "#fdf3ef"
    }[mode]:
        raise ValueError("Unexpected theme or background")
    for node in root.iter():
        if node.tag not in TAGS or any(k.lower().startswith("on") or k.endswith("href") for k in node.attrib):
            raise ValueError("Unexpected SVG element or attribute")

    # Stack tiles contain background, logo (path or initials), then caption.
    # Protect by position even when a brand uses a color in the theme palette.
    icons = set()
    if section == "stack":
        for tile in root.findall(SVG + "g"):
            if len(tile) < 3 or tile[0].tag != SVG + "rect" or tile[-1].tag != SVG + "text":
                raise ValueError("Unrecognized Stack layout")
            for icon in tile[1:-1]:
                icons.update(icon.iter())
    elif section in ("repo", "link"):
        icons.update(root.iter(SVG + "path"))
    if section in ("stack", "repo", "link") and not icons:
        raise ValueError("Missing icons")

    def blue(match):
        value = match[0]
        color = value[-7:].lower()
        if color not in PALETTE:
            raise ValueError(f"Unmapped theme color {color}")
        return value[:-7] + PALETTE[color]

    # Keep the original formatting and all keyframe timing byte-for-byte.
    nodes = iter(root.iter())
    def paint_tag(match):
        node = next(nodes)
        if node.tag != SVG + match[1]:
            raise ValueError("Unexpected SVG structure")
        return match[0] if node in icons else PAINT.sub(blue, match[0])

    result = re.sub(r'<(\w+)\b[^>]*>', paint_tag, source)
    result = re.sub(r"<style>.*?</style>", lambda m: PAINT.sub(blue, m[0]), result, flags=re.S)
    if next(nodes, None) is not None:
        raise ValueError("Incomplete SVG")
    ET.fromstring(result)
    return result


def join_hero(source):
    """Extend the portrait background and place the ticker inside the same SVG."""
    root = ET.fromstring(source)
    background = root.find(SVG + "rect")
    _, _, width, height = map(float, root.attrib["viewBox"].split())
    ticker = (OUTPUT.parent / "skills-ticker.svg").read_text(encoding="utf-8").strip()
    strip = ET.fromstring(ticker)
    if float(strip.get("width")) != width or background is None:
        raise ValueError("Unexpected hero or ticker layout")
    total = height + float(strip.get("height"))
    opening, body = source.split(">", 1)
    opening = re.sub(r'height="[^"]+"', f'height="{total:g}"', opening)
    opening = re.sub(r'viewBox="[^"]+"', f'viewBox="0 0 {width:g} {total:g}"', opening)
    body = re.sub(r'(<rect\b[^>]*? height=")[^"]+"',
                  lambda m: m[1] + f'{total-1:g}"', body, count=1)
    ticker = ticker.replace("<svg ", f'<svg y="{height:g}" ', 1)
    return opening + ">" + body.rsplit("</svg>", 1)[0] + ticker + "</svg>"


def add_border(source, mode):
    """Overlay one clockwise highlight. All dash lengths use a 1000-unit perimeter."""
    root = ET.fromstring(source)
    _, _, width, height = map(float, root.attrib["viewBox"].split())
    shape = f'rect x="1.5" y="1.5" width="{width-3:g}" height="{height-3:g}" rx="13"'
    thickness = 2.5

    base, trail, glow, head = {
        "dark": ("#183e69", "#195db4", "#2684ff", "#83ceff"),
        "light": ("#bdd9fc", "#81baff", "#3896ff", "#095eca"),
    }[mode]
    seconds = max(4, (width + height) / 155)
    layers = [f'<{shape} stroke="{base}"/>']
    # Each dash ends at the same point, with shorter layers forming the bright tip.
    for length, color in [(190, trail), (115, glow), (45, head)]:
        layers.append(
            f'<{shape} pathLength="1000" stroke="{color}" '
            f'stroke-dasharray="0 {1000-length} {length} 0"/>'
        )
    overlay = f"""
<style>
@keyframes borderLap {{ from {{stroke-dashoffset:0}} to {{stroke-dashoffset:-1000}} }}
#profile-border [stroke-dasharray] {{animation:borderLap {seconds:.2f}s linear infinite}}
@media (prefers-reduced-motion:reduce) {{#profile-border [stroke-dasharray] {{animation:none}}}}
</style>
<g id="profile-border" fill="none" stroke-width="{thickness}" pointer-events="none">
{chr(10).join(layers)}
</g>
"""
    # The hero contains a nested SVG. Only frame the outermost canvas.
    return source.rsplit("</svg>", 1)[0] + overlay + "</svg>\n"


def profile_typography(stack):
    """Reuse the embedded font and text rules from the matching Stack image."""
    css = ET.fromstring(stack).findtext(SVG + "style", "")
    typography = re.search(r"@font-face\{[^{}]*data:font/woff2;base64,[^{}]*\}\s*text\{[^{}]+\}", css)
    if not typography:
        raise ValueError("Missing GitSkins typography")
    return typography[0]


def status_panel(mode, now, latest, stack):
    """Show repository activity at sync time, not an online presence claim."""
    bg, fg, muted, blue, green = (
        ("#060c16", "#eff6ff", "#9fb7d6", "#56a9ff", "#34d399") if mode == "dark"
        else ("#f3f8ff", "#0d1b32", "#405573", "#1468dc", "#00855c"))
    active = latest is not None and 0 <= now.timestamp() - latest < 86400
    state = "ACTIVE" if active else "QUIET"
    dot = green if active else muted
    stamp = now.astimezone(timezone(timedelta(hours=7))).strftime("%d %b %H:%M")
    signal = "".join(
        f'<rect x="{799+i*7}" y="{47-i*5}" width="5" height="{6+i*5}" rx="1" '
        f'class="bar" style="animation-delay:{i*.18}s"/>' for i in range(4))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="860" height="78" viewBox="0 0 860 78"
 role="img" aria-label="Irus commits here in the last 24 hours: {state}. Synced {stamp} ICT. Ho Chi Minh City. Building Dot Editor.">
<style>
{profile_typography(stack)}
@keyframes pulse{{50%{{opacity:.15}}}}
@media (prefers-reduced-motion:no-preference){{
  .ring,.bar{{animation:pulse 1.8s ease-in-out infinite}}
}}
</style>
<rect width="860" height="78" rx="14" fill="{bg}"/>
<path d="M193 18v42M395 18v42M642 18v42" stroke="{blue}" opacity=".35"/>
<circle cx="32" cy="39" r="11" fill="{dot}" opacity=".32" class="{'ring' if active else 'idle'}"/>
<circle cx="32" cy="39" r="5.5" fill="{dot}"/>
<g fill="none" stroke="{blue}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
 <circle cx="222" cy="39" r="11"/><path d="M222 32v7l5 3"/>
 <path d="M434 36q0 7-10 16-10-9-10-16a10 10 0 1 1 20 0Z"/><circle cx="424" cy="36" r="3.2"/>
 <path d="M675 27l-13 15h9l-3 10 14-16h-10Z" fill="{blue}"/>
</g>
<g fill="{muted}" font-size="14">
 <text x="54" y="30">COMMITS · 24H</text><text x="245" y="30">SYNCED · ICT</text>
 <text x="447" y="30">LOCATION</text><text x="695" y="30">BUILDING</text>
</g>
<g font-size="18" stroke="currentColor" stroke-width=".85" color="{fg}" fill="{fg}">
 <text x="54" y="55" stroke="{dot}" fill="{dot}">{state}</text><text x="245" y="55">{stamp}</text>
 <text x="447" y="55">Ho Chi Minh City</text><text x="695" y="55" font-size="16">Dot Editor</text>
</g>
<g fill="{blue}">{signal}</g>
</svg>"""


def status_images(now, output, pending):
    timestamp = subprocess.check_output(
        ["git", "log", "-1", "--author=^Irus <", "--format=%at"],
        cwd=HERE, text=True).strip()
    latest = int(timestamp) if timestamp else None
    for mode in ("dark", "light"):
        stack = pending[output / f"stack-{mode}.svg"]
        yield f"status-{mode}.svg", add_border(status_panel(mode, now, latest, stack), mode)


def refresh(output=OUTPUT, download=fetch):
    version = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H")
    pending = {}
    for name, (section, params) in SECTIONS.items():
        for mode in ("dark", "light"):
            query = urlencode(dict(username="irusvn", **params, mode=mode, v=version))
            url = f"https://www.gitskins.com/api/section/sq-{section}?{query}"
            path = output / f"{name}-{mode}.svg"
            print(f"Checking {path.name}", flush=True)
            source = download(url)
            image = recolor(source, section, mode)
            if section == "hero":
                image = join_hero(image)
            pending[path] = add_border(image, mode)

    for filename, image in status_images(datetime.now(timezone.utc), output, pending):
        pending[output / filename] = image

    # A failed request or a changed GitSkins schema leaves every old file intact.
    output.mkdir(parents=True, exist_ok=True)
    for path, svg in pending.items():
        if not path.exists() or path.read_text(encoding="utf-8") != svg:
            path.write_text(svg, encoding="utf-8")


if __name__ == "__main__":
    refresh()
