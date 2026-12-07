#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Preflight e build PyInstaller onefile per il sistema operativo corrente."""
from __future__ import annotations

import importlib
import importlib.metadata
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ENTRY_POINT = ROOT / "xvr_viewer.py"
RUNTIME_ICON = ROOT / "icon.png"
ICON_CACHE = ROOT / ".pyinstaller-assets"

REQUIRED_MODULES = (
    "PySide6.QtCore",
    "PySide6.QtGui",
    "PySide6.QtWidgets",
    "PySide6.QtMultimedia",
    "cv2",
    "numpy",
    "av",
    "cryptography",
    "keyring",
    "PIL.Image",
    "PyInstaller",
)


def require_file(path: Path, label: str) -> Path:
    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError(f"{label} non trovato o vuoto: {path.name}")
    return path


def normalize_macos_icon() -> Path:
    """Generate a standards-compliant ICNS from the repository artwork.

    Some icon generators create a PNG file with an .icns suffix. PyInstaller
    checks the ICNS file signature and rejects such files. The PNG source is
    decoded and re-encoded as a genuine multi-resolution ICNS resource.
    """
    try:
        from PIL import Image, UnidentifiedImageError
    except ImportError as exc:
        raise RuntimeError(
            "Pillow non installato: eseguire 'python -m pip install -r requirements-build.txt'."
        ) from exc

    sources = [ROOT / "icon.icns", RUNTIME_ICON]
    ICON_CACHE.mkdir(parents=True, exist_ok=True)
    output = ICON_CACHE / "XVRViewer.icns"
    errors: list[str] = []

    for source in sources:
        if not source.is_file() or source.stat().st_size == 0:
            errors.append(f"{source.name}: file assente o vuoto")
            continue
        try:
            with Image.open(source) as source_image:
                source_image.load()
                image = source_image.convert("RGBA")
                image.save(output, format="ICNS")
            if output.read_bytes()[:4] != b"icns":
                raise ValueError("intestazione ICNS non valida dopo la conversione")
            # Re-open the generated asset to verify both its structure and data.
            with Image.open(output) as generated:
                generated.load()
                if generated.format != "ICNS":
                    raise ValueError("Pillow non riconosce il risultato come ICNS")
            print(f"Icona macOS normalizzata da {source.name}: {output.name}")
            return output
        except (OSError, ValueError, UnidentifiedImageError) as exc:
            errors.append(f"{source.name}: {type(exc).__name__}: {exc}")

    raise RuntimeError(
        "Impossibile creare un'icona ICNS valida. Verificare icon.png e icon.icns. "
        + " | ".join(errors)
    )


def platform_executable_icon() -> Path | None:
    """Return a verified native icon for the current executable format."""
    if sys.platform == "win32":
        return require_file(ROOT / "icon.ico", "Icona Windows")
    if sys.platform == "darwin":
        # icon.icns is preferred, but icon.png is sufficient to synthesize a valid ICNS.
        return normalize_macos_icon()
    # ELF executables do not have a portable embedded desktop-icon format.
    return None


def main() -> int:
    if sys.version_info < (3, 12):
        print("ERRORE: XVR Viewer richiede Python 3.12 o superiore.", file=sys.stderr)
        return 2

    if not ENTRY_POINT.is_file():
        print(f"ERRORE: file sorgente non trovato: {ENTRY_POINT}", file=sys.stderr)
        return 2

    try:
        require_file(RUNTIME_ICON, "Risorsa runtime icon.png")
        from PIL import Image
        with Image.open(RUNTIME_ICON) as runtime_icon:
            runtime_icon.verify()
            if runtime_icon.format != "PNG":
                raise RuntimeError("icon.png non contiene un'immagine PNG valida.")
        executable_icon = platform_executable_icon()
    except (FileNotFoundError, RuntimeError, OSError) as exc:
        print(f"ERRORE: {exc}", file=sys.stderr)
        return 2

    print("Controllo dipendenze per la build...")
    missing: list[str] = []
    for module_name in REQUIRED_MODULES:
        try:
            importlib.import_module(module_name)
            print(f"  OK  {module_name}")
        except Exception as exc:  # noqa: BLE001
            missing.append(f"{module_name}: {type(exc).__name__}: {exc}")
            print(f"  NO  {module_name}: {type(exc).__name__}: {exc}")

    if missing:
        print("\nDipendenze mancanti o non caricabili. Eseguire prima:")
        print("  python -m pip install -r requirements-build.txt")
        if sys.platform.startswith("linux"):
            print("\nDipendenze native Debian/Ubuntu per Qt/OpenCV:")
            print("  sudo apt-get install libegl1 libgl1 libopengl0 libglib2.0-0 "
                  "libdbus-1-3 libxkbcommon0 libxkbcommon-x11-0 libxcb-cursor0")
        return 2

    print("\nVersioni principali:")
    for package in (
        "PySide6", "PySide6-Addons", "opencv-python-headless", "numpy",
        "av", "cryptography", "keyring", "Pillow", "pyinstaller",
    ):
        try:
            print(f"  {package}: {importlib.metadata.version(package)}")
        except importlib.metadata.PackageNotFoundError:
            print(f"  {package}: versione non esposta nei metadati")

    args = [
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--noupx",
        "--name", "XVRViewer",
        "--collect-all", "cv2",
        "--collect-all", "av",
        "--collect-all", "PySide6.QtMultimedia",
        "--collect-all", "cryptography",
        "--collect-all", "keyring",
        "--copy-metadata", "keyring",
        "--add-data", f"{RUNTIME_ICON}{os.pathsep}.",
    ]
    if executable_icon is not None:
        args.extend(["--icon", str(executable_icon)])
    args.append(str(ENTRY_POINT))

    command = [sys.executable, "-m", "PyInstaller", *args]
    architecture = "Windows"
    if hasattr(os, "uname"):
        architecture = os.uname().machine
    print(f"\nAvvio PyInstaller per: {sys.platform} {architecture}")
    try:
        subprocess.run(command, cwd=ROOT, check=True)
    except subprocess.CalledProcessError as exc:
        print(f"\nBuild PyInstaller fallita (exit code {exc.returncode}).", file=sys.stderr)
        return exc.returncode or 1
    finally:
        # The normalized icon is only a build input and is not required at runtime.
        shutil.rmtree(ICON_CACHE, ignore_errors=True)

    dist = ROOT / "dist"
    if os.name == "nt":
        primary = dist / "XVRViewer.exe"
        valid_output = primary.is_file()
    elif sys.platform == "darwin":
        primary = dist / "XVRViewer.app"
        valid_output = primary.is_dir()
    else:
        primary = dist / "XVRViewer"
        valid_output = primary.is_file()

    if not valid_output:
        print(f"Build terminata ma output non trovato: {primary}", file=sys.stderr)
        return 1

    print(f"\nBuild completata: {primary}")
    print("Eseguire il test su una macchina pulita dello stesso OS/architettura prima della release.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
