#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Copyright (c) 2018 The ungoogled-chromium Authors. All rights reserved.
# Copyright (c) 2026 The Jarvis Browser Authors.
# Use of this source code is governed by a BSD-style license that can be
# found in the LICENSE file.
"""
Zips the built core by Chromium's own chrome/tools/build/win/FILES.cfg (adapted from ungoogled-chromium-windows
package.py, BSD-3): no installer, a SHA256SUMS line next to the zip, and jarvis-core.json -- the version, the revision
and the capabilities the core's Jarvis patches declare -- inside the zip next to chrome.exe and beside it.

    python package.py <major>
"""

import hashlib
import json
import sys
from pathlib import Path

import core_version


def main():
    """Entrypoint"""
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    core = core_version.Core(sys.argv[1])
    core.activate()
    sys.path.insert(0, str(Path(__file__).resolve().parent / 'ungoogled-chromium' / 'utils'))
    import filescfg  # pylint: disable=import-outside-toplevel
    from _common import ENCODING  # pylint: disable=import-outside-toplevel
    sys.path.pop(0)

    root = Path(__file__).resolve().parent
    build_outputs = root / 'build' / 'src' / 'out' / 'Default'
    built = '.'.join(line.split('=')[1] for line in
                     (root / 'build' / 'src' / 'chrome' / 'VERSION').read_text(encoding=ENCODING).split())
    if built != core.version:
        raise SystemExit('build/src is Chromium {}, not {}'.format(built, core.version))
    name = core.package_name
    output = root / 'build' / name

    timestamp = None
    try:
        timestamp = int((root / 'build' / 'src' / 'build' / 'util' / 'LASTCHANGE.committime').read_text().strip())
    except (FileNotFoundError, ValueError):
        pass

    files = filescfg.filescfg_generator(root / 'build' / 'src' / 'chrome' / 'tools' / 'build' / 'win' / 'FILES.cfg',
                                        build_outputs, '64bit', set())
    # What this core is and can do, for Jarvis's Core: next to chrome.exe as jarvis-core.json, and beside the package.
    manifest = json.dumps(core.manifest(), indent=2) + '\n'
    inside = root / 'build' / 'jarvis-core.json'
    inside.write_text(manifest, encoding=ENCODING)
    (root / 'build' / (name[:-len('.zip')] + '.json')).write_text(manifest, encoding=ENCODING)

    filescfg.create_archive(files, (inside,), build_outputs, output, timestamp)

    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    (root / 'build' / (name + '.sha256')).write_text('{}  {}\n'.format(digest, name), encoding=ENCODING)
    print('{}  {}'.format(digest, name))


if __name__ == '__main__':
    main()
