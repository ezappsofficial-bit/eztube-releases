#!/usr/bin/env python3
"""
Automatic screenshot and site image optimizer for EZTube Pages.

Converts and resizes screenshots and UI assets into high-clarity WebP variants
(quality 84%, method 6) sized to match their actual container & lightbox dimensions,
preserving crisp text, borders, and icons while minimizing payload size.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets" / "optimized"
DEFAULT_QUALITY = 84
WEBP_METHOD = 6

# Responsive target widths: 480w for grid cards (max 240px @ 2x) and 720w for hero/lightbox
SCREENSHOT_WIDTHS = (480, 720)
SCREENSHOT_PATTERNS = (
    re.compile(r"^apkpure_screen_\d+\.(png|jpe?g)$", re.IGNORECASE),
    re.compile(r"^screenshot_\d+\.(png|jpe?g)$", re.IGNORECASE),
)

# Static single-output site assets: (source_name, output_name, target_width, quality, preserve_alpha)
SINGLE_ASSETS = (
    ("logo.png", "logo-128.webp", 128, 90, True),
    ("feature_graphic_1024x500.jpg", "feature_graphic_1024x500.webp", 1024, DEFAULT_QUALITY, False),
    ("screen_1.jpg", "step3_screen.webp", 360, DEFAULT_QUALITY, False),
)


def human_kb(size_bytes: int) -> str:
    return f"{size_bytes / 1024:.1f} KB"


def needs_rebuild(src: Path, dst: Path, force: bool) -> bool:
    if force or not dst.exists():
        return True
    return src.stat().st_mtime > dst.stat().st_mtime


def resize_and_save_webp(
    src: Path,
    dst: Path,
    target_width: int | None,
    quality: int,
    preserve_alpha: bool = False,
) -> tuple[tuple[int, int], tuple[int, int]]:
    with Image.open(src) as raw:
        im = ImageOps.exif_transpose(raw)
        orig_size = im.size

        if preserve_alpha and im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
        else:
            im = im.convert("RGB")

        if target_width is not None and im.width > target_width:
            ratio = target_width / im.width
            target_height = max(1, round(im.height * ratio))
            im = im.resize((target_width, target_height), Image.Resampling.LANCZOS)

        dst.parent.mkdir(parents=True, exist_ok=True)
        im.save(dst, "WEBP", quality=quality, method=WEBP_METHOD)
        return orig_size, im.size


def find_source_screenshots() -> list[Path]:
    sources: list[Path] = []
    for directory in (ROOT, ROOT / "assets" / "raw"):
        if not directory.exists():
            continue
        for entry in sorted(directory.iterdir()):
            if entry.is_file() and any(p.match(entry.name) for p in SCREENSHOT_PATTERNS):
                sources.append(entry)
    return sources


def process_asset(
    src: Path,
    dst: Path,
    target_width: int | None,
    quality: int,
    preserve_alpha: bool,
    force: bool,
    check_only: bool,
) -> tuple[dict | None, bool]:
    """Optimize or check a single image output. Returns (report_row, is_stale)."""
    if check_only:
        stale = needs_rebuild(src, dst, force=False)
        if stale:
            print(f"[STALE] {dst.relative_to(ROOT)} needs update from {src.name}")
        return None, stale

    if needs_rebuild(src, dst, force):
        orig_dim, new_dim = resize_and_save_webp(src, dst, target_width, quality, preserve_alpha)
        action = "Optimized"
    else:
        with Image.open(src) as s_im, Image.open(dst) as d_im:
            orig_dim, new_dim = s_im.size, d_im.size
        action = "Up-to-date"

    orig_bytes = src.stat().st_size
    new_bytes = dst.stat().st_size
    saved_pct = 100.0 * (1.0 - new_bytes / orig_bytes) if orig_bytes else 0.0
    row = {
        "src": src.name,
        "dst": str(dst.relative_to(ROOT)).replace("\\", "/"),
        "orig_dim": f"{orig_dim[0]}x{orig_dim[1]}",
        "new_dim": f"{new_dim[0]}x{new_dim[1]}",
        "orig_bytes": orig_bytes,
        "new_bytes": new_bytes,
        "saved_pct": saved_pct,
        "action": action,
    }
    return row, False


def optimize_all(quality: int = DEFAULT_QUALITY, force: bool = False, check_only: bool = False) -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    results: list[dict] = []
    stale_count = 0

    for src in find_source_screenshots():
        for width in SCREENSHOT_WIDTHS:
            dst = OUT_DIR / f"{src.stem}-{width}w.webp"
            row, stale = process_asset(src, dst, width, quality, False, force, check_only)
            if stale:
                stale_count += 1
            if row:
                results.append(row)

    for src_name, dst_name, width, asset_quality, preserve_alpha in SINGLE_ASSETS:
        src = ROOT / src_name
        if not src.exists():
            continue
        dst = OUT_DIR / dst_name
        eff_quality = asset_quality if quality == DEFAULT_QUALITY else quality
        row, stale = process_asset(src, dst, width, eff_quality, preserve_alpha, force, check_only)
        if stale:
            stale_count += 1
        if row:
            results.append(row)

    if check_only:
        if stale_count > 0:
            print(f"\nFound {stale_count} stale optimized asset(s). Run: python scripts/optimize_images.py")
            return 1
        print("All optimized assets are up to date.")
        return 0

    print("\n=== EZTube Image Optimization Report ===")
    print(f"{'Source':<28} {'Output':<43} {'Dims':<19} {'Before':>10} {'After':>10} {'Saved':>8}  Status")
    print("-" * 130)
    unique_orig: dict[str, int] = {}
    primary_after = 0
    for r in results:
        unique_orig[r["src"]] = r["orig_bytes"]
        if "-480w." not in r["dst"]:
            primary_after += r["new_bytes"]
        print(
            f"{r['src']:<28} {r['dst']:<43} {r['orig_dim']}->{r['new_dim']:<9} "
            f"{human_kb(r['orig_bytes']):>10} {human_kb(r['new_bytes']):>10} {r['saved_pct']:>6.1f}%  {r['action']}"
        )

    total_orig = sum(unique_orig.values())
    if total_orig > 0:
        print("-" * 130)
        print(
            f"Total unique sources: {human_kb(total_orig)} -> Primary 720w/UI assets: {human_kb(primary_after)} "
            f"(Saved {100.0 * (1.0 - primary_after / total_orig):.1f}%)"
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Optimize EZTube screenshots and assets into WebP.")
    parser.add_argument("--quality", type=int, default=DEFAULT_QUALITY, help="WebP quality (default: 84)")
    parser.add_argument("--force", action="store_true", help="Force re-encoding all images")
    parser.add_argument("--check", action="store_true", help="Check if optimized images are up to date without writing")
    args = parser.parse_args()
    return optimize_all(quality=args.quality, force=args.force, check_only=args.check)


if __name__ == "__main__":
    sys.exit(main())
