"""Differences between Windows, macOS and Linux, all in one place.

Files on Windows carry extra "attributes" that other systems do not have. Python
offers them as ``st_file_attributes``, which is simply missing elsewhere.
"""

import os
import stat
from pathlib import Path, PurePath, PureWindowsPath

ON_WINDOWS = os.name == "nt"

_HIDDEN_OR_SYSTEM = 0x2 | 0x4
_ONLINE_ONLY = 0x1000 | 0x40000 | 0x400000  # offline, or downloaded when opened (OneDrive)
_JUNCTION_TAG = 0xA0000003

# Windows keeps these names for devices, with or without an extension.
_DEVICE_NAMES = {"con", "prn", "aux", "nul", "conin$", "conout$"} | {
    f"{device}{number}" for device in ("com", "lpt") for number in "0123456789¹²³"
}
_SYSTEM_FOLDERS = (
    "SystemRoot",
    "ProgramFiles",
    "ProgramFiles(x86)",
    "ProgramW6432",
    "ProgramData",
    "APPDATA",
    "LOCALAPPDATA",
)


def is_shortcut(info: os.stat_result) -> bool:
    """Recognise symbolic links, and junctions, which are the Windows variant for folders."""
    return stat.S_ISLNK(info.st_mode) or getattr(info, "st_reparse_tag", 0) == _JUNCTION_TAG


def is_hidden(name: str, info: os.stat_result) -> bool:
    """A dot hides a file on Linux and macOS. Windows uses an attribute."""
    return name.startswith(".") or bool(getattr(info, "st_file_attributes", 0) & _HIDDEN_OR_SYSTEM)


def is_online_only(info: os.stat_result) -> bool:
    """True for cloud files whose content would first have to be downloaded."""
    return bool(getattr(info, "st_file_attributes", 0) & _ONLINE_ONLY)


def is_device_name(name: str) -> bool:
    return name.split(".")[0].strip().lower() in _DEVICE_NAMES


def is_there(path: Path) -> bool:
    """Like ``os.path.lexists``, but an unreadable path is an error and not a "no"."""
    try:
        path.lstat()
    except (FileNotFoundError, NotADirectoryError):
        return False
    return True


def stays_inside(path: PurePath) -> bool:
    """True when joining this path to a folder cannot lead out of the folder.

    ``C:notes.txt`` and ``/notes.txt`` are not absolute on Windows, but they still
    replace the folder they are joined to, so ``is_absolute`` is not enough here.
    """
    if isinstance(path, PureWindowsPath) and ":" in str(path):
        return False  # a drive, or a hidden "stream" inside another file
    return bool(path.parts) and not (path.root or ".." in path.parts)


def system_folder_around(folder: Path) -> Path | None:
    """The Windows folder for programs and their data that contains ``folder``, if any."""
    for variable in _SYSTEM_FOLDERS:
        if value := os.environ.get(variable):
            system = Path(value).resolve()
            if variable.endswith("APPDATA"):
                system = system.parent  # the AppData folder around Roaming and Local
            if folder == system or system in folder.parents:
                return system
    return None
