#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Copyright (c) 2018 The ungoogled-chromium Authors. All rights reserved.
# Copyright (c) 2026 The Jarvis Browser Authors.
# Use of this source code is governed by a BSD-style license that can be
# found in the LICENSE file.
"""
Zips the built core by Chromium's own chrome/tools/build/win/FILES.cfg (adapted from ungoogled-chromium-windows
package.py, BSD-3): no installer, and a SHA256SUMS line next to the zip.
"""

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'ungoogled-chromium' / 'utils'))
import filescfg
from _common import ENCODING, get_chromium_version
sys.path.pop(0)


def main():
    """Entrypoint"""
    root = Path(__file__).resolve().parent
    build_outputs = root / 'build' / 'src' / 'out' / 'Default'
    revision = (root / 'revision.txt').read_text(encoding=ENCODING).strip()
    name = 'jarvis-chromium-core_{}-{}_windows_x64.zip'.format(get_chromium_version(), revision)
    output = root / 'build' / name

    timestamp = None
    try:
        timestamp = int((root / 'build' / 'src' / 'build' / 'util' / 'LASTCHANGE.committime').read_text().strip())
    except (FileNotFoundError, ValueError):
        pass

    files = filescfg.filescfg_generator(root / 'build' / 'src' / 'chrome' / 'tools' / 'build' / 'win' / 'FILES.cfg',
                                        build_outputs, '64bit', set())
    filescfg.create_archive(files, tuple(), build_outputs, output, timestamp)

    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    (root / 'build' / (name + '.sha256')).write_text('{}  {}\n'.format(digest, name), encoding=ENCODING)
    print('{}  {}'.format(digest, name))


if __name__ == '__main__':
    main()
