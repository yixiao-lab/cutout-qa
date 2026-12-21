# Amazon White Background (`#FFFFFF`) QA

Amazon's automated ingestion checks suppress main product images whose outer border drifts even 2–3 RGB steps away from pure white `RGB(255, 255, 255)`, or where the product fills less than `85%` of the frame.

## CLI Command

```bash
cutout-qa amazon ./product-exports --tolerance 0 --min-side 1600 --min-fill 85 --json
```

## Rules Checked

1. **Pure-white outer ring (`>= 99.5%`)**: Samples the outer 4-pixel ring along all four edges after flattening transparent pixels onto `(255, 255, 255)`.
2. **Zoom resolution (`>= 1600 px`)**: Warns when the longest side falls below `1600 px` (and flags hard failure below Amazon's `1000 px` minimum).
3. **Subject framing (`>= 85%`)**: Computes the bounding box of non-white pixels (`RGB < 250`) along the longest axis.
4. **sRGB Color Mode**: Flags `CMYK` files that shift color when stripped by marketplace CDNs.

## Limitations

- White apparel or bright silver hardware touching the bottom frame edge can under-report bounding-box fill.
- Re-encoding pure-white PNGs to JPEG below quality `85` with `4:2:0` subsampling introduces faint `RGB(253,253,253)` ringing near dark outlines; export with `quality=92..95` and `subsampling=0`.

Need to prepare pure-white product cutouts before running `cutout-qa`? See our [Amazon white background cutout workflow](https://remove-bg.cc/amazon-white-background?utm_source=readthedocs&utm_medium=docs&utm_campaign=cutout_qa_202612&utm_content=rtd-amazon) (unlimited free browser downloads up to `500 px`; optional one-time Full HD packs from `$4.99`).
