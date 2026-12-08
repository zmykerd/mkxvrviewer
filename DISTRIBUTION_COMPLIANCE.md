# Binary distribution compliance checklist

**Status: documentation prepared; binary compliance not certified.** This file is intentionally conservative. A set of license texts and notices is necessary but may not be sufficient for redistributing the current PyInstaller one-file packages.

## Repository files

- [x] Preserve the existing root `LICENSE` (MIT) without modification.
- [x] Add `THIRD_PARTY_NOTICES.md`.
- [x] Add `THIRD_PARTY_SOURCES.md`.
- [x] Add `DEPENDENCY_SNAPSHOT.md`.
- [x] Add `LICENSES/` with standard license texts and upstream references.
- [ ] Download the exact OpenCV 4.14.0.94 `LICENSE-3RD-PARTY.txt` from the immutable upstream commit and add it as `LICENSES/OpenCV-LICENSE-3RD-PARTY.txt`.

## Qt / PySide6 — release gate

- [ ] Confirm the license of every Qt module actually collected by PyInstaller for Windows, Linux x86_64/ARM64, macOS Intel/Apple Silicon.
- [ ] Provide the complete corresponding source for the exact Qt 6.11.3 libraries, including relevant patches/build configuration, or a legally sufficient written offer.
- [ ] Provide the LGPLv3 text and clear acknowledgement of Qt/PySide6.
- [ ] Establish and document a mechanism allowing recipients to replace/modify/relink the LGPL Qt libraries and run the relinked application, including any required installation information.
- [ ] Have the `--onefile` extraction/bundling/relinking mechanism reviewed against LGPLv3. Do not assume onefile automatically meets this condition.

Qt's official obligations: https://www.qt.io/development/open-source-lgpl-obligations

## FFmpeg inside PyAV — release gate

- [ ] Identify the exact `pyav-ffmpeg` package/build revision and FFmpeg configuration used in each PyAV 19.0.2 wheel included in the release.
- [ ] Determine whether `--enable-gpl` or GPL-licensed components (including x264/x265) are present in those exact binaries.
- [ ] If the FFmpeg build is GPL, assess the license obligations for the application distributed with those libraries before redistributing. A MIT notice alone is not a substitute for GPL compliance.
- [ ] Provide the matching FFmpeg source and required notices if redistribution proceeds under LGPL/GPL terms.

FFmpeg official legal guidance: https://www.ffmpeg.org/legal.html
PyAV-FFmpeg builds: https://github.com/PyAV-Org/pyav-ffmpeg

## OpenCV / NumPy / cryptography and other native payloads

- [ ] Include OpenCV's exact third-party notice file for 4.14.0.94.
- [ ] Inspect each platform wheel for bundled native libraries and include their licenses/notices.
- [ ] Record the exact NumPy/OpenBLAS/libgfortran contents for every target.
- [ ] Record the exact OpenSSL/native backend contents bundled by cryptography/keyring on each target.
- [ ] Include all notices with each binary release (not only in the Git repository) in a `licenses/` directory or adjacent `THIRD_PARTY_NOTICES.md`/`LICENSES` bundle.

## Release process

For each version, generate a fresh SBOM and dependency inventory from the actual build environment, then inspect the native libraries in each frozen artifact. The current dependency requirements contain ranges for OpenCV, NumPy, keyring, and cryptography, so today's version table must not be reused blindly for future releases.

## Legal scope

This checklist is a technical compliance aid, not legal advice or a legal opinion. It does not certify the legality of any specific binary. The exact PyInstaller packaging/relinking arrangement for Qt and the exact FFmpeg wheel configuration are material unresolved items. Obtain specialist review before making a definitive claim of full compliance.
