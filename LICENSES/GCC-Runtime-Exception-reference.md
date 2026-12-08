# GCC Runtime Library Exception

NumPy binary wheels may contain `libgfortran` on some platforms. NumPy's own
license documentation identifies that runtime as GPL-3.0 with the GCC Runtime
Library Exception. Exact wheel contents vary by platform.

Reference: <https://spdx.org/licenses/GCC-exception-3.1.html>

Verify each exact wheel's `.dist-info/licenses` and bundled libraries rather
than assuming every platform package contains the same files.
