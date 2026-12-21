# GitHub Action & CI Integration

Drop `yixiao-lab/cutout-qa` straight into any pull-request workflow to block off-white product hero images or fake transparent PNGs before they ship to production.

## Example Workflow

```yaml
name: Product Image QA

on:
  pull_request:
    paths:
      - "public/products/**"

jobs:
  audit-images:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Check Amazon Pure-White Product Exports
        uses: yixiao-lab/cutout-qa@v0.1.1
        with:
          command: amazon
          path: public/products
          tolerance: "0"
          min-side: "1600"
          min-fill: "85"

      - name: Check Transparent PNG Cutouts
        uses: yixiao-lab/cutout-qa@v0.1.1
        with:
          command: alpha
          path: public/cutouts
```
