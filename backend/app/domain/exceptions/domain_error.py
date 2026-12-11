"""Base exception for business-rule violations."""


class DomainError(Exception):
    """A domain invariant was violated; infrastructure details are not included."""
