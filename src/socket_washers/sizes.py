"""Parse socket sizes typed on the command line.

Metric sizes are millimetres (`10`, `5.5`). SAE sizes are always inches, as a
whole number (`1`), a fraction (`3/8`) or a mixed fraction (`1-1/16` or
`"1 1/16"`). The label printed on the washer is the size in its canonical form:
metric exactly as typed, SAE with a single space in mixed fractions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from fractions import Fraction

MM_PER_INCH = 25.4

_METRIC = re.compile(r"\d+(\.\d+)?")
# WHOLE, NUM/DEN, or WHOLE NUM/DEN with one dash or space between the parts.
_SAE = re.compile(
    r"(?:(?P<whole>\d+)(?:[- ](?P<num1>\d+)/(?P<den1>\d+))?"  # WHOLE, or WHOLE NUM/DEN
    r"|(?P<num2>\d+)/(?P<den2>\d+))"  # or NUM/DEN
)


@dataclass(frozen=True)
class Size:
    text: str  # printed on the washer
    mm: float  # socket size in millimetres


def parse_metric(text: str) -> Size:
    text = text.strip()
    if not _METRIC.fullmatch(text) or float(text) <= 0:
        raise ValueError(f"not a metric socket size in mm: {text!r}")
    return Size(text, float(text))


def parse_sae(text: str) -> Size:
    text = text.strip()
    m = _SAE.fullmatch(text)
    if not m:
        raise ValueError(f"not an SAE socket size (e.g. 3/8, 1, 1-1/16): {text!r}")
    whole = int(m["whole"] or 0)
    num, den = m["num1"] or m["num2"], m["den1"] or m["den2"]
    frac = Fraction(0)
    if num is not None:
        if int(den) == 0:
            raise ValueError(f"zero denominator in SAE size: {text!r}")
        frac = Fraction(int(num), int(den))
    inches = whole + frac
    if inches <= 0:
        raise ValueError(f"SAE size must be positive: {text!r}")
    parts = [str(whole)] if whole else []
    if num is not None:
        parts.append(f"{num}/{den}")
    return Size(" ".join(parts), float(inches) * MM_PER_INCH)
