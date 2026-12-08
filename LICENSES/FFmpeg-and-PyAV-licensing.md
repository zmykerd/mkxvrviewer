# FFmpeg bundled through PyAV and OpenCV

## OpenCV wheel

The OpenCV Python wheel project states that its wheels ship with FFmpeg
licensed under LGPLv2.1. The exact component notices are in the upstream
`LICENSE-3RD-PARTY.txt` file linked in this directory.

## PyAV wheel

PyAV's Python binding source is BSD-3-Clause. This does **not** by itself
settle the license of FFmpeg shared libraries bundled in the PyAV wheel.
The PyAV-FFmpeg project publishes binary FFmpeg builds. Its FFmpeg 9.0.2
build recipe lists x264 and x265 among enabled packages. FFmpeg's official
legal page says optional GPL-covered components make the resulting FFmpeg
build GPL (GPLv2 or later), rather than LGPL-only.

The exact FFmpeg build configuration associated with the specific PyAV 19.0.2
wheel used in each XVR Viewer release must be established from that wheel's
metadata/source build record before a definitive classification is made.
Do not assume the BSD license of the PyAV Python bindings covers bundled
FFmpeg or its optional libraries.

Official references:

- FFmpeg legal/licensing guidance: <https://www.ffmpeg.org/legal.html>
- PyAV 19.0.2 source and changelog: <https://github.com/PyAV-Org/PyAV/tree/v19.0.2>
- PyAV 19.0.2 PyPI release: <https://pypi.org/project/av/19.0.2/>
- PyAV-FFmpeg build recipes: <https://github.com/PyAV-Org/pyav-ffmpeg>
- PyAV-FFmpeg 9.0.2 releases: <https://github.com/PyAV-Org/pyav-ffmpeg/releases>

**Release gate:** inspect the exact FFmpeg configuration/build recipe for each
wheel and determine whether GPL components are enabled. If they are, the
redistribution obligations for GPL FFmpeg and the combined packaged program
must be assessed before publishing the binaries. A notice file does not cure
a license incompatibility.
