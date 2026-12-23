# -*- coding: utf-8 -*-

# Copyright (c) 2026 The Jarvis Browser Authors.
# Use of this source code is governed by a BSD-style license that can be
# found in the LICENSE file.
"""
Which core is being built. One branch holds every supported Chrome major under versions/<major>/:

    chromium_version.txt   the exact Chromium version of Google's tarball
    revision.txt           our revision of that core (the -N of the package and of the release tag)
    downloads.ini          the Windows toolchain, ungoogled-chromium-windows's for that version
    flags.windows.gn       gn args
    patches/series         the patches in order, and patches/{fury,ungoogled-chromium,jarvis}/ they name
                           (a Jarvis patch states what it adds in a header line `# Capability: <name>`)
    SOURCES.md             where each part was taken from

build.py, package.py and tools/check_series.py take the major as their first argument.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSIONS = ROOT / 'versions'


class Core:
    """The files of one versions/<major>."""

    def __init__(self, major):
        major = str(major).strip()
        self.dir = VERSIONS / major
        if not re.fullmatch(r'\d+', major) or not self.dir.is_dir():
            raise SystemExit('No such core: versions/{} (there are: {})'.format(major, ', '.join(majors())))
        self.major = major
        self.version = (self.dir / 'chromium_version.txt').read_text(encoding='utf-8').strip()
        self.revision = (self.dir / 'revision.txt').read_text(encoding='utf-8').strip()
        if self.version.split('.')[0] != major:
            raise SystemExit('versions/{}/chromium_version.txt says {}'.format(major, self.version))
        self.downloads_ini = self.dir / 'downloads.ini'
        self.flags = self.dir / 'flags.windows.gn'
        self.patches = self.dir / 'patches'

    @property
    def tag(self):
        """The release tag and the package's version: <chromium version>-<revision>."""
        return '{}-{}'.format(self.version, self.revision)

    @property
    def package_name(self):
        return 'jarvis-chromium-core_{}_windows_x64.zip'.format(self.tag)

    def capabilities(self):
        """What this core can do beyond the Fury series, for Jarvis's Core to ask before it relies on it: the
        `# Capability: <name>` lines in the headers of the Jarvis patches its series applies, sorted."""
        found = set()
        for line in (self.patches / 'series').read_text(encoding='utf-8').splitlines():
            line = line.split('#')[0].strip()
            if not line.startswith('jarvis/'):
                continue
            for header in (self.patches / line).read_text(encoding='utf-8').splitlines():
                if not header.startswith('#'):
                    break
                match = re.match(r'#\s*Capability:\s*(\S+)\s*$', header)
                if match:
                    found.add(match.group(1))
        return sorted(found)

    def manifest(self):
        """jarvis-core.json: packed next to chrome.exe and published beside the package."""
        return {'chromium': self.version, 'revision': int(self.revision), 'tag': self.tag,
                'capabilities': self.capabilities()}

    def activate(self):
        """ungoogled-chromium/utils (taken unmodified) reads the version from ungoogled-chromium/chromium_version.txt when
        it is imported: write it there. Call before importing downloads or _common."""
        (ROOT / 'ungoogled-chromium' / 'chromium_version.txt').write_text(self.version + '\n', encoding='utf-8')


def majors():
    return sorted((path.name for path in VERSIONS.iterdir() if path.is_dir() and path.name.isdigit()), key=int)


def from_tag(tag):
    """The core a release tag <chromium version>-<revision> names; refuses a tag that does not match the files."""
    core = Core(tag.split('.')[0])
    if core.tag != tag:
        raise SystemExit('Tag {} is not versions/{} ({}): change chromium_version.txt and revision.txt first'.format(
            tag, core.major, core.tag))
    return core


if __name__ == '__main__':
    # python core_version.py                 -> every core: "<major> <tag>"
    # python core_version.py --tag <tag>     -> the major of a release tag (non-zero exit if it does not match)
    # python core_version.py <major>         -> that core's tag
    import sys
    if len(sys.argv) == 3 and sys.argv[1] == '--tag':
        print(from_tag(sys.argv[2]).major)
    elif len(sys.argv) == 2:
        print(Core(sys.argv[1]).tag)
    else:
        for name in majors():
            print(name, Core(name).tag)
