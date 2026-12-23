# Core 155

| Part | Taken from |
|---|---|
| Chromium | `155.0.8059.86`, Google's lite tarball |
| `patches/fury/` | furyteamtop/fury-antidetect-browser `core/patches` at `3d73f83` (its series for 155.0.8059.39), 37 patches |
| `patches/ungoogled-chromium/windows/`, `downloads.ini` | ungoogled-software/ungoogled-chromium-windows `155.0.8059.84-1.1` (for 155.0.8059.84), 21 build-only patches, unmodified |
| `flags.windows.gn` | that tag's `flags.windows.gn` plus the build-only flags of ungoogled-chromium `flags.gn` |
| `patches/jarvis/` | this repository |
