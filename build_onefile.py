#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Preflight e build PyInstaller onefile per il sistema operativo corrente."""
from __future__ import annotations

import importlib
import importlib.metadata
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ENTRY_POINT = ROOT / "xvr_viewer.py"
RUNTIME_ICON = ROOT / "icon.png"


def platform_executable_icon() -> Path | None:
    """Return the native executable icon for the current build platform."""
    if sys.platform == "win32":
        candidate = ROOT / "icon.ico"
    elif sys.platform == "darwin":
        candidate = ROOT / "icon.icns"
    else:
        # ELF binaries do not have a portable desktop-icon resource. The PNG
        # is bundled as runtime data and loaded by Qt for the window icon.
        return None

    if not candidate.is_file() or candidate.stat().st_size == 0:
        raise FileNotFoundError(
            f"Icona richiesta per questa piattaforma non trovata o vuota: {candidate.name}"
        )
    return candidate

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
    "PyInstaller",
)


def main() -> int:
    if sys.version_info < (3, 12):
        print("ERRORE: XVR Viewer richiede Python 3.12 o superiore.", file=sys.stderr)
        return 2

    if not ENTRY_POINT.is_file():
        print(f"ERRORE: file sorgente non trovato: {ENTRY_POINT}", file=sys.stderr)
        return 2
    if not RUNTIME_ICON.is_file() or RUNTIME_ICON.stat().st_size == 0:
        print("ERRORE: icon.png non trovato o vuoto. Metterlo nella cartella del progetto.",
              file=sys.stderr)
        return 2
    try:
        executable_icon = platform_executable_icon()
    except FileNotFoundError as exc:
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
        return 2

    try:
        print("\nVersioni principali:")
        for package in ("PySide6", "PySide6-Addons", "opencv-python-headless", "numpy",
                        "av", "cryptography", "keyring", "pyinstaller"):
            try:
                print(f"  {package}: {importlib.metadata.version(package)}")
            except importlib.metadata.PackageNotFoundError:
                print(f"  {package}: versione non esposta nei metadati")
    except Exception as exc:  # noqa: BLE001
        print(f"Nota: impossibile elencare tutte le versioni: {exc}")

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

    # Su macOS --windowed crea anche il contenitore Finder .app.
    command = [sys.executable, "-m", "PyInstaller", *args]
    print("\nAvvio PyInstaller per:", sys.platform, os.uname().machine if hasattr(os, "uname") else "architettura Windows")
    try:
        subprocess.run(command, cwd=ROOT, check=True)
    except subprocess.CalledProcessError as exc:
        print(f"\nBuild PyInstaller fallita (exit code {exc.returncode}).", file=sys.stderr)
        return exc.returncode or 1

    dist = ROOT / "dist"
    if os.name == "nt":
        primary = dist / "XVRViewer.exe"
        valid_output = primary.is_file()
    elif sys.platform == "darwin":
        # With --windowed PyInstaller's macOS deliverable is an .app bundle.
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
