# Transparent PNG Alpha Audit

"Fake transparent" PNGs happen constantly when assets are exported in `RGBA` mode over a baked-in checkerboard or solid gray canvas. Every pixel carries `alpha = 255`, breaking overlays in Figma, Shopify themes, and print-on-demand mockups.

## Command

```bash
cutout-qa alpha ./cutouts --json
```

## Metrics Reported

- `has_alpha_band`: Whether the file format actually includes an alpha channel.
- `transparent_pct`: Percentage of pixels with `alpha < 255`. Files below `1.0%` are flagged.
- `semi_transparent_edge_pct`: Percentage of feathered edge pixels (`1 <= alpha <= 254`). A `0.0%` score on organic hair/fur cutouts often indicates harsh binary thresholding.
