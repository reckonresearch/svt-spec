"""Ed25519 signatures over canonical JSON, key IDs and revocation."""
from __future__ import annotations

import base64
import hashlib
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from .canonical import canonicalize
from .errors import SignatureError
from .timeutil import parse


def b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def unb64(text: str) -> bytes:
    try:
        raw = base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))
    except ValueError as exc:
        raise SignatureError(f"not base64url: {text!r}") from exc
    if b64(raw) != text:  # one byte string, one spelling
        raise SignatureError("base64url text is not in its canonical unpadded form")
    return raw


def key_id(public: bytes) -> str:
    """A key is named by the hash of its public bytes, so a name cannot be reassigned."""
    return "ed25519:" + hashlib.sha256(public).hexdigest()


def public_bytes(private: Ed25519PrivateKey) -> bytes:
    return private.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)


def _payload(doc: dict[str, Any]) -> bytes:
    return canonicalize({k: v for k, v in doc.items() if k != "signature"})


def sign(doc: dict[str, Any], private: Ed25519PrivateKey) -> dict[str, Any]:
    """Return a copy of doc with its `signature` member set."""
    if "type" not in doc or "issued_at" not in doc:
        raise SignatureError("a signed document needs `type` and `issued_at`")
    return {**doc, "signature": {"alg": "Ed25519", "key_id": key_id(public_bytes(private)),
                                 "value": b64(private.sign(_payload(doc)))}}


def verify(doc: dict[str, Any], key_list: dict[str, Any], role: str | None = None,
           owner: str | None = None) -> None:
    """Raise SignatureError unless doc carries a good signature by a key valid when it was issued."""
    sig = doc.get("signature")
    if not isinstance(sig, dict) or sig.get("alg") != "Ed25519":
        raise SignatureError("no Ed25519 signature")
    entry = next((k for k in key_list["keys"] if k["key_id"] == sig["key_id"]), None)
    if entry is None:
        raise SignatureError(f"key {sig['key_id']} is not on the published key list")
    raw = unb64(entry["public_key"])
    if key_id(raw) != entry["key_id"]:
        raise SignatureError("key ID does not match its public key")
    if role is not None and entry["role"] != role:
        raise SignatureError(f"key belongs to a {entry['role']}, not a {role}")
    if owner is not None and entry["owner"] != owner:
        raise SignatureError(f"key belongs to {entry['owner']}, not {owner}")
    issued = parse(doc["issued_at"])
    if not parse(entry["not_before"]) <= issued < parse(entry["not_after"]):
        raise SignatureError("document was issued outside the key's validity period")
    # The owner of a key states when control was lost. Its word alone cannot undo what the key
    # signed before the revocation was public, or a party could void its own debts.
    since = entry["invalid_from"] if entry["proof"] is not None else entry["revoked_at"]
    if since is not None and issued >= parse(since):
        raise SignatureError("key was revoked as of this document's issue time")
    value = unb64(sig["value"])
    try:
        Ed25519PublicKey.from_public_bytes(raw).verify(value, _payload(doc))
    except (InvalidSignature, ValueError) as exc:
        raise SignatureError("signature does not match the document") from exc
