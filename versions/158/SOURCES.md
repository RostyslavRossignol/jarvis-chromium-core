# Core 158

| Part | Taken from |
|---|---|
| Chromium | `158.0.8127.89`, Google's lite tarball |
| `patches/fury/` | furyteamtop/fury-antidetect-browser `core/patches` at `4971227` (its series for 158.0.8127.89), 52 patches |
| `patches/ungoogled-chromium/windows/`, `downloads.ini` | ungoogled-software/ungoogled-chromium-windows `158.0.8127.88-1.1` (for 158.0.8127.88), 20 build-only patches, unmodified |
| `flags.windows.gn` | that tag's `flags.windows.gn` plus the build-only flags of ungoogled-chromium `flags.gn` |
| `patches/jarvis/` | this repository |
