# Security Policy

## Supported Versions

Security fixes are applied to the active development branch:

| Branch / Version | Supported |
|---|---|
| `main` | Yes |

## Reporting a Vulnerability

Please **do not** report security vulnerabilities through public GitHub issues.

Instead, report them privately via [GitHub Security Advisories](https://github.com/vinvonio/video-analyzer/security/advisories/new). Include:

- Affected file(s) and skill (`video-style-blueprint` or `video-recreator`)
- Steps or minimal inputs to reproduce the issue
- Potential impact (for example, arbitrary command/filter injection, path traversal, or unsafe HTML/JS evaluation)

We aim to acknowledge reports as and when we get to them and coordinate a fix before public disclosure.

## Security Considerations for Users

- **Untrusted media & subtitles:** `video_evidence.py`, `measure.py`, `render.py`, `audio_curve.py`, and `verify.py` invoke `ffmpeg`, `ffprobe`, and `tesseract` on local input paths. Only run these tools on media files from trusted sources.
- **Generated HTML/JS projects:** `render.py` opens `index.html` in headless Playwright Chromium. Review third-party `style.js`, `content.js`, and `scenes.js` files before rendering untrusted projects locally.
