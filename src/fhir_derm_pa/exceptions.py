# SPDX-License-Identifier: Apache-2.0
"""Domain errors with messages safe for command-line diagnostics."""


class DermPAError(ValueError):
    """Base error for invalid clinical input or configuration."""


class BundleValidationError(DermPAError):
    """A compiled or supplied bundle failed validation."""


class PolicyError(DermPAError):
    """An invalid, cyclic, or unsupported policy was supplied."""
