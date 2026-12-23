# cutout-qa MCP Server (Stdio)

Local, offline Model Context Protocol (MCP) server wrapping the `cutout-qa` image verification checks for Claude Code, Cursor, Claude Desktop, and other MCP clients.

## Tools Exposed

- `audit_amazon_white_bg`: Checks pure `#FFFFFF` border %, `>=85%` subject height occupancy, and `>=1000 px` floor.
- `audit_alpha_halo`: Detects dark premultiplied alpha-channel edge halos (`0 < alpha < 255` with Rec.601 luma `< 80`).
- `audit_passport_300dpi`: Checks 300 DPI pixel minimums (`us`: `600x600 px`; `jp`: `413x531 px`).

## Local Setup (Python >= 3.9 + Pillow only)

```bash
pip install pillow
python3 mcp/server.py
```

## Example MCP Client Configuration

```json
{
  "mcpServers": {
    "cutout-qa": {
      "command": "python3",
      "args": ["/path/to/cutout-qa/mcp/server.py"]
    }
  }
}
```
