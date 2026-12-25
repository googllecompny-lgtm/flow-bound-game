"""How numbers are written in messages and in the report.

No thousands separators and always a decimal point, so a number can be copied
into the table as it stands and is read the same way in every country.
"""

from __future__ import annotations

import math
from decimal import Decimal, localcontext
from fractions import Fraction
from typing import Union

Number = Union[int, float, Fraction]


def exact(value: Fraction) -> str:
    """An exact value as a decimal, the way it would be typed into the table: 13/100 -> 0.13."""
    value = Fraction(value)
    denominator = value.denominator
    for prime in (2, 5):
        while denominator % prime == 0:
            denominator //= prime
    if denominator != 1:
        return num(float(value), 6)
    with localcontext() as context:
        context.prec = 60
        text = format(Decimal(value.numerator) / Decimal(value.denominator), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def num(value: Number, decimals: int = 2) -> str:
    """A number with at most ``decimals`` decimals and no trailing zeros: 18.918 -> 18.92, 5200.0 -> 5200."""
    value = float(value)
    if math.isnan(value) or math.isinf(value):
        return "n/a"
    text = "%.*f" % (decimals, value)
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def fixed(value: Number, decimals: int) -> str:
    """A number with exactly ``decimals`` decimals, for table columns that should line up."""
    value = float(value)
    if math.isnan(value) or math.isinf(value):
        return "n/a"
    text = "%.*f" % (decimals, value)
    if float(text) == 0:
        text = text.lstrip("-")
    return text


def ms(seconds: Number) -> str:
    """Seconds as whole milliseconds: 0.13 -> '130 ms'."""
    return "%s ms" % num(float(seconds) * 1000.0, 0)


def signed_ms(seconds: Number) -> str:
    """Seconds as signed whole milliseconds: 0.1246 -> '+125 ms', -0.0677 -> '-68 ms'."""
    rounded = round(float(seconds) * 1000.0)
    if rounded == 0:
        return "0 ms"
    return "%+d ms" % rounded


def seconds(value: Number, decimals: int = 2) -> str:
    return "%s s" % num(value, decimals)


def metres(centimetres: Number, decimals: int = 1) -> str:
    """Centimetres as metres: 1352 -> '13.5 m'."""
    return "%s m" % num(float(centimetres) / 100.0, decimals)


def cm(value: Number, decimals: int = 0) -> str:
    return "%s cm" % num(value, decimals)


def percent_change(new: Number, old: Number) -> str:
    """How much larger or smaller new is than old: '+12%' or '-26%'."""
    old = float(old)
    if old == 0:
        return "n/a"
    return "%+d%%" % round((float(new) / old - 1.0) * 100.0)


def times(ratio: Number, decimals: int = 1) -> str:
    return "%s times" % num(ratio, decimals)


def plural(count: int, singular: str, plural_form: str = "") -> str:
    """'1 error', '2 errors'."""
    if count == 1:
        return "1 %s" % singular
    return "%d %s" % (count, plural_form or singular + "s")
