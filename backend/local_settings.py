
import json
import ctypes
import os
from pathlib import Path
import subprocess
from tempfile import NamedTemporaryFile

DEFAULT_MODEL = "gpt-6-luna"
SETTING_NAMES = frozenset({
    "OPENAI_API_KEY", "OPENAI_MODEL", "SMTP_HOST", "SMTP_PORT", "SMTP_SECURITY",
    "SMTP_FROM", "SMTP_USERNAME", "SMTP_PASSWORD", "OPENAI_PRICE_INPUT_PER_M",
    "OPENAI_PRICE_OUTPUT_PER_M",
})
installed_values: dict[str, str] | None = None


def settings_directory() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        return base / "TWENTY-Vice"
    base = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    return (base if base.is_absolute() else Path.home() / ".config") / "twenty-vice"


def protect(path: Path) -> None:
    if os.name != "nt":
        path.chmod(0o700 if path.is_dir() else 0o600)
        return
    system = Path(os.environ["SystemRoot"]) / "System32"
    output = subprocess.check_output(
        [system / "whoami.exe", "/user", "/fo", "csv", "/nh"],
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    sid = output.decode("ascii", errors="replace").strip().rsplit(",", 1)[-1].strip('"')
    flags = "OICI" if path.is_dir() else ""
    descriptor = ctypes.c_void_p()
    api = ctypes.WinDLL("advapi32", use_last_error=True)
    if not api.ConvertStringSecurityDescriptorToSecurityDescriptorW(
        f"D:P(A;{flags};FA;;;{sid})", 1, ctypes.byref(descriptor), None,
    ):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not api.SetFileSecurityW(str(path), ctypes.c_uint32(0x80000004), descriptor):
            raise ctypes.WinError(ctypes.get_last_error())
    finally:
        ctypes.windll.kernel32.LocalFree(descriptor)


def load_local(directory: Path) -> dict[str, str]:
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = directory / "settings.json"
    if directory.is_symlink() or path.is_symlink():
        raise OSError("Local settings must use the player settings folder.")
    protect(directory)
    if not path.exists():
        return {}
    protect(path)
    saved = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(saved, dict):
        raise ValueError("Local settings could not be read.")
    return {key: value for key, value in saved.items() if key in SETTING_NAMES and isinstance(value, str)}


def write_local(directory: Path, values: dict, filename: str = "settings.json") -> None:
    path = directory / filename
    temp = None
    try:
        with NamedTemporaryFile(dir=directory, delete=False, mode="w", encoding="utf-8") as handle:
            temp = Path(handle.name)
            protect(temp)
            json.dump(values, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        temp.replace(path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)


def effective(values: dict[str, str]) -> dict[str, str]:
    return {
        "OPENAI_MODEL": DEFAULT_MODEL,
        **values,
        **{key: os.environ[key] for key in SETTING_NAMES if key in os.environ},
    }
