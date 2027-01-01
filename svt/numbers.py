"""Exact arithmetic and one rounding rule, so every implementation prints the same digits."""
from __future__ import annotations

from decimal import ROUND_HALF_EVEN, Context, Decimal
from fractions import Fraction

CTX = Context(prec=50, rounding=ROUND_HALF_EVEN)
PLACES = Decimal("0.000001")
Z95 = Decimal("1.959963984540054")  # two-sided 95% standard normal quantile


def dec(x: Fraction | int | str | Decimal) -> Decimal:
    if isinstance(x, Fraction):
        return CTX.divide(Decimal(x.numerator), Decimal(x.denominator))
    return CTX.create_decimal(x)


def fmt(x: Fraction | int | Decimal | None) -> str | None:
    """Six decimal places, half to even. None means undefined, never zero or infinity."""
    if x is None:
        return None
    if isinstance(x, Fraction):  # round the exact value once
        scaled = x * 10**6
        q = round(scaled)  # Fraction rounding is half to even
        sign = "-" if q < 0 else ""
        return f"{sign}{abs(q) // 10**6}.{abs(q) % 10**6:06d}"
    return format(dec(x).quantize(PLACES, context=CTX), "f").replace("-0.000000", "0.000000")


def wilson(share: Fraction, n: int | Fraction, z: Decimal = Z95) -> tuple[Decimal, Decimal]:
    """Wilson score interval for a proportion `share` seen over n independent trials. n may be fractional."""
    if n < 1:
        raise ValueError("the Wilson interval needs at least one trial")
    c, p, nn = CTX, dec(share), dec(n)
    z2 = c.multiply(z, z)
    denom = c.add(Decimal(1), c.divide(z2, nn))
    center = c.add(p, c.divide(z2, c.multiply(Decimal(2), nn)))
    var = c.add(c.divide(c.multiply(p, c.subtract(Decimal(1), p)), nn),
                c.divide(z2, c.multiply(Decimal(4), c.multiply(nn, nn))))
    half = c.multiply(z, c.sqrt(var))
    lo = c.divide(c.subtract(center, half), denom)
    hi = c.divide(c.add(center, half), denom)
    # At share 0 or 1 the exact bound is 0 or 1; remove the last-digit noise of the square root.
    return (Decimal(0) if share == 0 else max(lo, Decimal(0)),
            Decimal(1) if share == 1 else min(hi, Decimal(1)))
