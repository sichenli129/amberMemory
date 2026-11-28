"""Put an "amber memory" icon on the desktop that opens the Control UI.

    python scripts/desktop_shortcut.py            create (or update) it
    python scripts/desktop_shortcut.py --remove   delete it

The shortcut runs pythonw.exe (no console window) from the same Python that runs
this script, with `-m amber_memory.ui`, in this repository, with
amber_memory/ui/amber.ico. It opens the window only: the memory server keeps
starting at logon (scripts/install_autostart.ps1). Uses Windows' own
WScript.Shell through PowerShell; nothing is downloaded.
"""

import os
import subprocess
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ICON = os.path.join(REPO, "amber_memory", "ui", "amber.ico")
NAME = "amber memory.lnk"


def _ps(script: str, **values: str) -> str:
    """Run PowerShell. Values travel as environment variables (AMBER_SC_<NAME>),
    never pasted into the code; any error output counts as failure."""
    env = dict(os.environ, **{f"AMBER_SC_{k.upper()}": v for k, v in values.items()})
    script = "[Console]::OutputEncoding = [Text.Encoding]::UTF8; " + script   # 中文 paths
    # Its own hidden console: setting the output encoding changes the code page
    # of whatever console PowerShell is attached to, and a shared one would stay
    # changed for the caller (found 2026-11-28: it broke a later test's batch file).
    done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                          env=env, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
    if done.returncode != 0 or done.stderr.strip():
        raise SystemExit("PowerShell failed: " + done.stderr.strip()[:300])
    return done.stdout.strip()


def desktop() -> str:
    return _ps("[Environment]::GetFolderPath('Desktop')")


def pythonw() -> str:
    path = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(path):
        raise SystemExit(f"pythonw.exe not found next to {sys.executable}")
    return path


def create() -> str:
    link = os.path.join(desktop(), NAME)
    _ps("$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:AMBER_SC_LINK); "
        "$s.TargetPath = $env:AMBER_SC_TARGET; $s.Arguments = '-m amber_memory.ui'; "
        "$s.WorkingDirectory = $env:AMBER_SC_FOLDER; $s.IconLocation = $env:AMBER_SC_ICON + ',0'; "
        "$s.Description = 'amber memory Control UI'; $s.Save()",
        link=link, target=pythonw(), folder=REPO, icon=ICON)
    if not os.path.exists(link):
        raise SystemExit("The shortcut was not written.")
    return link


def remove() -> bool:
    link = os.path.join(desktop(), NAME)
    if os.path.exists(link):
        os.remove(link)
        return True
    return False


if __name__ == "__main__":
    if sys.platform != "win32":
        raise SystemExit("Windows only.")
    if "--remove" in sys.argv[1:]:
        print("Removed." if remove() else "No shortcut to remove.")
    else:
        print("Shortcut:", create())
