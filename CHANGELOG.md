# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- Repository documentation and community health files (`README.md`, `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `CHANGELOG.md`, `LICENSE`).
- Dependency and tooling configuration (`requirements.txt`, `requirements-optional.txt`, `pyproject.toml`, `.gitignore`, `.gitattributes`, `.editorconfig`).
- GitHub issue templates, pull request template, and CI workflow (`.github/`).

## [Initial Suite] - 2026-12-10

### Added
- **`video-style-blueprint` skill:** Analysis protocol, Blueprint Schema `v1.0.0`, 13 format playbooks, live-verified recreation routing rules, and analysis scripts (`env_check.py`, `video_evidence.py`, `measure.py`).
- **`video-recreator` skill:** Format-adaptive recreation workflow, deterministic `engine.js` and `recipes.js` runtime, starter project template, RGBA overlay compositing, offline SFX synthesis (`make_sfx.py`), audio curve extraction (`audio_curve.py`), project scaffolder (`scaffold.py`), Playwright-to-FFmpeg renderer (`render.py`), and blueprint verifier (`verify.py`).
