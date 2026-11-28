---
description: |
  Enforces strict single-branch isolation for standalone-exe and delegates all PySide6/Qt headless GUI tests (QT_QPA_PLATFORM=offscreen pytest) and PyInstaller binary builds (.spec files) to GitHub Actions CI across Linux and Windows runners.
---
# GUI Testing & PyInstaller Build Policy (`standalone-exe`)
- **Single-branch scope:** This branch (`standalone-exe`) is exclusively for the standalone PySide6 + PyInstaller executable. Operate strictly within `standalone-exe` at all times.
- **No cross-branch actions or references:** Never check out, inspect, reference, compare against, or ask to merge/apply fixes to any other branch.
- **Never run `pytest` (for GUI/Qt tests) or `pyinstaller` locally** inside this sandbox/cloud container. Do not install X11, OpenGL, `PySide6`, `pytest-qt`, or `pyinstaller` in the local environment to verify GUI changes.
- **Delegate verification to GitHub Actions:** All `QT_QPA_PLATFORM=offscreen pytest` suites and `PyInstaller` `.spec` builds are executed automatically on GitHub's Linux and Windows runners via `.github/workflows/build-and-test.yml` whenever commits are pushed to `standalone-exe`.
- **Verification workflow:**
  1. Ensure `.github/workflows/build-and-test.yml` exists on `standalone-exe` and targets `branches: [ standalone-exe ]`.
  2. Commit and push all code, test, and `.spec` changes strictly to `standalone-exe` on GitHub.
  3. If `gh` CLI is authenticated, run `gh run watch` (or `gh run list --branch standalone-exe --limit 1`) to monitor the `ubuntu-latest` and `windows-latest` jobs.
  4. If `gh` CLI is unavailable, **pause before finalizing** and ask the user to confirm that the GitHub Actions checks passed on `standalone-exe`.
