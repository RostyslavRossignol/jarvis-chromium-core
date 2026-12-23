# Core 159

| Part | Taken from |
|---|---|
| Chromium | `159.0.8154.113`, Google's lite tarball |
| `patches/fury/` | furyteamtop/fury-antidetect-browser `core/patches` at `748657e` (its series for 159.0.8154.59), 52 patches |
| `patches/ungoogled-chromium/windows/`, `downloads.ini` | ungoogled-software/ungoogled-chromium-windows `159.0.8154.112-1.1` (for 159.0.8154.112), 20 build-only patches, unmodified |
| `flags.windows.gn` | that tag's `flags.windows.gn` plus the build-only flags of ungoogled-chromium `flags.gn` |
| `patches/jarvis/` | this repository |
