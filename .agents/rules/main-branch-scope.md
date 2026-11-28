---
description: |
  Enforces strict single-branch scope on the main branch of yt-dlp-gui-app. Use this rule for all development, testing, auditing, and CI tasks on main to ensure work remains strictly confined to the source-cloned Python application on main without referencing, inspecting, or interacting with any other branch.
---

# Strict Single-Branch Scope Policy (`main`)

- **Operate strictly on `main`:** All edits, tests, audits, commits, workflows, and pushes in this workspace are strictly scoped to the `main` branch.
- **Never reference, inspect, fetch, checkout, diff, or compare any other branch:** Treat `main` as the sole authoritative branch for this repository's source-cloned/runnable Python application.
- **Source-only Python application scope:** Keep `.github/workflows/build-and-test.yml` and all project configuration strictly limited to running and testing the Python source application on `branches: [ main ]`.
- **Headless GUI testing via GitHub Actions:** Do not install X11, OpenGL, `PySide6`, or `pytest-qt` or run GUI `pytest` suites locally inside a headless cloud sandbox. Push changes to `main` (or a PR targeting `main`) and verify that both `Build & Test (ubuntu-latest)` and `Build & Test (windows-latest)` pass in `.github/workflows/build-and-test.yml`.
