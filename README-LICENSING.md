# XVR Viewer — licensing materials

This folder is an add-on documentation pack for the existing XVR Viewer repository. It does **not** modify `xvr_viewer.py`, the build script, or the GitHub Actions workflow.

## Upload to repository root

Copy these entries into the root of `mkxvrviewer`, preserving the existing `LICENSE` file byte-for-byte:

- `THIRD_PARTY_NOTICES.md`
- `THIRD_PARTY_SOURCES.md`
- `DEPENDENCY_SNAPSHOT.md`
- `DISTRIBUTION_COMPLIANCE.md`
- `SBOM.spdx.json`
- `LICENSES/` (entire directory)

The existing MIT `LICENSE` is included in this ZIP only as a reference copy; do not replace it if the repository's current copy differs or contains newer ownership details.

## Important: one file is intentionally not fabricated

`LICENSES/OpenCV-4.14-LICENSE-3RD-PARTY-DOWNLOAD.md` points to the exact upstream third-party notice for the OpenCV 4.14.0.94 wheel. Download that file from the immutable URL and save it as `LICENSES/OpenCV-LICENSE-3RD-PARTY.txt`. A different OpenCV version's notice is not an exact substitute.

## Important legal limitations

This pack is a structured inventory and source reference, not a legal clearance. In particular:

1. Qt/PySide6 LGPL compliance must include corresponding sources and a functional relinking/replacement route. PyInstaller `--onefile` requires specific analysis; adding text files alone does not satisfy this.
2. The PyAV 19.0.2 wheel bundles FFmpeg. The PyAV-FFmpeg recipe for FFmpeg 9.0.2 lists x264/x265; FFmpeg states GPL components switch the FFmpeg build to GPL. The exact wheel build flags used by each release must be confirmed.
3. Native transitive dependencies vary by OS/architecture. Generate a fresh SBOM and inspect each frozen artifact for every release.

Do not state that the whole application is MIT-only. The MIT license applies to XVR Viewer's own code; third-party components keep their own terms.
