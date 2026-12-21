"""Command-line entry point for cutout-qa."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .auditors import (
    PASSPORT_BG_COLORS,
    PASSPORT_PRESETS,
    audit_alpha,
    audit_amazon,
    audit_passport,
    collect_image_paths,
    stamp_dpi,
)


def _print_results(results: list[dict[str, Any]], as_json: bool) -> int:
    if as_json:
        print(json.dumps(results, indent=2))
    else:
        for row in results:
            status = "PASS" if row.get("passed", True) else "FAIL"
            print(f"[{status}] {row['file']} ({row['dimensions']})")
            for key in (
                "border_pure_white_pct",
                "subject_fill_pct",
                "transparent_pct",
                "semi_transparent_edge_pct",
                "bg_mean_rgb",
                "bg_std_dev",
                "color_delta",
            ):
                if key in row:
                    print(f"       {key}: {row[key]}")
            for issue in row.get("issues", []):
                print(f"       ! {issue}")
    return 0 if all(r.get("passed", True) for r in results) else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cutout-qa",
        description="Audit Amazon #FFFFFF product images, transparent PNG alpha channels, and 300 DPI passport photos.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_amz = sub.add_parser("amazon", help="Check Amazon pure-white border, 1600px zoom, and 85%% subject fill.")
    p_amz.add_argument("path", type=Path, help="Image file or folder of PNG/JPG/WebP exports.")
    p_amz.add_argument("--tolerance", type=int, default=0, help="RGB white tolerance (default: 0 for exact #FFFFFF).")
    p_amz.add_argument("--min-side", type=int, default=1600, help="Minimum longest side in px (default: 1600).")
    p_amz.add_argument("--min-fill", type=float, default=85.0, help="Minimum subject framing percentage (default: 85.0).")
    p_amz.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    p_alpha = sub.add_parser("alpha", help="Detect fake transparent PNGs and measure semi-transparent feathering.")
    p_alpha.add_argument("path", type=Path, help="Image file or folder.")
    p_alpha.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    p_pass = sub.add_parser("passport", help="Check passport/visa dimensions, shadow uniformity, and background RGB.")
    p_pass.add_argument("path", type=Path, help="Image file or folder.")
    p_pass.add_argument("--preset", choices=sorted(PASSPORT_PRESETS.keys()), default="us", help="Country spec preset.")
    p_pass.add_argument("--bg", choices=sorted(PASSPORT_BG_COLORS.keys()), default=None, help="Override target background color.")
    p_pass.add_argument("--max-std", type=float, default=10.0, help="Maximum background std-dev for uniformity (default: 10.0).")
    p_pass.add_argument("--max-delta", type=float, default=18.0, help="Maximum Euclidean RGB delta from target color (default: 18.0).")
    p_pass.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    p_dpi = sub.add_parser("stamp-dpi", help="Write explicit 300 DPI metadata header to a copy without resizing.")
    p_dpi.add_argument("source", type=Path, help="Input image file.")
    p_dpi.add_argument("output", type=Path, help="Destination image path.")
    p_dpi.add_argument("--dpi", type=int, default=300, help="DPI value to embed (default: 300).")
    p_dpi.add_argument("--json", action="store_true", help="Print machine-readable JSON.")

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "stamp-dpi":
        res = stamp_dpi(args.source, args.output, dpi=args.dpi)
        if args.json:
            print(json.dumps(res, indent=2))
        else:
            print(f"[OK] Saved {res['output']} ({res['dimensions']} @ {args.dpi} DPI)")
        return 0

    files = collect_image_paths(args.path)
    if not files:
        print(f"No supported images found at: {args.path}", file=sys.stderr)
        return 2

    if args.command == "amazon":
        results = [
            audit_amazon(
                f,
                white_tolerance=args.tolerance,
                min_longest_side=args.min_side,
                min_fill_pct=args.min_fill,
            )
            for f in files
        ]
    elif args.command == "alpha":
        results = [audit_alpha(f) for f in files]
    elif args.command == "passport":
        results = [
            audit_passport(
                f,
                preset=args.preset,
                bg=args.bg,
                max_std_dev=args.max_std,
                max_color_delta=args.max_delta,
            )
            for f in files
        ]
    else:
        return 2

    return _print_results(results, as_json=args.json)


if __name__ == "__main__":
    raise SystemExit(main())
