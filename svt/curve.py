"""One question about an Ed25519 public key: does it lie in the subgroup of prime order?

Why this exists: RFC 8032 allows two ways to check a signature. They agree on every key made the
ordinary way, and differ on keys built with a component of small order. Such a key could sign a
request that a Seller accepts and a Meter does not. Refusing the key removes the difference.
"""
from __future__ import annotations

import functools

Q = 2**255 - 19
L = 2**252 + 27742317777372353535851937790883648493  # the prime order
D = -121665 * pow(121666, -1, Q) % Q
Point = tuple[int, int]


def add(a: Point, b: Point) -> Point:
    (x1, y1), (x2, y2) = a, b
    t = D * x1 * x2 * y1 * y2 % Q
    return ((x1 * y2 + x2 * y1) * pow(1 + t, -1, Q) % Q, (y1 * y2 + x1 * x2) * pow(1 - t, -1, Q) % Q)


def times(n: int, p: Point) -> Point:
    out = (0, 1)
    while n:
        if n & 1:
            out = add(out, p)
        p, n = add(p, p), n >> 1
    return out


def decode(raw: bytes) -> Point | None:
    """The point that 32 bytes name, or None when they name none in the one canonical way."""
    n = int.from_bytes(raw, "little")
    sign, y = n >> 255, n & (2**255 - 1)
    if y >= Q:
        return None
    xx = (y * y - 1) * pow(D * y * y + 1, -1, Q) % Q
    x = pow(xx, (Q + 3) // 8, Q)
    if x * x % Q != xx:
        x = x * pow(2, (Q - 1) // 4, Q) % Q
    if x * x % Q != xx or (x == 0 and sign):
        return None
    return (Q - x if x & 1 != sign else x, y)


def encode(p: Point) -> bytes:
    return (p[1] | (p[0] & 1) << 255).to_bytes(32, "little")


@functools.lru_cache(maxsize=4096)
def is_ordinary(raw: bytes) -> bool:
    """True for a canonical point of prime order, which is what key generation gives."""
    p = decode(raw)
    return p is not None and p != (0, 1) and times(L, p) == (0, 1)
