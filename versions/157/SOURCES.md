# Core 157

| Part | Taken from |
|---|---|
| Chromium | `157.0.8103.81`, Google's lite tarball |
| `patches/fury/` | furyteamtop/fury-antidetect-browser `core/patches` at `504089b` (its series for 157.0.8103.39), 39 patches |
| `patches/ungoogled-chromium/windows/`, `downloads.ini` | ungoogled-software/ungoogled-chromium-windows `157.0.8103.78-1.1` (for 157.0.8103.78), 21 build-only patches, unmodified |
| `flags.windows.gn` | that tag's `flags.windows.gn` plus the build-only flags of ungoogled-chromium `flags.gn` |
| `patches/jarvis/` | this repository |
