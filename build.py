#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# Copyright (c) 2019 The ungoogled-chromium Authors. All rights reserved.
# Copyright (c) 2026 The Jarvis Browser Authors.
# Use of this source code is governed by a BSD-style license that can be
# found in the LICENSE file.
"""
Builds the Jarvis Chromium core for Windows x64.

Adapted from ungoogled-chromium-windows 158.0.8127.88-1.1 build.py (BSD-3). What differs:
  * the source is always Google's own lite tarball of ungoogled-chromium/chromium_version.txt, its sha256 checked
    against Google's published .hashes;
  * the patches are patches/series: the Fury fingerprint series, the Windows build fixes of ungoogled-chromium-windows
    that do not change the browser's behaviour, and Jarvis's own -- not ungoogled-chromium's patch set;
  * no domain substitution and no binary pruning: the browser is Chromium plus the fingerprint series, nothing removed;
  * the build target is `chrome` (no installer); package.py zips it by Chromium's own FILES.cfg.
The toolchain (LLVM, Rust, Node, Go, ninja, ...) is ungoogled-chromium-windows's downloads.ini, unchanged.
"""

import sys
import time
import argparse
import os
import shutil
import subprocess
import ctypes
import importlib.util
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / 'ungoogled-chromium' / 'utils'))
import downloads
import patches
from _common import ENCODING, USE_REGISTRY, ExtractorEnum, get_logger
sys.path.pop(0)

_ROOT_DIR = Path(__file__).resolve().parent
_PATCH_BIN_RELPATH = Path('third_party/git/usr/bin/patch.exe')
_BUILD_TIMEOUT_EXIT_CODE = 124


class _BuildTimeout(Exception):
    """Raised when the CI build time limit is reached."""


def _get_vcvars_path(name='64'):
    """Returns the path to the corresponding vcvars*.bat path"""
    vswhere_exe = '%ProgramFiles(x86)%\\Microsoft Visual Studio\\Installer\\vswhere.exe'
    result = subprocess.run(
        '"{}" -products * -prerelease -latest -property installationPath'.format(vswhere_exe),
        shell=True,
        check=True,
        stdout=subprocess.PIPE,
        universal_newlines=True)
    vcvars_path = Path(result.stdout.strip(), 'VC/Auxiliary/Build/vcvars{}.bat'.format(name))
    if not vcvars_path.exists():
        raise RuntimeError(
            'Could not find vcvars batch script in expected location: {}'.format(vcvars_path))
    return vcvars_path


def _run_build_process(*args, **kwargs):
    """Runs the subprocess with the correct environment variables for building"""
    cmd_input = ['call "%s" >nul' % _get_vcvars_path()]
    cmd_input.append('set DEPOT_TOOLS_WIN_TOOLCHAIN=0')
    cmd_input.append(' '.join(map('"{}"'.format, args)))
    cmd_input.append('exit\n')
    subprocess.run(('cmd.exe', '/k'),
                   input='\n'.join(cmd_input),
                   check=True,
                   encoding=ENCODING,
                   **kwargs)


def _run_build_process_timeout(*args, timeout):
    """Runs the build with a time limit; on expiry it is interrupted so the stage can save its state."""
    cmd_input = ['call "%s" >nul' % _get_vcvars_path()]
    cmd_input.append('set DEPOT_TOOLS_WIN_TOOLCHAIN=0')
    cmd_input.append(' '.join(map('"{}"'.format, args)))
    cmd_input.append('exit\n')
    with subprocess.Popen(('cmd.exe', '/k'), encoding=ENCODING, stdin=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NEW_PROCESS_GROUP) as proc:
        proc.stdin.write('\n'.join(cmd_input))
        proc.stdin.close()
        try:
            proc.wait(timeout)
            if proc.returncode != 0:
                raise RuntimeError('Build failed!')
        except subprocess.TimeoutExpired:
            print('Sending keyboard interrupt')
            for _ in range(3):
                ctypes.windll.kernel32.GenerateConsoleCtrlEvent(1, proc.pid)
                time.sleep(1)
            try:
                proc.wait(10)
            except:  # pylint: disable=bare-except
                proc.kill()
            raise _BuildTimeout


def _make_tmp_paths():
    """Creates TMP and TEMP variable dirs so ninja won't fail"""
    for name in ('TMP', 'TEMP'):
        tmp_path = Path(os.environ[name])
        if not tmp_path.exists():
            tmp_path.mkdir()


def _fetch_pgo_profile(source_tree):
    """The lite tarball carries only the Linux PGO profile; the one chrome/build/win64.pgo.txt names comes from Google's public
    chromium-optimization-profiles bucket (what tools/update_pgo_profiles.py fetches with gsutil), over HTTPS."""
    name = (source_tree / 'chrome' / 'build' / 'win64.pgo.txt').read_text(encoding=ENCODING).strip()
    target = source_tree / 'chrome' / 'build' / 'pgo_profiles' / name
    if target.exists():
        return
    url = 'https://storage.googleapis.com/chromium-optimization-profiles/pgo_profiles/' + name
    get_logger().info('Downloading the Windows PGO profile %s ...', name)
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix('.partial')
    with urllib.request.urlopen(url, timeout=600) as response, open(partial, 'wb') as out:  # no Accept-Encoding: plain bytes
        shutil.copyfileobj(response, out)
    if partial.stat().st_size < 10 * 1024 * 1024:
        raise RuntimeError('The PGO profile is implausibly small: {} bytes'.format(partial.stat().st_size))
    partial.replace(target)


def _check_and_unpack(download_info, downloads_cache, source_tree, extractors, ssl_off):
    downloads.retrieve_downloads(download_info, downloads_cache, None, True, ssl_off)
    try:
        downloads.check_downloads(download_info, downloads_cache, None)
    except downloads.HashMismatchError as exc:
        get_logger().error('File checksum does not match: %s', exc)
        sys.exit(1)
    downloads.unpack_downloads(download_info, downloads_cache, None, source_tree, extractors)


def main():
    """CLI Entrypoint"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--disable-ssl-verification', action='store_true',
                        help='Disables SSL verification for downloading')
    parser.add_argument('--7z-path', dest='sevenz_path', default=USE_REGISTRY,
                        help='Command or path to 7-Zip\'s "7z" binary. Default: %(default)s')
    parser.add_argument('--winrar-path', dest='winrar_path', default=USE_REGISTRY,
                        help='Command or path to WinRAR\'s "winrar.exe" binary. Default: %(default)s')
    parser.add_argument('-j', type=int, dest='thread_count', help='Number of CPU threads to use for compiling')
    parser.add_argument('--ci', action='store_true')
    args = parser.parse_args()

    source_tree = _ROOT_DIR / 'build' / 'src'
    downloads_cache = _ROOT_DIR / 'build' / 'download_cache'
    extractors = {
        ExtractorEnum.SEVENZIP: args.sevenz_path,
        ExtractorEnum.WINRAR: args.winrar_path,
    }

    if not args.ci or not (source_tree / 'BUILD.gn').exists():
        source_tree.mkdir(parents=True, exist_ok=True)
        downloads_cache.mkdir(parents=True, exist_ok=True)
        _make_tmp_paths()

        get_logger().info('Downloading and unpacking the Chromium tarball (sha256 checked against Google\'s .hashes)...')
        _check_and_unpack(downloads.DownloadInfo([_ROOT_DIR / 'ungoogled-chromium' / 'downloads.ini']),
                          downloads_cache, source_tree, extractors, args.disable_ssl_verification)

        _fetch_pgo_profile(source_tree)

        # Directories the Windows downloads replace wholesale.
        for stale in (source_tree / 'third_party' / 'microsoft_dxheaders' / 'src',
                      source_tree / 'third_party' / 'devtools-frontend' / 'src' / 'third_party' / 'esbuild'):
            if stale.exists():
                shutil.rmtree(stale)
            stale.mkdir(parents=True)
        get_logger().info('Downloading and unpacking the Windows build tools...')
        _check_and_unpack(downloads.DownloadInfo([_ROOT_DIR / 'downloads.ini']),
                          downloads_cache, source_tree, extractors, args.disable_ssl_verification)

        get_logger().info('Applying patches/series...')
        patches.apply_patches(
            patches.generate_patches_from_series(_ROOT_DIR / 'patches', resolve=True),
            source_tree,
            patch_bin_path=(source_tree / _PATCH_BIN_RELPATH))

    # Assemble the Rust toolchain from the downloaded nightly (as ungoogled-chromium-windows does).
    rust_dir_dst = source_tree / 'third_party' / 'rust-toolchain'
    rust_dir_src64 = source_tree / 'third_party' / 'rust-toolchain-x64'
    rust_dir_src86 = source_tree / 'third_party' / 'rust-toolchain-x86'
    rust_dir_srcarm = source_tree / 'third_party' / 'rust-toolchain-arm'
    rust_dir_src64_dev = source_tree / 'third_party' / 'rust-toolchain-x64-dev'
    rust_flag_file = rust_dir_dst / 'INSTALLED_VERSION'
    if not args.ci or not rust_flag_file.exists():
        host_64bit = sys.maxsize > 2**32
        for rust_dir_src in (rust_dir_src64, rust_dir_src86, rust_dir_srcarm):
            for dir_to_copy in ('bin', 'lib'):
                if dir_to_copy == 'bin' and host_64bit != (rust_dir_src == rust_dir_src64):
                    continue
                target_dir = rust_dir_dst / dir_to_copy
                target_dir.mkdir(parents=True, exist_ok=True)
                for cp_src in rust_dir_src.glob(f'*/{dir_to_copy}/*'):
                    cp_dst = target_dir / cp_src.name
                    if cp_src.is_dir():
                        shutil.copytree(cp_src, cp_dst, dirs_exist_ok=True)
                    else:
                        shutil.copy2(cp_src, cp_dst)
        for cp_src in rust_dir_src64_dev.glob('*/lib/*'):
            shutil.copytree(cp_src, rust_dir_dst / 'lib' / cp_src.name, dirs_exist_ok=True)
        with open(rust_flag_file, 'w') as flag:
            subprocess.run([rust_dir_src64 / 'rustc' / 'bin' / 'rustc.exe', '--version'], stdout=flag, check=True)

    if not args.ci or not (source_tree / 'out/Default').exists():
        (source_tree / 'out/Default').mkdir(parents=True)
        gn_flags = (_ROOT_DIR / 'flags.windows.gn').read_text(encoding=ENCODING)
        clang_spec = importlib.util.find_spec('clang')
        if clang_spec is None or not clang_spec.submodule_search_locations:
            get_logger().error('Python clang bindings not found. Install them with: pip install clang')
            sys.exit(1)
        libclang_so = source_tree / 'third_party' / 'llvm-build' / 'Release+Asserts' / 'bin' / 'libclang.dll'
        libclang_bindings_dir = Path(list(clang_spec.submodule_search_locations)[0]).parent
        gn_flags += f'\nv8_metagen_libclang_so="{libclang_so.resolve().as_posix()}"\n'
        gn_flags += f'v8_metagen_libclang_bindings_dir="{libclang_bindings_dir.resolve().as_posix()}"\n'
        (source_tree / 'out/Default/args.gn').write_text(gn_flags, encoding=ENCODING)

    os.chdir(source_tree)

    if not args.ci or not os.path.exists('out\\Default\\gn.exe'):
        _run_build_process(sys.executable, 'tools\\gn\\bootstrap\\bootstrap.py', '-o', 'out\\Default\\gn.exe',
                           '--skip-generate-buildfiles')
        _run_build_process('out\\Default\\gn.exe', 'gen', 'out\\Default', '--fail-on-unused-args')

    if not args.ci or not os.path.exists('third_party\\rust-toolchain\\bin\\bindgen.exe'):
        _run_build_process(sys.executable, 'tools\\rust\\build_bindgen.py', '--skip-test')

    # Crubit's cc_bindings_from_rs (rust_crubit_root in flags.windows.gn), built from the downloaded sources.
    crubit_root = Path('third_party', 'rust-toolchain', 'crubit')
    crubit_exe = crubit_root / 'bin' / 'cc_bindings_from_rs.exe'
    if not args.ci or not crubit_exe.exists():
        rust_bin = Path('third_party', 'rust-toolchain', 'bin').resolve()
        crubit_target = Path('out', 'crubit').resolve()
        crubit_env = dict(os.environ)
        crubit_env['RUSTC'] = str(rust_bin / 'rustc.exe')
        crubit_env['CARGO_HOME'] = str(crubit_target / 'cargo_home')
        crubit_env['RUSTFLAGS'] = '-Ctarget-feature=+crt-static'
        _run_build_process(
            str(rust_bin / 'cargo.exe'), 'build', '--release', '--locked',
            '-p', 'cc_bindings_from_rs', '--bin', 'cc_bindings_from_rs',
            '--manifest-path', str((crubit_root / 'lib' / 'third_party' / 'crubit' / 'Cargo.toml').resolve()),
            '--target-dir', str(crubit_target),
            env=crubit_env)
        crubit_exe.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(crubit_target / 'release' / 'cc_bindings_from_rs.exe', crubit_exe)
        for dll in rust_bin.glob('*.dll'):
            shutil.copy2(dll, crubit_exe.parent / dll.name)
        subprocess.run([str(crubit_exe), '--help'], stdout=subprocess.DEVNULL, check=True)

    ninja_commandline = ['third_party\\ninja\\ninja.exe']
    if args.thread_count is not None:
        ninja_commandline += ['-j', str(args.thread_count)]
    ninja_commandline += ['-C', 'out\\Default', 'chrome']

    if args.ci:
        _run_build_process_timeout(*ninja_commandline, timeout=3.5 * 60 * 60)
        os.chdir(_ROOT_DIR)
        subprocess.run([sys.executable, 'package.py'], check=True)
    else:
        _run_build_process(*ninja_commandline)


if __name__ == '__main__':
    try:
        main()
    except _BuildTimeout:
        sys.exit(_BUILD_TIMEOUT_EXIT_CODE)
