# Third-party source code and license references

The links below point to upstream projects or versioned source locations. For copyleft components, confirm that the source version and configuration correspond exactly to the binaries distributed in each release.

## Qt / PySide6 6.11.3

- PySide6 6.11.3 PyPI metadata: https://pypi.org/project/PySide6/6.11.3/
- Qt for Python license overview: https://doc.qt.io/qtforpython-6.11/licenses.html
- Qt LGPL obligations: https://www.qt.io/development/open-source-lgpl-obligations
- Qt 6.11.3 complete source archive: https://download.qt.io/official_releases/qt/6.11/6.11.3/single/qt-everywhere-src-6.11.3.tar.xz
- PySide source repository: https://code.qt.io/cgit/pyside/pyside-setup.git/

The source archive must be the exact source corresponding to the bundled Qt libraries and the relevant patches/configuration. Qt's own LGPL guidance requires source and relinking rights; merely listing a URL in this document is not a substitute for meeting those requirements.

## OpenCV Python 4.14.0.94

- PyPI wheel page: https://pypi.org/project/opencv-python-headless/4.14.0.94/
- Upstream release commit: https://github.com/opencv/opencv-python/commit/2ba8bf6
- Exact third-party notice file: https://raw.githubusercontent.com/opencv/opencv-python/2ba8bf6/LICENSE-3RD-PARTY.txt
- OpenCV core source: https://github.com/opencv/opencv/tree/4.14.0

The exact `LICENSE-3RD-PARTY.txt` is a large file and is not embedded in this document pack. Download that exact file and include it in the repository/release. Do not substitute a notice file from a different wheel version.

## PyAV 19.0.2 and bundled FFmpeg

- PyAV 19.0.2 source tag: https://github.com/PyAV-Org/PyAV/tree/v19.0.2
- PyAV 19.0.2 license file: https://raw.githubusercontent.com/PyAV-Org/PyAV/v19.0.2/LICENSE.txt
- PyAV 19.0.2 wheel metadata/files: https://pypi.org/project/av/19.0.2/
- PyAV-FFmpeg binary build project: https://github.com/PyAV-Org/pyav-ffmpeg
- PyAV-FFmpeg releases: https://github.com/PyAV-Org/pyav-ffmpeg/releases
- FFmpeg 9.0.2 source: https://ffmpeg.org/releases/ffmpeg-9.0.2.tar.xz
- FFmpeg legal page: https://www.ffmpeg.org/legal.html
- x264 source: https://code.videolan.org/videolan/x264
- x265 source: https://bitbucket.org/multicoreware/x265_git

The PyAV Python binding's BSD license does not license the bundled FFmpeg libraries or optional codecs. Verify the exact PyAV wheel's FFmpeg build flags and source revision.

## NumPy 2.5.5

- PyPI: https://pypi.org/project/numpy/2.5.5/
- Source: https://github.com/numpy/numpy/tree/v2.5.5
- Binary dependency license notes: https://numpy.org/doc/stable/license.html
- OpenBLAS: https://github.com/OpenMathLib/OpenBLAS
- GCC Runtime Library Exception: https://spdx.org/licenses/GCC-exception-3.1.html

The exact native libraries included differ by wheel/platform. Inspect the downloaded wheel's license directory and native payload.

## cryptography 46.0.7 / OpenSSL

- PyPI: https://pypi.org/project/cryptography/46.0.7/
- Source: https://github.com/pyca/cryptography/tree/46.0.7
- OpenSSL source and licenses: https://github.com/openssl/openssl/tree/openssl-3.5.6
- OpenSSL license: https://www.openssl.org/source/license.html

## keyring 25.7.0 and backends

- PyPI: https://pypi.org/project/keyring/25.7.0/
- Source: https://github.com/jaraco/keyring/tree/v25.7.0
- SecretStorage: https://github.com/mitya57/secretstorage
- Jeepney: https://github.com/takluyver/jeepney

Resolve and record the actual transitive backend packages for each platform build.

## Pillow 12.3.0 (build-only)

- PyPI: https://pypi.org/project/pillow/12.3.0/
- Source and license: https://github.com/python-pillow/Pillow/tree/12.3.0

## PyInstaller 6.22.3 (build-only)

- PyPI: https://pypi.org/project/pyinstaller/6.22.3/
- Source and license exception: https://github.com/pyinstaller/pyinstaller/tree/v6.22.3
- License summary: https://pyinstaller.org/en/stable/license.html
