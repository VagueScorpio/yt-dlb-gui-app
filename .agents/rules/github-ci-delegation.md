---
description: |
  Delegates all PySide6/Qt headless GUI tests (QT_QPA_PLATFORM=offscreen pytest) and PyInstaller binary builds (.spec files) to GitHub Actions CI across Linux and Windows runners. Use this rule whenever verifying GUI changes, checking PyInstaller bundle exclusions, or preparing a Pull Request for merge in a cloud sandbox where X11, OpenGL, PySide6, and desktop build dependencies are absent or should not be installed locally.
---

# GUI Testing & PyInstaller Build Policy

- **Never run `pytest` (for GUI/Qt tests) or `pyinstaller` locally** inside this sandbox/cloud container. Do not install X11, OpenGL, `PySide6`, `pytest-qt`, or `pyinstaller` in the local environment to verify GUI changes.
- **Delegate verification to GitHub Actions:** All `QT_QPA_PLATFORM=offscreen pytest` suites and `PyInstaller` `.spec` builds are executed automatically on GitHub's Linux and Windows runners via `.github/workflows/build-and-test.yml`.
- **Pre-merge workflow:**
  1. Ensure `.github/workflows/build-and-test.yml` exists on the active feature branch (if missing, create or merge it from `main`).
  2. Commit and push all code, test, and `.spec` changes to the remote feature branch on GitHub.
  3. If `gh` CLI is authenticated, run `gh pr checks --watch` (or `gh run watch`) to monitor the `ubuntu-latest` and `windows-latest` jobs.
  4. If `gh` CLI is unavailable, **pause before merging** and ask the user to confirm that the GitHub Actions checks passed on the Pull Request.
- **Never merge a PR** into `main` until both Linux and Windows GitHub Actions verification jobs pass.
