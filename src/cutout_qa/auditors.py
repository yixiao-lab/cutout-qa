"""Core pixel-level auditors built on Pillow only (no NumPy required)."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image

SUPPORTED_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}

PASSPORT_BG_COLORS: dict[str, tuple[int, int, int]] = {
    "white": (255, 255, 255),
    "lightblue": (186, 230, 253),  # #BAE6FD
    "skyblue": (135, 206, 235),    # #87CEEB
    "gray": (229, 231, 235),       # #E5E7EB
}

PASSPORT_PRESETS: dict[str, dict[str, Any]] = {
    "us": {
        "label": "US Passport / DS-160 (2x2 in, 1:1)",
        "min_w": 600,
        "min_h": 600,
        "aspect": 1.0,
        "aspect_tol": 0.04,
        "default_bg": "white",
    },
    "uk": {
        "label": "UK Digital Passport (600x750+ px)",
        "min_w": 600,
        "min_h": 750,
        "aspect": 0.8,
        "aspect_tol": 0.06,
        "default_bg": "gray",
    },
    "schengen": {
        "label": "Schengen / EU 35x45 mm (413x531+ px @ 300 DPI)",
        "min_w": 413,
        "min_h": 531,
        "aspect": 35.0 / 45.0,
        "aspect_tol": 0.05,
        "default_bg": "white",
    },
    "lightblue_id": {
        "label": "Light Blue ID / Visa (600x600+ px)",
        "min_w": 600,
        "min_h": 600,
        "aspect": None,
        "aspect_tol": 0.0,
        "default_bg": "lightblue",
    },
}


def collect_image_paths(target: Path) -> list[Path]:
    """Return a sorted list of supported image files from a file or directory."""
    if target.is_file():
        return [target]
    if not target.is_dir():
        raise FileNotFoundError(f"Path not found: {target}")
    return sorted(
        p for p in target.iterdir() if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def _flatten_to_white(im: Image.Image) -> Image.Image:
    if "A" in im.getbands():
        rgba = im.convert("RGBA")
        canvas = Image.new("RGB", rgba.size, (255, 255, 255))
        canvas.paste(rgba, mask=rgba.getchannel("A"))
        return canvas
    return im.convert("RGB")


def audit_amazon(
    path: Path,
    *,
    white_tolerance: int = 0,
    min_longest_side: int = 1600,
    min_fill_pct: float = 85.0,
    border_px: int = 4,
) -> dict[str, Any]:
    """Audit an e-commerce main image against Amazon pure-white & 85% framing rules."""
    with Image.open(path) as im:
        width, height = im.size
        original_mode = im.mode
        has_alpha = "A" in im.getbands()
        rgb = _flatten_to_white(im)
        px = rgb.load()

    # 1. Pure-white border check along outer ring
    ring = max(1, min(border_px, width // 4, height // 4))
    threshold = 255 - max(0, white_tolerance)
    border_total = 0
    border_white = 0

    for y in range(height):
        if y < ring or y >= height - ring:
            xs = range(width)
        else:
            xs = list(range(ring)) + list(range(width - ring, width))
        for x in xs:
            r, g, b = px[x, y]
            border_total += 1
            if r >= threshold and g >= threshold and b >= threshold:
                border_white += 1

    border_pure_white_pct = round((border_white / max(1, border_total)) * 100.0, 2)

    # 2. Subject bounding-box fill ratio (non-white pixels < 250)
    min_x, min_y = width, height
    max_x, max_y = -1, -1
    for y in range(height):
        for x in range(width):
            r, g, b = px[x, y]
            if r < 250 or g < 250 or b < 250:
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y

    if max_x < min_x or max_y < min_y:
        subject_fill_pct = 0.0
    else:
        box_w = max_x - min_x + 1
        box_h = max_y - min_y + 1
        subject_fill_pct = round(max(box_w / width, box_h / height) * 100.0, 1)

    longest_side = max(width, height)
    zoom_ok = longest_side >= min_longest_side
    min_amazon_floor_ok = longest_side >= 1000
    border_ok = border_pure_white_pct >= 99.5
    fill_ok = subject_fill_pct >= min_fill_pct
    cmyk_warning = original_mode == "CMYK"

    issues: list[str] = []
    if not min_amazon_floor_ok:
        issues.append(f"Longest side {longest_side}px is below Amazon 1000px floor.")
    elif not zoom_ok:
        issues.append(f"Longest side {longest_side}px is below {min_longest_side}px zoom target.")
    if not border_ok:
        issues.append(
            f"Border pure-white ratio is {border_pure_white_pct}% (expected >= 99.5% at tol={white_tolerance})."
        )
    if not fill_ok:
        issues.append(f"Subject fills {subject_fill_pct}% of frame (Amazon target >= {min_fill_pct}%).")
    if cmyk_warning:
        issues.append("Image is CMYK; convert to sRGB before uploading to marketplaces.")

    return {
        "check": "amazon",
        "file": path.name,
        "dimensions": f"{width}x{height}",
        "mode": original_mode,
        "has_alpha": has_alpha,
        "zoom_ok": zoom_ok,
        "border_pure_white_pct": border_pure_white_pct,
        "subject_fill_pct": subject_fill_pct,
        "passed": len(issues) == 0,
        "issues": issues,
    }


def audit_alpha(path: Path) -> dict[str, Any]:
    """Verify whether a PNG/WebP file carries real transparency vs a fake RGBA canvas."""
    with Image.open(path) as im:
        width, height = im.size
        original_mode = im.mode
        has_alpha = "A" in im.getbands()
        if not has_alpha:
            return {
                "check": "alpha",
                "file": path.name,
                "dimensions": f"{width}x{height}",
                "mode": original_mode,
                "has_alpha_band": False,
                "transparent_pct": 0.0,
                "semi_transparent_edge_pct": 0.0,
                "passed": False,
                "issues": ["Image has no alpha channel (not a transparent PNG/WebP)."],
            }

        alpha = im.getchannel("A")
        hist = alpha.histogram()  # 256 bins: 0..255
        total = width * height
        fully_transparent = hist[0]
        semi_transparent = sum(hist[1:255])
        any_transparent = fully_transparent + semi_transparent

    transparent_pct = round((any_transparent / max(1, total)) * 100.0, 2)
    semi_pct = round((semi_transparent / max(1, total)) * 100.0, 2)

    issues: list[str] = []
    if any_transparent == 0:
        issues.append("Fake transparent file: RGBA mode detected, but 100% of pixels are fully opaque (alpha=255).")
    elif transparent_pct < 1.0:
        issues.append(f"Only {transparent_pct}% transparent pixels found; background may still be baked in.")

    return {
        "check": "alpha",
        "file": path.name,
        "dimensions": f"{width}x{height}",
        "mode": original_mode,
        "has_alpha_band": True,
        "transparent_pct": transparent_pct,
        "semi_transparent_edge_pct": semi_pct,
        "passed": len(issues) == 0,
        "issues": issues,
    }


def audit_passport(
    path: Path,
    *,
    preset: str = "us",
    bg: str | None = None,
    max_std_dev: float = 10.0,
    max_color_delta: float = 18.0,
) -> dict[str, Any]:
    """Audit passport/visa photo dimensions, aspect ratio, background uniformity, and RGB color."""
    if preset not in PASSPORT_PRESETS:
        raise ValueError(f"Unknown preset '{preset}'. Choose from: {', '.join(PASSPORT_PRESETS)}")
    spec = PASSPORT_PRESETS[preset]
    bg_name = bg or spec["default_bg"]
    if bg_name not in PASSPORT_BG_COLORS:
        raise ValueError(f"Unknown bg '{bg_name}'. Choose from: {', '.join(PASSPORT_BG_COLORS)}")
    target_rgb = PASSPORT_BG_COLORS[bg_name]

    with Image.open(path) as im:
        width, height = im.size
        dpi = im.info.get("dpi")
        rgb = _flatten_to_white(im)
        px = rgb.load()

    # Sample top strip (12% height) and upper-left / upper-right side strips (45% height x 12% width)
    top_h = max(1, int(height * 0.12))
    side_h = max(top_h, int(height * 0.45))
    side_w = max(1, int(width * 0.12))

    samples: list[tuple[int, int, int]] = []
    for y in range(top_h):
        for x in range(width):
            samples.append(px[x, y])
    for y in range(top_h, side_h):
        for x in range(side_w):
            samples.append(px[x, y])
        for x in range(width - side_w, width):
            samples.append(px[x, y])

    n = max(1, len(samples))
    mean_r = sum(p[0] for p in samples) / n
    mean_g = sum(p[1] for p in samples) / n
    mean_b = sum(p[2] for p in samples) / n

    std_r = math.sqrt(sum((p[0] - mean_r) ** 2 for p in samples) / n)
    std_g = math.sqrt(sum((p[1] - mean_g) ** 2 for p in samples) / n)
    std_b = math.sqrt(sum((p[2] - mean_b) ** 2 for p in samples) / n)
    bg_std_dev = round((std_r + std_g + std_b) / 3.0, 2)

    color_delta = round(
        math.sqrt(
            (mean_r - target_rgb[0]) ** 2
            + (mean_g - target_rgb[1]) ** 2
            + (mean_b - target_rgb[2]) ** 2
        ),
        1,
    )

    dims_ok = width >= spec["min_w"] and height >= spec["min_h"]
    aspect_ok = True
    actual_aspect = round(width / max(1, height), 3)
    if spec["aspect"] is not None:
        aspect_ok = abs((width / max(1, height)) - spec["aspect"]) <= spec["aspect_tol"]
    uniform_ok = bg_std_dev <= max_std_dev
    color_ok = color_delta <= max_color_delta

    issues: list[str] = []
    if not dims_ok:
        issues.append(f"Dimensions {width}x{height} below {preset} minimum {spec['min_w']}x{spec['min_h']}.")
    if not aspect_ok:
        issues.append(f"Aspect ratio {actual_aspect} does not match {preset} spec ({round(spec['aspect'], 3)}).")
    if not uniform_ok:
        issues.append(f"Background shadow/gradient variance too high (std_dev={bg_std_dev} > {max_std_dev}).")
    if not color_ok:
        issues.append(
            f"Background RGB({round(mean_r,1)}, {round(mean_g,1)}, {round(mean_b,1)}) deviates from {bg_name} {target_rgb} by {color_delta} (max {max_color_delta})."
        )

    return {
        "check": "passport",
        "preset": preset,
        "target_bg": bg_name,
        "file": path.name,
        "dimensions": f"{width}x{height}",
        "dpi_metadata": list(dpi) if isinstance(dpi, tuple) else None,
        "bg_mean_rgb": [round(mean_r, 1), round(mean_g, 1), round(mean_b, 1)],
        "bg_std_dev": bg_std_dev,
        "color_delta": color_delta,
        "passed": len(issues) == 0,
        "issues": issues,
    }


def stamp_dpi(src: Path, dst: Path, dpi: int = 300, quality: int = 95) -> dict[str, Any]:
    """Save a copy of an image with explicit DPI metadata (useful for print kiosks)."""
    with Image.open(src) as im:
        save_kwargs: dict[str, Any] = {"dpi": (dpi, dpi)}
        if dst.suffix.lower() in {".jpg", ".jpeg"}:
            out_im = _flatten_to_white(im)
            save_kwargs.update({"quality": quality, "subsampling": 0})
        else:
            out_im = im
        out_im.save(dst, **save_kwargs)
        return {
            "source": str(src),
            "output": str(dst),
            "dimensions": f"{out_im.size[0]}x{out_im.size[1]}",
            "dpi": [dpi, dpi],
        }
