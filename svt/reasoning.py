"""Section 4: the Reasoning Token commitment, a hash tree that binds count and order.

The construction follows CoIn (Sun et al., arXiv 2505.13778): one leaf per token, holding a
fingerprint rather than the token. An auditor opens random leaves against the signed root.
"""
from __future__ import annotations

import hashlib

METHOD = "svt-coin-1"


def _h(tag: bytes, *parts: bytes) -> bytes:
    return hashlib.sha256(tag + b"".join(parts)).digest()


def leaf(index: int, salt: bytes, fingerprint: bytes) -> bytes:
    """The index is hashed in, so one leaf cannot be opened at two positions."""
    return _h(b"\x00", index.to_bytes(8, "big"), salt, fingerprint)


def _levels(leaves: list[bytes]) -> list[list[bytes]]:
    levels = [leaves]
    while len(levels[-1]) > 1:
        cur = levels[-1]
        # An odd node moves up unpaired (RFC 6962 style); duplicating it would let two
        # different counts share one root.
        levels.append([_h(b"\x01", cur[i], cur[i + 1]) if i + 1 < len(cur) else cur[i]
                       for i in range(0, len(cur), 2)])
    return levels


def commit(leaves: list[bytes]) -> str:
    """Root of the tree, with the leaf count hashed in."""
    top = _levels(leaves)[-1][0] if leaves else b""
    return _h(b"\x02", len(leaves).to_bytes(8, "big"), top).hex()


def prove(leaves: list[bytes], index: int) -> list[str | None]:
    path: list[str | None] = []
    for level in _levels(leaves)[:-1]:
        sib = index ^ 1
        path.append(level[sib].hex() if sib < len(level) else None)
        index //= 2
    return path


def verify(root: str, count: int, index: int, salt: bytes, fingerprint: bytes,
           path: list[str | None], table: frozenset[bytes]) -> bool:
    """`table` holds every row of the named model's embedding table. Any other value is not a token."""
    if not 0 <= index < count or fingerprint not in table:
        return False
    node, pos, width = leaf(index, salt, fingerprint), index, count
    for sib in path:
        lone = pos == width - 1 and width % 2 == 1
        if (sib is None) != lone:
            return False
        if sib is not None:
            s = bytes.fromhex(sib)
            node = _h(b"\x01", s, node) if pos % 2 else _h(b"\x01", node, s)
        pos, width = pos // 2, (width + 1) // 2
    return width == 1 and _h(b"\x02", count.to_bytes(8, "big"), node).hex() == root
