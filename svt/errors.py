"""Errors raised by the reference implementation. Every message says what to fix."""


class SvtError(ValueError):
    """An input breaks a rule of the Specification, so no result can be computed."""


class CanonicalError(SvtError):
    """A value cannot be canonicalized or parsed unambiguously."""


class SignatureError(SvtError):
    """A signature, key or key status does not verify."""
