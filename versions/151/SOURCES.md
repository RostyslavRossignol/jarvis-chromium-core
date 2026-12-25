# Core 151

| Part | Taken from |
|---|---|
| Chromium | `151.0.7922.173`, Google's lite tarball |
| `patches/fury/` | furyteamtop/fury-antidetect-browser `core/patches` at `a98ff87` (its series for 153.0.8010.37), 28 patches |
| `patches/ungoogled-chromium/windows/`, `downloads.ini` | ungoogled-software/ungoogled-chromium-windows `151.0.7922.173-1.1` (for 151.0.7922.173), 18 build-only patches, unmodified |
| `patches/ungoogled-chromium/core/` | ungoogled-software/ungoogled-chromium `151.0.7922.173`, 1 build-only patch(es), unmodified |
| `flags.windows.gn` | that tag's `flags.windows.gn` plus the build-only flags of ungoogled-chromium `flags.gn` |
| `patches/jarvis/` | this repository |

## Ported from core 153

Fury has no series for 151. `patches/fury/` and `patches/jarvis/` are those of core 153, laid over the sources of 151.0.7922.173 by `tools/port_series.py 151 153 --save`: 29 Fury patches. Where a hunk had to be put by hand, or this version calls a thing by another name, `tools/port_edits.py` says what and why; `tools/check_series.py 151` finds no failed hunk and no fuzz.

Left out:

- `0302-devtools-lock`, `0303-data-export-lock`: launch restrictions of Fury's own, which Jarvis Browser does not use.
- `0083-last-modified-timezone`: up to 152 `document.lastModified` is written by ICU, whose zone `0080` sets.

Differences by hand:

- `jarvis/0010`: a line of `tools/metrics/BUILD.gn` as 152 has it, or `gn gen` stops outside a git checkout.
