#!/usr/bin/env python3
"""
cutout-qa MCP Server (Model Context Protocol over stdio, JSON-RPC 2.0).

Zero third-party MCP SDK required — runs on Python >= 3.9 + Pillow only.
Exposes three local, offline image QA tools for AI coding agents:
  1. audit_amazon_white_bg   — checks pure #FFFFFF border %, >=85% subject height, >=1000px floor
  2. audit_alpha_halo        — checks transparent PNG alpha coverage and dark premultiplied edge halos
  3. audit_passport_300dpi   — checks 300 DPI dimensions for US (600x600) and Japan/EU (413x531) specs

Usage:
  python3 mcp/server.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from PIL import Image

SERVER_INFO = {
    "name": "cutout-qa-mcp",
    "version": "0.1.4",
    "description": "Local offline MCP server auditing e-commerce pure-white (#FFFFFF) product borders, transparent PNG alpha halos, and 300 DPI passport/ID dimensions.",
}

TOOLS = [
    {
        "name": "audit_amazon_white_bg",
        "description": "Audit a local product image for Amazon main-listing compliance: pure #FFFFFF (255,255,255) border coverage, >=85% subject height occupancy, and >=1000px longest side.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or relative path to a local PNG/JPG/WebP image."}
            },
            "required": ["path"],
        },
    },
    {
        "name": "audit_alpha_halo",
        "description": "Audit a local transparent PNG/WebP cutout for dark premultiplied alpha-channel edge halos (0 < alpha < 255 with Rec.601 luminance < 80).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or relative path to a local PNG/WebP cutout."}
            },
            "required": ["path"],
        },
    },
    {
        "name": "audit_passport_300dpi",
        "description": "Verify local passport/ID photo pixel dimensions against 300 DPI requirements (us: 600x600 px 2x2 in; jp: 413x531 px 35x45 mm).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Absolute or relative path to a local image file."},
                "spec": {"type": "string", "enum": ["us", "jp"], "default": "us"},
            },
            "required": ["path"],
        },
    },
]


def inspect_image(path_str: str, mode: str, spec: str = "us") -> dict[str, Any]:
    path = Path(path_str).expanduser()
    if not path.is_file():
        return {"error": f"File not found: {path}"}

    im = Image.open(path)
    dpi = im.info.get("dpi", (None, None))
    rgba = im.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()

    border_total = 0
    border_pure_white = 0
    transparent_px = 0
    semi_transparent = 0
    dark_halo_px = 0
    bg_sample = px[0, 0]
    min_y, max_y = h, -1

    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if x == 0 or x == w - 1 or y == 0 or y == h - 1:
                border_total += 1
                if a == 255 and r == 255 and g == 255 and b == 255:
                    border_pure_white += 1
            if a == 0:
                transparent_px += 1
            elif 0 < a < 255:
                semi_transparent += 1
                if (0.299 * r + 0.587 * g + 0.114 * b) < 80.0:
                    dark_halo_px += 1
            if a > 10 and (r, g, b, a) != bg_sample:
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y

    border_white_pct = round((border_pure_white / border_total) * 100.0, 2) if border_total else 0.0
    subject_height_pct = round(((max_y - min_y + 1) / h) * 100.0, 1) if max_y >= min_y else 0.0
    dark_halo_ratio_pct = round((dark_halo_px / semi_transparent) * 100.0, 2) if semi_transparent else 0.0

    passed = True
    reasons: list[str] = []
    if mode == "amazon":
        if max(w, h) < 1000:
            passed = False
            reasons.append(f"longest side {max(w, h)}px < 1000px minimum")
        if border_white_pct < 99.5:
            passed = False
            reasons.append(f"pure #FFFFFF border {border_white_pct}% < 99.5%")
        if subject_height_pct < 85.0:
            passed = False
            reasons.append(f"subject height {subject_height_pct}% < 85.0%")
    elif mode == "alpha":
        if transparent_px == 0:
            passed = False
            reasons.append("no transparent pixels (alpha=0) detected")
        if dark_halo_ratio_pct > 25.0 and dark_halo_px > 200:
            passed = False
            reasons.append(f"dark alpha halo detected: {dark_halo_px} px ({dark_halo_ratio_pct}%)")
    elif mode == "passport":
        req_w, req_h = (600, 600) if spec == "us" else (413, 531)
        if w < req_w or h < req_h:
            passed = False
            reasons.append(f"dimensions {w}x{h} below {spec.upper()} 300 DPI minimum {req_w}x{req_h}")

    return {
        "file": path.name,
        "mode": mode,
        "width_px": w,
        "height_px": h,
        "dpi": list(dpi) if isinstance(dpi, tuple) else dpi,
        "border_pure_white_pct": border_white_pct,
        "subject_height_pct": subject_height_pct,
        "transparent_px": transparent_px,
        "semi_transparent_px": semi_transparent,
        "dark_halo_px": dark_halo_px,
        "dark_halo_ratio_pct": dark_halo_ratio_pct,
        "pass": passed,
        "reasons": reasons,
    }


def send(msg: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(msg) + "\n")
    sys.stdout.flush()


def handle_request(req: dict[str, Any]) -> None:
    method = req.get("method")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "initialize":
        send({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": SERVER_INFO,
            },
        })
    elif method == "notifications/initialized":
        return
    elif method == "tools/list":
        send({"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS}})
    elif method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name == "audit_amazon_white_bg":
            res = inspect_image(args.get("path", ""), "amazon")
        elif name == "audit_alpha_halo":
            res = inspect_image(args.get("path", ""), "alpha")
        elif name == "audit_passport_300dpi":
            res = inspect_image(args.get("path", ""), "passport", args.get("spec", "us"))
        else:
            send({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown tool: {name}"}})
            return
        send({
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {"content": [{"type": "text", "text": json.dumps(res, indent=2)}]},
        })
    elif req_id is not None:
        send({"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}})


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        handle_request(req)


if __name__ == "__main__":
    main()
