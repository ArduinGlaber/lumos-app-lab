#!/usr/bin/env python3
"""Lumos design tokens and deterministic app identity (Phase 6A).

One contract ``design`` section resolves to tokens shared by every
generator (WebView starter, CRUD web, Android domain, Flutter) so an app
keeps one identity across stacks. Missing design derives deterministically
from the project id/name; existing contracts keep working unchanged.

Icons are rendered with the standard library only: an SVG plus PNGs drawn
pixel by pixel (solid/gradient background, motif shape, bitmap initials).
No image dependency, no network, byte-stable for the same contract.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import struct
import zlib
import zipfile
from pathlib import Path
from typing import Any

HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
# Deterministic seed palette for contracts without design.
_SEEDS = ["#4f46e5", "#0f766e", "#b45309", "#be185d", "#0369a1",
          "#15803d", "#7c3aed", "#c2410c"]
_STYLES = ("material", "minimal", "bold")
_MOTIFS = ("initials", "diamond", "circle", "bars")


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#" + "".join(f"{max(0, min(255, c)):02x}" for c in rgb)


def _mix(a: str, b: str, ratio: float) -> str:
    ra, rb = _hex_to_rgb(a), _hex_to_rgb(b)
    return _rgb_to_hex(tuple(round(x + (y - x) * ratio) for x, y in zip(ra, rb)))  # type: ignore[arg-type]


def _luminance(value: str) -> float:
    def channel(c: int) -> float:
        s = c / 255
        return s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = _hex_to_rgb(value)
    return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b)


def contrast_ratio(a: str, b: str) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _on_color(background: str) -> str:
    return "#ffffff" if contrast_ratio("#ffffff", background) >= contrast_ratio("#111827", background) else "#111827"


def _initials(name: str) -> str:
    words = [w for w in re.split(r"[^A-Za-z0-9]+", name) if w]
    letters = "".join(w[0] for w in words[:2]).upper()
    return letters or "L"


def resolve_design(project: dict[str, Any]) -> dict[str, Any]:
    """Resolve contract design (optional) into complete deterministic tokens."""
    meta = project.get("project", {})
    raw = project.get("design") or {}
    palette_in = raw.get("palette") or {}
    icon_in = raw.get("icon") or {}
    digest = hashlib.sha256(str(meta.get("id", "lumos")).encode()).digest()
    seed = palette_in.get("seed") or palette_in.get("primary") or _SEEDS[digest[0] % len(_SEEDS)]
    if not HEX.match(seed):
        raise ValueError(f"design palette seed must be #rrggbb, got {seed!r}")
    seed = seed.lower()
    mode = raw.get("color_mode", "system")
    dark = mode == "dark"
    primary = (palette_in.get("primary") or seed).lower()
    background = (palette_in.get("background")
                  or (_mix(seed, "#0b1020", 0.88) if dark else _mix(seed, "#ffffff", 0.94))).lower()
    surface = _mix(background, "#000000" if dark else "#ffffff", 0.45 if dark else 0.7)
    if dark:
        surface = _mix(seed, "#141a2e", 0.82)
    on_background = _on_color(background)
    if contrast_ratio(on_background, background) < 4.5:  # pragma: no cover
        on_background = "#ffffff" if dark else "#111827"
    display_name = raw.get("display_name") or meta.get("name") or "Lumos App"
    motif = icon_in.get("motif", "initials")
    if motif not in _MOTIFS:
        raise ValueError(f"design icon motif must be one of {_MOTIFS}")
    style = raw.get("style", "material")
    if style not in _STYLES:
        raise ValueError(f"design style must be one of {_STYLES}")
    return {
        "display_name": display_name,
        "tagline": raw.get("tagline") or meta.get("description") or "",
        "style": style,
        "color_mode": mode,
        "density": raw.get("density", "comfortable"),
        "navigation": raw.get("navigation", "chips"),
        "palette": {
            "seed": seed,
            "primary": primary,
            "on_primary": _on_color(primary),
            "background": background,
            "surface": surface,
            "on_background": on_background,
            "muted": _mix(on_background, background, 0.35),
            "border": _mix(on_background, background, 0.78),
            "danger": "#b91c1c" if not dark else "#f87171",
            "error": "#b91c1c" if not dark else "#fca5a5",
        },
        "radius_px": 16 if style == "material" else 10 if style == "minimal" else 20,
        "touch_target_px": 48,
        "icon": {
            "motif": motif,
            "initials": (icon_in.get("initials") or _initials(display_name))[:3].upper(),
            "foreground": (icon_in.get("foreground") or _on_color(primary)).lower(),
            "background": (icon_in.get("background") or primary).lower(),
        },
    }


def css_tokens(tokens: dict[str, Any]) -> str:
    p = tokens["palette"]
    pad = "12px" if tokens["density"] == "compact" else "16px"
    return (
        ":root{"
        f"--lumos-primary:{p['primary']};--lumos-on-primary:{p['on_primary']};"
        f"--lumos-bg:{p['background']};--lumos-surface:{p['surface']};"
        f"--lumos-text:{p['on_background']};--lumos-muted:{p['muted']};"
        f"--lumos-border:{p['border']};--lumos-danger:{p['danger']};"
        f"--lumos-error:{p['error']};--lumos-radius:{tokens['radius_px']}px;"
        f"--lumos-touch:{tokens['touch_target_px']}px;--lumos-pad:{pad};"
        "color-scheme:" + ("dark" if tokens["color_mode"] == "dark" else "light dark") + "}\n"
    )


# --- deterministic icon rendering (stdlib PNG) -------------------------------

_FONT = {  # 5x7 bitmap, rows top->bottom, '#' = ink
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", ".#.#.", "..#..", "..#..", "..#..", ".#.#.", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": [".###.", "#....", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "....#", ".###."],
    " ": ["....."] * 7,
}


def _png(width: int, height: int, rows: list[bytes]) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))
    raw = b"".join(b"\x00" + row for row in rows)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def render_icon_png(tokens: dict[str, Any], size: int, *, foreground_only: bool = False) -> bytes:
    """Render the identity icon. Adaptive foreground = transparent canvas,
    motif kept inside the central safe zone."""
    icon = tokens["icon"]
    bg = _hex_to_rgb(icon["background"])
    bg_dark = _hex_to_rgb(_mix(icon["background"], "#000000", 0.35))
    fg = _hex_to_rgb(icon["foreground"])
    initials = icon["initials"] or "L"
    # Bitmap text geometry, centered, inside safe zone for adaptive icons.
    scale = max(1, int(size * (0.34 if foreground_only else 0.42) / 7))
    text_w = scale * (6 * len(initials) - 1)
    text_h = scale * 7
    tx, ty = (size - text_w) // 2, (size - text_h) // 2
    rows: list[bytes] = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            if foreground_only:
                r, g, b, a = 0, 0, 0, 0
            else:
                t = (x + y) / max(1, 2 * size - 2)
                r = round(bg[0] + (bg_dark[0] - bg[0]) * t)
                g = round(bg[1] + (bg_dark[1] - bg[1]) * t)
                b = round(bg[2] + (bg_dark[2] - bg[2]) * t)
                a = 255
            ink = False
            motif = icon["motif"]
            cx = cy = size / 2
            if motif == "circle":
                dist = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5
                ink = abs(dist - size * 0.30) < size * 0.045
            elif motif == "diamond":
                ink = abs(abs(x - cx) + abs(y - cy) - size * 0.34) < size * 0.05
            elif motif == "bars":
                ink = (size * 0.28 < y < size * 0.72
                       and int((x / size) * 5) % 2 == 0
                       and size * 0.24 < x < size * 0.76)
            if motif == "initials" or not ink:
                col, row_i = (x - tx) // scale, (y - ty) // scale
                if 0 <= row_i < 7 and 0 <= col < 6 * len(initials) - 1:
                    glyph = _FONT.get(initials[col // 6], _FONT[" "])
                    if col % 6 < 5 and glyph[row_i][col % 6] == "#":
                        ink = True
            if ink:
                r, g, b, a = fg[0], fg[1], fg[2], 255
            row += bytes((r, g, b, a))
        rows.append(bytes(row))
    return _png(size, size, rows)


def icon_svg(tokens: dict[str, Any]) -> str:
    icon = tokens["icon"]
    label = html.escape(icon["initials"])
    shape = {
        "circle": f'<circle cx="256" cy="256" r="150" fill="none" stroke="{icon["foreground"]}" stroke-width="44"/>',
        "diamond": f'<rect x="146" y="146" width="220" height="220" transform="rotate(45 256 256)" fill="none" stroke="{icon["foreground"]}" stroke-width="40"/>',
        "bars": "".join(
            f'<rect x="{120 + i * 76}" y="140" width="44" height="232" rx="22" fill="{icon["foreground"]}"/>'
            for i in range(3)),
    }.get(icon["motif"], "")
    text = (f'<text x="256" y="300" font-family="system-ui,sans-serif" font-size="190" '
            f'font-weight="700" text-anchor="middle" fill="{icon["foreground"]}">{label}</text>'
            if icon["motif"] == "initials" else "")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">'
        f'<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{icon["background"]}"/>'
        f'<stop offset="1" stop-color="{_mix(icon["background"], "#000000", 0.35)}"/>'
        f'</linearGradient></defs><rect width="512" height="512" rx="96" fill="url(#g)"/>'
        f"{shape}{text}</svg>\n"
    )


def write_icon_assets(tokens: dict[str, Any], directory: Path) -> list[str]:
    directory.mkdir(parents=True, exist_ok=True)
    files = {
        "icon.svg": icon_svg(tokens).encode(),
        "icon-512.png": render_icon_png(tokens, 512),
        "icon-192.png": render_icon_png(tokens, 192),
        "favicon.png": render_icon_png(tokens, 64),
    }
    for name, data in files.items():
        (directory / name).write_bytes(data)
    return sorted(files)


_DENSITIES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}


def write_android_icon_resources(tokens: dict[str, Any], res_dir: Path) -> list[str]:
    """Adaptive icon (API 26+) + legacy mipmaps + round variant."""
    written: list[str] = []
    anydpi = res_dir / "mipmap-anydpi-v26"
    anydpi.mkdir(parents=True, exist_ok=True)
    adaptive = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@color/ic_launcher_background" />\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_foreground" />\n'
        "</adaptive-icon>\n"
    )
    for name in ("ic_launcher.xml", "ic_launcher_round.xml"):
        (anydpi / name).write_text(adaptive, encoding="utf-8")
        written.append(f"mipmap-anydpi-v26/{name}")
    values = res_dir / "values"
    values.mkdir(parents=True, exist_ok=True)
    (values / "ic_launcher_background.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
        f'    <color name="ic_launcher_background">{tokens["icon"]["background"]}</color>\n'
        "</resources>\n", encoding="utf-8")
    written.append("values/ic_launcher_background.xml")
    for density, size in _DENSITIES.items():
        folder = res_dir / f"mipmap-{density}"
        folder.mkdir(parents=True, exist_ok=True)
        legacy = render_icon_png(tokens, size)
        foreground = render_icon_png(tokens, size * 9 // 4, foreground_only=True)
        for name, data in (("ic_launcher.png", legacy),
                           ("ic_launcher_round.png", legacy),
                           ("ic_launcher_foreground.png", foreground)):
            (folder / name).write_bytes(data)
            written.append(f"mipmap-{density}/{name}")
    return sorted(written)


def write_identity(tokens: dict[str, Any], output_dir: Path) -> None:
    (output_dir / "identity.json").write_text(
        json.dumps(tokens, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def web_manifest(tokens: dict[str, Any], icon_prefix: str = "icons/") -> str:
    return json.dumps({
        "name": tokens["display_name"],
        "short_name": tokens["display_name"][:24],
        "description": tokens["tagline"],
        "display": "standalone",
        "background_color": tokens["palette"]["background"],
        "theme_color": tokens["palette"]["primary"],
        "icons": [
            {"src": f"{icon_prefix}icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": f"{icon_prefix}icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }, indent=2, ensure_ascii=False) + "\n"


def check_apk_icon(apk: Path) -> list[str]:
    """Scriptable visual-identity evidence: launcher icon resources in APK."""
    with zipfile.ZipFile(apk) as archive:
        names = archive.namelist()
    found = [n for n in names if "ic_launcher" in n]
    if not found:
        # Release APKs shrink resource file names; the launcher icon then
        # only survives as a name inside resources.arsc.
        with zipfile.ZipFile(apk) as archive:
            arsc = archive.read("resources.arsc") if "resources.arsc" in names else b""
        if b"ic_launcher" in arsc or "ic_launcher".encode("utf-16-le") in arsc:
            found = ["resources.arsc:ic_launcher"]
    if not found:
        raise SystemExit(f"No ic_launcher icon resources in {apk}")
    return found


def apply_flutter_identity(overlay: Path, app: Path) -> list[str]:
    """Apply generated identity over a flutter-create scaffold."""
    import shutil
    tokens = json.loads((overlay / "identity.json").read_text(encoding="utf-8"))
    done: list[str] = []
    src_res, dst_res = overlay / "android" / "res", app / "android/app/src/main/res"
    if src_res.exists():
        shutil.copytree(src_res, dst_res, dirs_exist_ok=True)
        done.append("android-res")
    manifest = app / "android/app/src/main/AndroidManifest.xml"
    if manifest.exists():
        text = manifest.read_text(encoding="utf-8")
        label = html.escape(tokens["display_name"], quote=True)
        text = re.sub(r'android:label="[^"]*"', f'android:label="{label}"', text)
        if "android:icon" not in text:
            text = text.replace("<application",
                                '<application android:icon="@mipmap/ic_launcher" '
                                'android:roundIcon="@mipmap/ic_launcher_round"', 1)
        manifest.write_text(text, encoding="utf-8")
        done.append("android-manifest")
    web_src, web_dst = overlay / "web", app / "web"
    if web_src.exists() and web_dst.exists():
        for name in ("favicon.png", "manifest.json"):
            if (web_src / name).exists():
                shutil.copyfile(web_src / name, web_dst / name)
        icons_dst = web_dst / "icons"
        icons_dst.mkdir(exist_ok=True)
        for icon in (web_src / "icons").glob("*.png"):
            shutil.copyfile(icon, icons_dst / icon.name)
        index = web_dst / "index.html"
        if index.exists():
            text = index.read_text(encoding="utf-8")
            text = re.sub(r"<title>.*?</title>",
                          f"<title>{html.escape(tokens['display_name'])}</title>",
                          text, flags=re.S)
            text = text.replace("favicon.png", "favicon.png")
            index.write_text(text, encoding="utf-8")
        done.append("web-icons")
    return done


def apply_android_identity(generated: Path, app: Path) -> list[str]:
    """Copy generated icon resources over the Android template and set label."""
    import shutil
    done: list[str] = []
    src = generated / "android" / "res"
    dst = app / "app/src/main/res"
    if src.exists():
        shutil.copytree(src, dst, dirs_exist_ok=True)
        done.append("android-res")
    identity = generated / "identity.json"
    manifest = app / "app/src/main/AndroidManifest.xml"
    if identity.exists() and manifest.exists():
        tokens = json.loads(identity.read_text(encoding="utf-8"))
        text = manifest.read_text(encoding="utf-8")
        label = html.escape(tokens["display_name"], quote=True)
        text = re.sub(r'android:label="[^"]*"', f'android:label="{label}"', text)
        manifest.write_text(text, encoding="utf-8")
        done.append("android-label")
    return done


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check-apk-icon")
    check.add_argument("apk", type=Path)
    android_cmd = sub.add_parser("apply-android")
    android_cmd.add_argument("generated", type=Path)
    android_cmd.add_argument("app", type=Path)
    apply_cmd = sub.add_parser("apply-flutter")
    apply_cmd.add_argument("overlay", type=Path)
    apply_cmd.add_argument("app", type=Path)
    args = parser.parse_args()
    if args.command == "check-apk-icon":
        print("\n".join(check_apk_icon(args.apk)))
    elif args.command == "apply-android":
        print(", ".join(apply_android_identity(args.generated, args.app)))
    else:
        print(", ".join(apply_flutter_identity(args.overlay, args.app)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
