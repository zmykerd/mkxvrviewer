# Third-party notices — XVR Viewer

**Project license:** the original XVR Viewer source code is offered under the MIT License in the root `LICENSE` file. That license applies to the project's own copyrightable code, not automatically to separately distributed third-party libraries or their bundled native dependencies.

This notice records the dependency snapshot reported by the last successful multi-platform GitHub Actions build and the licensing information published by the relevant upstream projects. It is an inventory, not a legal opinion and not a certification that every binary obligation has been completed.

## Runtime dependencies

| Component | Snapshot version | Upstream license information | Notes |
|---|---:|---|---|
| PySide6 | 6.11.3 | `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` on PyPI | Alias package; pulls Essentials and Addons. Check each Qt module and bundled third-party component. |
| PySide6-Addons | 6.11.3 | Qt/PySide license terms | Provides Qt modules including QtMultimedia. |
| PySide6-Essentials | 6.11.3 (transitive) | Qt/PySide license terms | Core Qt modules. |
| shiboken6 | 6.11.3 (transitive) | Qt for Python license terms | Binding/runtime support. |
| opencv-python-headless | 4.14.0.94 | Python packaging scripts MIT; OpenCV Apache-2.0; wheel also contains third-party binaries | Upstream says its wheels include FFmpeg under LGPLv2.1 and publishes a complete `LICENSE-3RD-PARTY.txt`. Obtain the exact 4.14.0.94 notice linked under `LICENSES/`. |
| numpy | 2.5.5 | `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0` per PyPI metadata | Wheels may bundle OpenBLAS (`BSD-3-Clause AND BSD-3-Clause-Attribution`) and libgfortran (`GPL-3.0-with-GCC-exception`); platform-dependent. |
| av (PyAV) | 19.0.2 | PyAV Python binding source: BSD-3-Clause | Wheel also bundles FFmpeg libraries. See the important FFmpeg section below; binding license alone is not sufficient. |
| cryptography | 46.0.7 | `Apache-2.0 OR BSD-3-Clause` | Wheel can bundle OpenSSL; inspect platform-specific wheel metadata/notices. |
| keyring | 25.7.0 | MIT | Platform-specific backends and transitive dependencies may differ. |

## Build-only dependencies

These are used by the build process and are not intended to be imported by the application at runtime. Check the actual frozen bundle before concluding whether a build-only package was collected.

| Component | Snapshot version | License information |
|---|---:|---|
| Pillow | 12.3.0 | MIT-CMU |
| PyInstaller | 6.22.3 | GPLv2-or-later with a special exception for distributing applications bundled by PyInstaller; see upstream license. |

## Qt / PySide6 obligations

Qt is available under open-source and commercial licensing models. PySide6 6.11.3 PyPI metadata declares `LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only`. This project intends to rely on applicable LGPL terms for LGPL-covered Qt components; that choice must be checked module by module.

Qt's published LGPL guidance describes obligations including a copy of the license, acknowledgement, complete corresponding library source (or a compliant written offer), and the user's ability to modify/relink the library and run the relinked program with required installation information. The project's PyInstaller `--onefile` arrangement has not been legally validated against those requirements. See `DISTRIBUTION_COMPLIANCE.md`.

## FFmpeg / PyAV: unresolved binary-license classification

OpenCV's wheel project states that its wheels ship with FFmpeg under LGPLv2.1. PyAV's Python binding is BSD-3-Clause, but its binary wheel contains separately built FFmpeg libraries.

The PyAV-FFmpeg project recipe for the FFmpeg 9.0.2 family lists x264 and x265 among the enabled packages. FFmpeg's official legal guidance states that using optional GPL-covered components causes the FFmpeg build to be licensed under GPLv2-or-later. The exact configuration tied to the PyAV 19.0.2 wheels included in this project's builds has not been independently extracted and verified here. Treat this as a release-blocking verification item, not as a confirmed LGPL-only dependency.

Do not state that the complete XVR Viewer binary is MIT-licensed. Do not treat this notice as resolving a GPL/LGPL compatibility question.

## Other transitive/native components

The actual frozen output can vary by operating system and architecture. Transitive packages such as cffi/pycparser, SecretStorage/jeepney, Windows keyring backends, Qt platform plugins, OpenBLAS/libgfortran, and FFmpeg codec libraries must be inventoried from the exact wheels and frozen outputs used for each release. The dependency list above is based on the recorded build requirement set and the most recent successful build log, not an exhaustive binary scan.

## Required accompanying materials

1. Preserve the root MIT `LICENSE` exactly.
2. Ship this notice and the `LICENSES/` directory with source and binary releases.
3. Download and include the exact OpenCV 4.14.0.94 `LICENSE-3RD-PARTY.txt` file; see `LICENSES/OpenCV-4.14-LICENSE-3RD-PARTY-DOWNLOAD.md`.
4. Provide exact corresponding Qt/PySide source and satisfy the LGPL relinking/installation-information requirements if relying on LGPL.
5. Determine the actual FFmpeg configuration in the PyAV 19.0.2 wheel for each target; if GPL modules are enabled, comply with the applicable GPL obligations before distributing the affected binaries.
6. Generate a fresh dependency/SBOM inventory for every release because the requirements file contains version ranges for OpenCV, NumPy, keyring and cryptography.

## Upstream references

See `THIRD_PARTY_SOURCES.md` for versioned project and source-code links.
