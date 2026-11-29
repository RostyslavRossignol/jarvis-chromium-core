# jarvis-chromium-core

The browser core of Jarvis Browser: **Chromium for Windows x64, built from Google's source tarball with the Fury
fingerprint patch series**, on GitHub-hosted runners, in the open.

| | |
|---|---|
| Chromium | `158.0.8127.89` — Google's lite tarball, sha256 checked against Google's published `.hashes` |
| Fingerprint series | [Fury](https://github.com/furyteamtop/fury-antidetect-browser) `core/patches` at `0f4644c`, 48 patches, BSD-3-Clause |
| Windows build tooling | [ungoogled-chromium-windows](https://github.com/ungoogled-software/ungoogled-chromium-windows) `158.0.8127.88-1.1`: toolchain list, CI scheme and 20 build-only patches, BSD-3-Clause |
| Own patches | `patches/jarvis/` |

Nothing else is changed: no ungoogled-chromium patch set, no domain substitution, no binary pruning. Flags that change
what pages can observe are left at Chromium's defaults, so the core differs from Chrome only where the fingerprint series
makes it differ.

## Build

`.github/workflows/build.yml` runs on a tag push or by hand. Each of up to 16 stages builds for 3.5 hours and hands the
tree to the next as an artifact; the last one publishes `jarvis-chromium-core_<version>-<revision>_windows_x64.zip`
with its `.sha256`.

Locally on Windows (Visual Studio 2022 with C++, Windows SDK 10.0.28000, Python 3.12, 7-Zip, about 150 GB free):

    pip install httplib2==0.22.0 clang==21.1.7
    python build.py

## Status

- The builds are **not code-signed**. Windows Smart App Control and SmartScreen treat them as unknown software.
- The fingerprint series was checked against Google's tarball before the first build: all 48 patches apply exactly.

## Licenses

Chromium is BSD-3-Clause (its own `LICENSE`). The Fury patch series is BSD-3-Clause (`patches/fury/LICENSE`,
`patches/fury/NOTICE.fury`). The files taken from ungoogled-chromium and ungoogled-chromium-windows are BSD-3-Clause
(`ungoogled-chromium/LICENSE`, `LICENSE.ungoogled-chromium-windows`) and keep their headers. Everything else here is
BSD-3-Clause (`LICENSE`). See `NOTICE`.

"Chrome", "Chromium" and "Widevine" are trademarks of Google LLC. This project is not affiliated with Google, with the
Fury project or with ungoogled-chromium.
