"""
build_app.py

Cross-platform PyInstaller build script for macOS (.app) and Windows (.exe folder).
Bundles Python, PyQt6, music21, pygame, Pillow, and static ffmpeg into a standalone package.
"""

import os
import sys
import shutil
import subprocess
import imageio_ffmpeg

APP_NAME = "AP Theory Dictation Randomizer"


def main():
    ffmpeg_src = imageio_ffmpeg.get_ffmpeg_exe()
    if not ffmpeg_src or not os.path.exists(ffmpeg_src):
        raise RuntimeError("Could not locate static ffmpeg binary from imageio-ffmpeg.")

    # Copy ffmpeg to a predictable name ('ffmpeg' or 'ffmpeg.exe') before bundling
    staging_dir = os.path.join("build", "ffmpeg_stage")
    os.makedirs(staging_dir, exist_ok=True)
    exe_name = "ffmpeg.exe" if sys.platform == "win32" else "ffmpeg"
    staged_ffmpeg = os.path.join(staging_dir, exe_name)
    shutil.copy2(ffmpeg_src, staged_ffmpeg)
    if sys.platform != "win32":
        os.chmod(staged_ffmpeg, 0o755)

    sep = ";" if sys.platform == "win32" else ":"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--onedir",
        "--name", APP_NAME,
        "--add-binary", f"{staged_ffmpeg}{sep}.",
        "--hidden-import", "music21.musicxml.m21ToXml",
        "--hidden-import", "music21.midi.translate",
        "--exclude-module", "music21.corpus",
        "--exclude-module", "matplotlib",
        "--exclude-module", "scipy",
        "--exclude-module", "numpy.testing",
        "--exclude-module", "tkinter",
        "app.py",
    ]

    if sys.platform == "darwin":
        cmd.extend(["--osx-bundle-identifier", "com.honorable1bennett.aptheorydictation"])

    print("Running PyInstaller:", " ".join(cmd))
    subprocess.run(cmd, check=True)
    print("Build completed successfully!")


if __name__ == "__main__":
    main()
