"""Errors shared by the platform secret-store backends."""


class SecretStoreError(RuntimeError):
    pass


class CredentialNotFoundError(SecretStoreError):
    """No credential has been stored for the requested profile."""
