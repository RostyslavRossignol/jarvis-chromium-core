# Core 154

| Part | Taken from |
|---|---|
| Chromium | `154.0.8037.97`, Google's lite tarball |
| `patches/fury/` | furyteamtop/fury-antidetect-browser `core/patches` at `3d73f83` (its series for 155.0.8059.39), 37 patches |
| `patches/ungoogled-chromium/windows/`, `downloads.ini` | ungoogled-software/ungoogled-chromium-windows `154.0.8037.97-1.1` (for 154.0.8037.97), 21 build-only patches, unmodified |
| `patches/ungoogled-chromium/core/` | ungoogled-software/ungoogled-chromium `154.0.8037.97`, 1 build-only patch(es), unmodified |
| `flags.windows.gn` | that tag's `flags.windows.gn` plus the build-only flags of ungoogled-chromium `flags.gn` |
| `patches/jarvis/` | this repository |

## Ported from core 155

Fury has no series for 154. `patches/fury/` and `patches/jarvis/` are those of core 155, laid over the sources of 154.0.8037.97 by `tools/port_series.py 154 155 --save`: 41 Fury patches. Where a hunk had to be put by hand, or this version calls a thing by another name, `tools/port_edits.py` says what and why; `tools/check_series.py 154` finds no failed hunk and no fuzz.

Left out:

- `0302-devtools-lock`, `0303-data-export-lock`: launch restrictions of Fury's own, which Jarvis Browser does not use.

Differences by hand:

- `0131`: without `force_viewport_meta`, a flag of 155; here the mobile emulation turns `<meta viewport>` on itself.
- `0130`, `0132`: the same lines at another place. `0904`: the file is compiled inside `chrome/browser/ui`, so one dependency is not needed.
