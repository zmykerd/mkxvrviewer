# Dependency snapshot

Prepared: 2026-12-08

This snapshot reflects the latest successful GitHub Actions build versions reported by the project owner and the repository's `requirements-build.txt` at the time this notice pack was prepared. It is not a lockfile; several requirements use version ranges and may resolve to different versions in future builds.

## Runtime/build requirements

| Distribution | Requirement in requirements-build.txt | Version reported by successful build | Role |
|---|---|---:|---|
| PySide6 | `==6.11.3` | 6.11.3 | Runtime |
| PySide6-Addons | `==6.11.3` | 6.11.3 | Runtime |
| PySide6-Essentials | transitive alias dependency | 6.11.3 (expected from aligned PySide6 release) | Runtime |
| shiboken6 | transitive dependency | 6.11.3 (expected from aligned PySide6 release) | Runtime |
| opencv-python-headless | `>=4.13,<5` | 4.14.0.94 | Runtime |
| numpy | `>=2,<3` | 2.5.5 | Runtime |
| av | `==19.0.2` | 19.0.2 | Runtime; bundles FFmpeg |
| keyring | `>=25.7,<26` | 25.7.0 | Runtime |
| cryptography | `>=44,<47` | 46.0.7 | Runtime |
| Pillow | `==12.3.0` | 12.3.0 | Build-only icon conversion |
| PyInstaller | `==6.22.3` | 6.22.3 | Build-only |

## Important caveat

The `requirements-build.txt` is not fully pinned. For release-grade reproducibility and license accuracy, capture the complete `pip freeze`/wheel inventory separately on each GitHub runner, including transitive dependencies, and inspect the frozen output. This document does not assert that the listed rows exhaust every native library bundled into the executables.
