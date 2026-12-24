"""Credential storage backed by the Windows Credential Manager."""

from __future__ import annotations

import ctypes
import os
from ctypes import wintypes
from typing import Protocol


class CredentialStore(Protocol):
    """Small interface for storing one provider secret outside config files."""

    def save(self, name: str, secret: str) -> None: ...

    def read(self, name: str) -> str | None: ...

    def delete(self, name: str) -> None: ...


class _FileTime(ctypes.Structure):
    _fields_ = [("dwLowDateTime", wintypes.DWORD), ("dwHighDateTime", wintypes.DWORD)]


class _CredentialW(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", _FileTime),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_byte)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


class WindowsCredentialStore:
    """Store secrets in the current user's Windows Credential Manager."""

    _CREDENTIAL_TYPE_GENERIC = 1
    _CREDENTIAL_PERSIST_LOCAL_MACHINE = 2
    _TARGET_PREFIX = "AI Knowledge Assistant/"

    def __init__(self) -> None:
        if os.name != "nt":
            raise RuntimeError("Windows Credential Manager доступний лише у Windows.")
        self._advapi32 = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
        self._advapi32.CredWriteW.argtypes = [ctypes.POINTER(_CredentialW), wintypes.DWORD]
        self._advapi32.CredWriteW.restype = wintypes.BOOL
        self._advapi32.CredReadW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.POINTER(ctypes.POINTER(_CredentialW)),
        ]
        self._advapi32.CredReadW.restype = wintypes.BOOL
        self._advapi32.CredDeleteW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
        ]
        self._advapi32.CredDeleteW.restype = wintypes.BOOL
        self._advapi32.CredFree.argtypes = [ctypes.c_void_p]
        self._advapi32.CredFree.restype = None

    @classmethod
    def _target_name(cls, name: str) -> str:
        return cls._TARGET_PREFIX + name

    def save(self, name: str, secret: str) -> None:
        secret_bytes = secret.encode("utf-16-le")
        secret_buffer = (ctypes.c_byte * len(secret_bytes)).from_buffer_copy(secret_bytes)
        credential = _CredentialW(
            Type=self._CREDENTIAL_TYPE_GENERIC,
            TargetName=self._target_name(name),
            CredentialBlobSize=len(secret_bytes),
            CredentialBlob=ctypes.cast(secret_buffer, ctypes.POINTER(ctypes.c_byte)),
            Persist=self._CREDENTIAL_PERSIST_LOCAL_MACHINE,
            UserName="OpenAI API key",
        )
        if not self._advapi32.CredWriteW(ctypes.byref(credential), 0):
            raise ctypes.WinError(ctypes.get_last_error())

    def read(self, name: str) -> str | None:
        credential_pointer = ctypes.POINTER(_CredentialW)()
        found = self._advapi32.CredReadW(
            self._target_name(name),
            self._CREDENTIAL_TYPE_GENERIC,
            0,
            ctypes.byref(credential_pointer),
        )
        if not found:
            error_code = ctypes.get_last_error()
            if error_code == 1168:  # ERROR_NOT_FOUND
                return None
            raise ctypes.WinError(error_code)

        try:
            credential = credential_pointer.contents
            secret_bytes = ctypes.string_at(
                credential.CredentialBlob, credential.CredentialBlobSize
            )
            return secret_bytes.decode("utf-16-le")
        finally:
            self._advapi32.CredFree(credential_pointer)

    def delete(self, name: str) -> None:
        deleted = self._advapi32.CredDeleteW(
            self._target_name(name), self._CREDENTIAL_TYPE_GENERIC, 0
        )
        if not deleted:
            error_code = ctypes.get_last_error()
            if error_code != 1168:  # ERROR_NOT_FOUND
                raise ctypes.WinError(error_code)


class UnavailableCredentialStore:
    """Explicitly refuse secret persistence outside Windows."""

    def save(self, name: str, secret: str) -> None:
        del name, secret
        raise RuntimeError("Збереження API key підтримується у Windows.")

    def read(self, name: str) -> str | None:
        del name
        raise RuntimeError("Windows Credential Manager недоступний у цій системі.")

    def delete(self, name: str) -> None:
        del name
        raise RuntimeError("Windows Credential Manager недоступний у цій системі.")


def create_credential_store() -> CredentialStore:
    """Choose Windows Credential Manager only on a supported platform."""
    if os.name == "nt":
        return WindowsCredentialStore()
    return UnavailableCredentialStore()
