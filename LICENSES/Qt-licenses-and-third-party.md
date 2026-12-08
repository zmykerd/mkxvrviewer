# Qt / PySide6 license references

The dependency snapshot uses PySide6 6.11.3 and PySide6-Addons 6.11.3. The
PySide6 wheel on PyPI declares: `LGPL-3.0-only OR GPL-2.0-only OR
GPL-3.0-only`. The exact license applicable to each Qt module and bundled
third-party component must be checked against the exact Qt 6.11.3 binaries
collected into each platform build.

Official references:

- Qt obligations: <https://www.qt.io/development/open-source-lgpl-obligations>
- Qt for Python licenses: <https://doc.qt.io/qtforpython-6.11/licenses.html>
- Qt 6.11.3 source archive: <https://download.qt.io/official_releases/qt/6.11/6.11.3/single/qt-everywhere-src-6.11.3.tar.xz>
- PySide source: <https://code.qt.io/cgit/pyside/pyside-setup.git/>
- PySide6 6.11.3 PyPI metadata: <https://pypi.org/project/PySide6/6.11.3/>

Qt's published LGPL guidance requires complete corresponding source code
for the Qt libraries used, a copy of the license, acknowledgement, and a way
for users to modify/relink the libraries and run the relinked application,
including applicable installation information. A PyInstaller `--onefile`
package does not automatically prove those requirements are satisfied.
A source link and this notice alone do not satisfy the relinking requirement.

This project uses Qt via PySide6; do not describe the overall binary as MIT
only. Obtain a review of the exact onefile packaging/relinking arrangement.
