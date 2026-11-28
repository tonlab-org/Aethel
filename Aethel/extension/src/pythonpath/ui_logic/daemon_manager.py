# -*- coding: utf-8 -*-
"""
Project Aethel: Background Server Daemon Lifecycle Manager.
Provides zero-terminal, non-blocking silent auto-start for the pure-Python standard library backend.
Detects if server is running on port 8000; if not, spawns server.py as a detached,
windowless background process. Cross-platform compatible with Windows, Ubuntu, and Arch Linux.
Zero third-party dependencies.
"""

import os
import sys
import glob
import shutil
import socket
import tempfile
import subprocess
import time
from pathlib import Path
from typing import Optional


def get_silent_windows_kwargs() -> dict:
    """
    Returns cross-platform subprocess kwargs ensuring zero console/terminal window popups.
    - On Windows (sys.platform == "win32"):
      Applies CREATE_NO_WINDOW (0x08000000) and STARTUPINFO with STARTF_USESHOWWINDOW (wShowWindow=0).
    - On Linux/macOS:
      Returns {'start_new_session': True} so background processes detach cleanly.
    """
    kwargs = {}
    if sys.platform == "win32":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        if hasattr(subprocess, "STARTUPINFO"):
            si = subprocess.STARTUPINFO()
            if hasattr(subprocess, "STARTF_USESHOWWINDOW"):
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0  # SW_HIDE
            kwargs["startupinfo"] = si
        kwargs["creationflags"] = flags
    else:
        kwargs["start_new_session"] = True
    return kwargs


def get_clean_env() -> dict:
    """
    Returns a sanitized copy of os.environ with LibreOffice-specific
    PYTHONHOME / PYTHONPATH stripped out so child Python processes use their own standard library.
    """
    env = dict(os.environ)
    env.pop("PYTHONHOME", None)
    env.pop("PYTHONPATH", None)
    return env


def is_server_running(host: str = "127.0.0.1", port: int = 8000, timeout: float = 0.5) -> bool:
    """Checks if the Aethel backend server is responding on (host, port)."""
    # Fast HTTP probe on /health
    try:
        req = urllib.request.Request(f"http://{host}:{port}/health", headers={"Accept": "application/json"}, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status in (200, 204):
                return True
    except Exception:
        pass

    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except (socket.timeout, ConnectionRefusedError, OSError):
        return False


def _get_python_executable() -> Optional[str]:
    """
    Locates a Python interpreter cross-platform without requiring third-party pip packages.
    Prioritizes sys.executable if it is a standalone Python interpreter.
    If sys.executable points to soffice.bin / soffice.exe / libreoffice, safely falls back
    to system python3 / python binaries.
    """
    # 1. User / Environment Override
    env_py = os.getenv("AETHEL_PYTHON_EXE")
    if env_py and os.path.isfile(env_py):
        return env_py

    # 2. Check sys.executable if not soffice / libreoffice
    if sys.executable and os.path.isfile(sys.executable):
        sys_py_lower = sys.executable.lower()
        if "soffice" not in sys_py_lower and "libreoffice" not in sys_py_lower:
            return sys.executable

    if sys.platform == "win32":
        clean_env = get_clean_env()
        candidates = []

        local_app_data = os.getenv("LOCALAPPDATA", "")
        if local_app_data:
            candidates.extend(glob.glob(os.path.join(local_app_data, "Python", "*", "python.exe")))
            candidates.extend(glob.glob(os.path.join(local_app_data, "Programs", "Python", "Python*", "python.exe")))

        candidates.extend(glob.glob(r"C:\Program Files\Python*\python.exe"))
        candidates.extend(glob.glob(r"C:\Python*\python.exe"))

        for name in ["python", "python3", "py"]:
            p = shutil.which(name)
            if p and p not in candidates:
                candidates.append(p)

        silent_kw = get_silent_windows_kwargs()
        for cand in candidates:
            if not cand or not os.path.isfile(cand):
                continue
            cand_lower = cand.lower()
            if "libreoffice" in cand_lower or "soffice" in cand_lower:
                continue
            try:
                test_res = subprocess.run(
                    [cand, "-c", "import sys; sys.exit(0)"],
                    stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=2.0,
                    env=clean_env,
                    **silent_kw
                )
                if test_res.returncode == 0:
                    return cand
            except Exception:
                continue

        cand_fallback = shutil.which("python") or shutil.which("python3") or "python"
        return cand_fallback
    else:
        # Linux / macOS: strictly prefer python3 or /usr/bin/python3
        for cand_name in ["python3", "python"]:
            p = shutil.which(cand_name)
            if p and os.path.isfile(p) and "soffice" not in p.lower() and "libreoffice" not in p.lower():
                return p

        for fallback_path in ["/usr/bin/python3", "/usr/local/bin/python3", "/usr/bin/python"]:
            if os.path.isfile(fallback_path):
                return fallback_path

        return "/usr/bin/python3"


def find_python_executable() -> Optional[str]:
    """Public wrapper for _get_python_executable()."""
    return _get_python_executable()


def find_server_script() -> Optional[Path]:
    """
    Discovers the absolute path to server.py dynamically.
    Prioritizes self-contained bundled backend inside extension pythonpath/
    relative to the unpacked extension directory (no hardcoded Windows drive letters
    or backslashes).
    """
    env_path = os.getenv("AETHEL_SERVER_PATH")
    if env_path and Path(env_path).is_file():
        return Path(env_path)

    here = Path(__file__).resolve()
    base_dir = here.parent

    # Internal / bundled candidate search relative to this script
    internal_candidates = [
        base_dir / "server.py",                                              # within backend/
        base_dir / "backend" / "server.py",                                  # if base is extension/src/pythonpath
        base_dir.parent / "backend" / "server.py",                           # from ui_logic/ -> ../backend/
        base_dir.parent / "pythonpath" / "backend" / "server.py",
        base_dir.parent.parent / "backend" / "server.py",
        base_dir.parent.parent / "src" / "pythonpath" / "backend" / "server.py",
        base_dir.parent.parent / "extension" / "src" / "pythonpath" / "backend" / "server.py",
    ]
    for cand in internal_candidates:
        if cand.is_file():
            return cand.resolve()

    # Upward directory traversal
    for parent in [here] + list(here.parents):
        for sub in [
            parent / "backend" / "server.py",
            parent / "Aethel" / "backend" / "server.py",
            parent / "src" / "pythonpath" / "backend" / "server.py",
            parent / "extension" / "src" / "pythonpath" / "backend" / "server.py",
        ]:
            if sub.is_file():
                return sub.resolve()

    return None


def get_server_log_tail(lines_count: int = 3) -> str:
    """Reads the last N non-empty lines from aethel_server.log for self-diagnosing errors."""
    log_path = os.path.join(tempfile.gettempdir(), "aethel_server.log")
    if os.path.isfile(log_path):
        try:
            with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                lines = [line.strip() for line in f.readlines() if line.strip()]
                if lines:
                    return "\n".join(lines[-lines_count:])
        except Exception:
            pass
    return ""


def start_server_daemon(host: str = "127.0.0.1", port: int = 8000, wait_up_to: float = 5.0) -> bool:
    """
    Spawns server.py as a silent, detached background process without opening any command prompt windows.
    - On Windows: keep CREATE_NO_WINDOW (0x08000000) and silent STARTUPINFO intact.
    - On Linux/macOS: spawn using shutil.which('python3') or '/usr/bin/python3' with start_new_session=True,
      stdin=subprocess.DEVNULL, and redirect stdout/stderr to aethel_server.log in tempdir.
    - After spawning, polls http://127.0.0.1:8000/api/v2/health (or root endpoint) up to wait_up_to seconds.
    Returns True if the server is responding, False otherwise.
    """
    if is_server_running(host, port):
        return True

    python_bin = _get_python_executable()
    if not python_bin:
        print("[Aethel Daemon Manager] Error: No suitable Python executable found.")
        return False

    server_script = find_server_script()
    if not server_script or not server_script.is_file():
        print(f"[Aethel Daemon Manager] Error: server.py not found (searched from {__file__}).")
        return False

    clean_env = get_clean_env()

    # Standard rolling log path in system temp directory
    log_path = os.path.join(tempfile.gettempdir(), "aethel_server.log")

    # Rolling log rotation: limit size to ~2MB
    try:
        if os.path.isfile(log_path) and os.path.getsize(log_path) > 2 * 1024 * 1024:
            old_log = log_path + ".old"
            if os.path.exists(old_log):
                os.remove(old_log)
            os.rename(log_path, old_log)
    except Exception:
        pass

    spawn_kw = {}
    if sys.platform == "win32":
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
        if hasattr(subprocess, "STARTUPINFO"):
            si = subprocess.STARTUPINFO()
            if hasattr(subprocess, "STARTF_USESHOWWINDOW"):
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0  # SW_HIDE
            spawn_kw["startupinfo"] = si
        spawn_kw["creationflags"] = flags
    else:
        # On Linux/macOS, detach cleanly with start_new_session=True
        spawn_kw["start_new_session"] = True

    try:
        with open(log_path, "a", encoding="utf-8") as log_out:
            log_out.write(f"\n--- Spawning Aethel Backend Daemon ({time.strftime('%Y-%m-%d %H:%M:%S')}) ---\n")
            log_out.write(f"Platform: {sys.platform}\n")
            log_out.write(f"Interpreter: {python_bin}\n")
            log_out.write(f"Script: {server_script}\n")
            log_out.flush()

            proc = subprocess.Popen(
                [python_bin, str(server_script)],
                cwd=str(server_script.parent),
                stdin=subprocess.DEVNULL,
                stdout=log_out,
                stderr=log_out,
                close_fds=True,
                env=clean_env,
                **spawn_kw
            )

        start_t = time.time()
        import urllib.request
        while time.time() - start_t < wait_up_to:
            time.sleep(0.2)
            # Poll health or root endpoint
            try:
                for probe_path in ["/api/v2/health", "/health", "/"]:
                    try:
                        req = urllib.request.Request(f"http://{host}:{port}{probe_path}", headers={"Accept": "application/json"})
                        with urllib.request.urlopen(req, timeout=0.6) as resp:
                            if resp.status in (200, 204):
                                return True
                    except Exception:
                        pass
            except Exception:
                pass

            if is_server_running(host, port):
                return True
            if proc.poll() is not None:
                print(f"[Aethel Daemon Manager] Backend process exited prematurely with code {proc.returncode}. See {log_path}")
                break

        return is_server_running(host, port)

    except Exception as ex:
        print(f"[Aethel Daemon Manager] Spawn failure: {ex}")
        try:
            with open(log_path, "a", encoding="utf-8") as log_out:
                log_out.write(f"\n[SPAWN EXCEPTION] {ex}\n")
        except Exception:
            pass
        return False


def stop_server_daemon(host: str = "127.0.0.1", port: int = 8000, timeout: float = 3.0) -> bool:
    """
    Terminates any existing background Aethel backend server process.
    Identifies the listening PID on (host, port) or processes running server.py.
    """
    if not is_server_running(host, port):
        return True

    if sys.platform == "win32":
        silent_kw = get_silent_windows_kwargs()
        try:
            cmd = f'netstat -ano -p tcp | findstr /R /C:":{port} .*LISTENING"'
            out = subprocess.check_output(cmd, shell=True, text=True, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **silent_kw)
            for line in out.strip().splitlines():
                parts = line.strip().split()
                if len(parts) >= 5 and parts[1].endswith(f":{port}"):
                    pid = parts[-1]
                    try:
                        subprocess.run(["taskkill", "/F", "/T", "/PID", pid], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **silent_kw)
                    except Exception:
                        pass
        except Exception:
            pass

        try:
            ps_cmd = 'Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*server.py*" -or $_.CommandLine -like "*run_server.py*" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }'
            subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **silent_kw)
        except Exception:
            pass
    else:
        try:
            subprocess.run(["pkill", "-f", "server.py"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass
        try:
            subprocess.run(["fuser", "-k", f"{port}/tcp"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            pass

    start_t = time.time()
    while time.time() - start_t < timeout:
        if not is_server_running(host, port):
            return True
        time.sleep(0.1)

    return not is_server_running(host, port)


__all__ = [
    "get_silent_windows_kwargs",
    "get_clean_env",
    "is_server_running",
    "_get_python_executable",
    "find_python_executable",
    "find_server_script",
    "get_server_log_tail",
    "start_server_daemon",
    "stop_server_daemon",
]
