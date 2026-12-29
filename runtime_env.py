"""
runtime_env.py

Cross-platform runtime helpers for macOS and Windows:
- Auto-discovers MuseScore 4 (with MuseScore 3 fallback and custom override)
- Auto-discovers bundled or system ffmpeg (supports PyInstaller bundle & imageio-ffmpeg)
- Runs subprocesses cleanly without flashing console windows on Windows
- Loads system TrueType fonts across macOS, Windows, and Linux
"""

import os
import sys
import shutil
import subprocess
from PIL import ImageFont

_CUSTOM_MUSESCORE_BIN = None


def set_musescore_bin(path):
    """Sets a custom MuseScore executable path for the current session."""
    global _CUSTOM_MUSESCORE_BIN
    _CUSTOM_MUSESCORE_BIN = path


def get_musescore_bin():
    """
    Locates the MuseScore 4 (or 3) executable across macOS, Windows, and Linux.
    Returns the full path string if found, or None if not installed.
    """
    if _CUSTOM_MUSESCORE_BIN and os.path.exists(_CUSTOM_MUSESCORE_BIN):
        return _CUSTOM_MUSESCORE_BIN

    env_path = os.environ.get("MUSESCORE_BIN")
    if env_path and os.path.exists(env_path):
        return env_path

    candidates = []
    if sys.platform == "darwin":
        home = os.path.expanduser("~")
        candidates = [
            "/Applications/MuseScore 4.app/Contents/MacOS/mscore",
            os.path.join(home, "Applications/MuseScore 4.app/Contents/MacOS/mscore"),
            "/Applications/MuseScore 3.app/Contents/MacOS/mscore",
            os.path.join(home, "Applications/MuseScore 3.app/Contents/MacOS/mscore"),
        ]
    elif sys.platform == "win32":
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        local_app_data = os.environ.get("LOCALAPPDATA", "")
        candidates = [
            os.path.join(program_files, "MuseScore 4", "bin", "MuseScore4.exe"),
            os.path.join(program_files_x86, "MuseScore 4", "bin", "MuseScore4.exe"),
            os.path.join(local_app_data, "Programs", "MuseScore 4", "bin", "MuseScore4.exe"),
            os.path.join(program_files, "MuseScore 3", "bin", "MuseScore3.exe"),
            os.path.join(program_files_x86, "MuseScore 3", "bin", "MuseScore3.exe"),
        ]
    else:
        candidates = [
            "/usr/bin/mscore4",
            "/usr/bin/mscore",
            "/usr/local/bin/mscore",
        ]

    for path in candidates:
        if path and os.path.exists(path):
            return path

    for name in ("MuseScore4", "MuseScore4.exe", "mscore4", "mscore", "musescore"):
        found = shutil.which(name)
        if found:
            return found

    return None


def get_ffmpeg_bin():
    """
    Locates ffmpeg, preferring a PyInstaller-bundled binary or imageio-ffmpeg,
    then falling back to system PATH / Homebrew locations.
    """
    # 1. Check inside PyInstaller frozen bundle
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        exe_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
        for rel in (exe_name, os.path.join("ffmpeg", exe_name)):
            bundled = os.path.join(sys._MEIPASS, rel)
            if os.path.exists(bundled):
                return bundled

    # 2. Check imageio-ffmpeg (self-contained static binary installed via pip)
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass

    # 3. System PATH
    found = shutil.which("ffmpeg")
    if found:
        return found

    # 4. Common macOS Homebrew paths (GUI apps on macOS don't always inherit /opt/homebrew/bin)
    if sys.platform == "darwin":
        for p in ("/opt/homebrew/bin/ffmpeg", "/usr/local/bin/ffmpeg"):
            if os.path.exists(p):
                return p

    return "ffmpeg"


def run_hidden(cmd, **kwargs):
    """
    Runs a subprocess without flashing a console window on Windows.
    Defaults stdout and stderr to subprocess.PIPE unless overridden.
    """
    kwargs.setdefault("stdout", subprocess.PIPE)
    kwargs.setdefault("stderr", subprocess.PIPE)
    if sys.platform == "win32":
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return subprocess.run(cmd, **kwargs)


def load_font(size):
    """Loads a clean sans-serif TrueType font across macOS, Windows, and Linux."""
    font_candidates = []
    if sys.platform == "darwin":
        font_candidates = [
            "/System/Library/Fonts/Helvetica.ttc",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]
    elif sys.platform == "win32":
        windir = os.environ.get("WINDIR", r"C:\Windows")
        font_candidates = [
            os.path.join(windir, "Fonts", "segoeui.ttf"),
            os.path.join(windir, "Fonts", "arial.ttf"),
            os.path.join(windir, "Fonts", "calibri.ttf"),
        ]
    else:
        font_candidates = [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        ]

    for font_path in font_candidates:
        if os.path.exists(font_path):
            try:
                return ImageFont.truetype(font_path, size)
            except Exception:
                continue

    return ImageFont.load_default()
