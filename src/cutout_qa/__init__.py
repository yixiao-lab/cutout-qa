"""cutout-qa: Lightweight Python auditors for e-commerce, transparent PNG, and passport images."""

from .auditors import (
    PASSPORT_BG_COLORS,
    PASSPORT_PRESETS,
    audit_alpha,
    audit_amazon,
    audit_passport,
    stamp_dpi,
)

__all__ = [
    "PASSPORT_BG_COLORS",
    "PASSPORT_PRESETS",
    "audit_alpha",
    "audit_amazon",
    "audit_passport",
    "stamp_dpi",
]
__version__ = "0.1.0"
