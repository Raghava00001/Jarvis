"""
Safe process helpers.

App names reach JARVIS from voice/text input, from the Web HUD, and from
LLM tool calls (which can be steered by text in web pages or news). They must
never be pasted into a shell command string: "close chrome & del ..." would run
the second command. These helpers validate the name and never use shell=True.
"""

import os
import re
import shutil
import subprocess
import sys

# Letters, digits, space, dot, underscore, hyphen, plus. No shell metacharacters
# (& | < > ^ % " ' ` ; ( ) etc.) and no path separators.
_SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._+-]{0,63}$")


def is_safe_app_name(name: str) -> bool:
    return bool(name) and bool(_SAFE_NAME.match(name.strip()))


IS_WINDOWS = sys.platform == "win32"
IS_MAC = sys.platform == "darwin"


def kill_process(name: str, timeout: float = 3) -> bool:
    """Force-close a process by name (e.g. 'chrome' or 'chrome.exe').

    Returns True if the process was closed. Raises ValueError for names that
    are not plain process names. Windows: taskkill; Linux/macOS: pkill.
    """
    name = (name or "").strip()
    if not is_safe_app_name(name):
        raise ValueError(f"Refusing unsafe process name: {name!r}")
    if IS_WINDOWS:
        image = name if name.lower().endswith(".exe") else f"{name}.exe"
        cmd = ["taskkill", "/IM", image, "/F"]
    else:
        base = name[:-4] if name.lower().endswith(".exe") else name
        cmd = ["pkill", "-i", "-x", base]
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return result.returncode == 0


def start_app(name: str) -> None:
    """Open an app by name. Windows: the shell (PATH, App Paths, Start Menu);
    macOS: `open -a`; Linux: the command itself, else `gtk-launch` (desktop entries).

    Raises ValueError for names that are not plain app names.
    """
    name = (name or "").strip()
    if not is_safe_app_name(name):
        raise ValueError(f"Refusing unsafe app name: {name!r}")
    quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if IS_MAC:
        subprocess.Popen(["open", "-a", name], **quiet)
        return
    if not IS_WINDOWS:
        exe = shutil.which(name) or shutil.which(name.lower().replace(" ", "-"))
        subprocess.Popen([exe] if exe else ["gtk-launch", name.lower().replace(" ", "-")], **quiet)
        return
    try:
        os.startfile(name)
    except OSError:
        # `start` also resolves App Paths entries. The name is validated above,
        # and passed as its own argument (the empty "" is the window title).
        subprocess.Popen(["cmd", "/c", "start", "", name], **quiet)


def lock_workstation() -> bool:
    """Lock the session (same as Win+L). No shell involved."""
    if IS_WINDOWS:
        import ctypes
        return bool(ctypes.windll.user32.LockWorkStation())
    cmd = (["pmset", "displaysleepnow"] if IS_MAC else ["loginctl", "lock-session"])
    try:
        return subprocess.run(cmd, capture_output=True, timeout=5).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def power_command(action: str) -> list:
    """The command (argument list) for a confirmed shutdown / restart / sleep."""
    if IS_WINDOWS:
        return {"shutdown": ["shutdown", "/s", "/t", "5"], "restart": ["shutdown", "/r", "/t", "5"],
                "sleep": ["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"]}[action]
    if IS_MAC:
        return {"shutdown": ["osascript", "-e", 'tell app "System Events" to shut down'],
                "restart": ["osascript", "-e", 'tell app "System Events" to restart'],
                "sleep": ["pmset", "sleepnow"]}[action]
    return {"shutdown": ["systemctl", "poweroff"], "restart": ["systemctl", "reboot"],
            "sleep": ["systemctl", "suspend"]}[action]


def open_path(target) -> None:
    """Open a file, folder, URL or URI with its default app (os.startfile on
    Windows; `open` on macOS; `xdg-open` on Linux). Raises OSError on failure,
    as os.startfile does."""
    target = str(target)
    if IS_WINDOWS:
        os.startfile(target)
        return
    subprocess.Popen(["open" if IS_MAC else "xdg-open", target],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def launch(target) -> None:
    """Start a program from a table or a discovered path, never through a shell:
    a plain name ('calc', 'chrome', 'notepad.exe') via start_app (App Paths,
    PATH), a URI ('ms-settings:', 'spotify:') or an existing file / shortcut
    via open_path. Anything else raises ValueError."""
    target = str(target).strip()
    if re.match(r"^[A-Za-z][A-Za-z0-9.+-]*:(?![\\/])", target):   # a URI, not C:\... or C:/...
        open_path(target)
    elif is_safe_app_name(target):
        start_app(target)
    elif os.path.exists(target):
        open_path(target)
    else:
        raise ValueError(f"Refusing to launch {target!r}: not an app name, URI or existing file")
