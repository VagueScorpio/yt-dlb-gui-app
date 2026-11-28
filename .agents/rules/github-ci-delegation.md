---
description: |
  Delegates PySide6/Qt headless GUI tests (QT_QPA_PLATFORM=offscreen pytest) on the main source branch to GitHub Actions CI across Linux and Windows runners. Use this rule whenever verifying GUI changes or preparing changes for main in a cloud sandbox where X11, OpenGL, and PySide6 are absent or should not be installed locally.
---

# GUI Testing Policy (`main` Source Branch)

- **`main` is source-only:** This branch is exclusively for the source-cloned/runnable Python version of the application.
- **Never run GUI/Qt `pytest` locally** inside this sandbox/cloud container. Do not install X11, OpenGL, `PySide6`, or `pytest-qt` in the local environment to verify GUI changes.
- **Delegate GUI verification to GitHub Actions:** The full `QT_QPA_PLATFORM=offscreen pytest -v` suite is executed automatically on GitHub's Linux (`ubuntu-latest`) and Windows (`windows-latest`) runners via `.github/workflows/build-and-test.yml` for `branches: [ main ]`.
- **Verification workflow:**
  1. Ensure `.github/workflows/build-and-test.yml` targets `branches: [ main ]` and runs the Python source test suite.
  2. Commit and push code and test changes to GitHub.
  3. If `gh` CLI is authenticated, run `gh run watch` (or `gh pr checks --watch`) to confirm both `Build & Test (ubuntu-latest)` and `Build & Test (windows-latest)` pass.
  4. If `gh` CLI is unavailable, **pause before finalizing** and ask the user to confirm that the GitHub Actions checks passed.
