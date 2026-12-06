"""Compatibilidade entre Linux (Raspberry/kiosk) e Windows (desenvolvimento/uso local).

O Terminal foi desenhado para Linux/POSIX. No Windows ``os.geteuid``,
``os.fchmod`` e ``fsync`` em diretório não existem ou falham, e ``st_mode``
sempre reporta ``0o666`` (não há dono/permissão POSIX). Estes helpers mantêm o
comportamento rígido no Linux e evitam falsos erros no Windows.
"""

from __future__ import annotations

import os
import sys

IS_WINDOWS = sys.platform.startswith("win")


def effective_uid():
    """UID efetivo no POSIX; ``None`` onde o conceito não existe (Windows)."""
    getter = getattr(os, "geteuid", None)
    return getter() if getter is not None else None


def owned_by_current_user(metadata) -> bool:
    """No Windows não há ``st_uid`` confiável: o arquivo fica na pasta do usuário."""
    uid = effective_uid()
    return True if uid is None else metadata.st_uid == uid


def has_group_or_other_access(metadata, mask: int = 0o077) -> bool:
    """Permissão POSIX excessiva. Sempre ``False`` no Windows (ACL, não ``mode``)."""
    if IS_WINDOWS:
        return False
    return bool(metadata.st_mode & mask)


def fchmod_if_supported(fileno: int, mode: int) -> None:
    fchmod = getattr(os, "fchmod", None)
    if fchmod is None:
        return
    try:
        fchmod(fileno, mode)
    except OSError:
        pass


def chmod_if_supported(path, mode: int) -> None:
    try:
        os.chmod(path, mode)
    except OSError:
        pass


def fsync_directory(directory) -> None:
    """``fsync`` de diretório só existe no POSIX; no Windows é ignorado."""
    if IS_WINDOWS:
        return
    try:
        descriptor = os.open(directory, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(descriptor)
    except OSError:
        pass
    finally:
        os.close(descriptor)
