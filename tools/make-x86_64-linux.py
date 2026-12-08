#!/usr/bin/env python3
"""Regenerate x86_64-linux/sources and x86_64-linux/lists from upstream.

    python3 tools/make-x86_64-linux.py [--work DIR]

The same upstream releases as arm64-linux -- musl, LLVM's C++ runtime and
builtins, the Linux user-space headers, mbedTLS and X11 -- taken for x86-64
instead, by tools/make-arm64-linux.py's own code: this script changes only what
differs. That is musl's x86_64 files, compiler-rt's x86-64 builtins and the
kernel's x86 headers; libc++, libc++abi, libunwind, the LLVM libc headers and
mbedTLS are the same files for every architecture.

X11 is too: make-arm64-linux.py builds it natively on a Linux host and takes the
sources and generated files from that build, which have nothing of the CPU in
them. So x86_64-linux takes arm64-linux's sources/x11 and its X11 lists as they
are -- run make-arm64-linux.py first after moving X11 to a new release.

Run it on Linux, for the kernel's `make headers_install` (see
make-arm64-linux.py). The --work directory can be the one make-arm64-linux.py
used; the downloads are the same.
"""

import argparse
import importlib.util
import os
import re
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('arm64', os.path.join(HERE, 'make-arm64-linux.py'))
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)

base.ARCH = 'x86_64'
base.KERNEL_ARCH = 'x86'
ARM64 = os.path.normpath(os.path.join(HERE, '..', 'arm64-linux'))
base.OUT = os.path.normpath(os.path.join(HERE, '..', 'x86_64-linux'))
base.SRC = os.path.join(base.OUT, 'sources')
base.LISTS = os.path.join(base.OUT, 'lists')
base.CONFIG_SITE = base.CONFIG_SITE.replace(
    "Nexa's arm64-linux target: AArch64 Linux,\n// musl, statically linked.",
    "Nexa's x86_64-linux target: x86-64 Linux,\n// musl, statically linked.")
assert 'x86_64-linux' in base.CONFIG_SITE


# compiler-rt's builtins for x86-64, as its CMakeLists.txt builds them for Linux:
# x86_64_SOURCES is GENERIC_SOURCES, GENERIC_TF_SOURCES, x86_ARCH_SOURCES (the CPU
# model and the FP mode), the 80-bit long double ones and the x86_64/ files.
def build_builtins(llvm):
    B = os.path.join(llvm, 'compiler-rt', 'lib', 'builtins')
    cm = open(os.path.join(B, 'CMakeLists.txt'), encoding='utf-8').read()
    # x86_ARCH_SOURCES and the x86_64/ files are the Linux branch of the file's
    # if (NOT MSVC) / if (NOT WIN32) / if (NOT ANDROID) blocks.
    arch = ['cpu_model/x86.c', 'i386/fp_mode.c',
            'x86_64/floatdidf.c', 'x86_64/floatdisf.c', 'x86_64/floatundidf.S',
            'x86_64/floatundisf.S', 'x86_64/floatdixf.c', 'x86_64/floatundixf.S']
    for f in arch:
        assert f in cm, f
    generic = base.cmake_list(cm, 'GENERIC_SOURCES') + base.cmake_list(cm, 'GENERIC_TF_SOURCES') + \
        base.cmake_list(cm, 'x86_80_BIT_SOURCES')
    # As the CMake build's filter_builtin_sources does, an x86_64/ file replaces
    # the generic file of the same stem.
    stem = lambda f: os.path.splitext(os.path.basename(f))[0]
    replaced = {stem(f) for f in arch if f.startswith('x86_64/')}
    seen, out = set(), []
    for f in generic + arch:
        if f == 'enable_execute_stack.c' or f in seen or ('/' not in f and stem(f) in replaced):
            continue
        seen.add(f)
        out.append(f)
    for f in out:
        assert os.path.isfile(os.path.join(B, f)), f
    b_out = os.path.join(base.SRC, 'compiler-rt', 'lib', 'builtins')
    for f in os.listdir(B):
        p = os.path.join(B, f)
        if os.path.isfile(p) and f.endswith(('.c', '.h', '.inc', '.def')):
            base.copy(p, os.path.join(b_out, f))
    for d in ('x86_64', 'i386', 'cpu_model'):
        base.copytree(os.path.join(B, d), os.path.join(b_out, d))
    base.copy(os.path.join(llvm, 'compiler-rt', 'LICENSE.TXT'), os.path.join(base.SRC, 'compiler-rt', 'LICENSE.TXT'))
    base.write_list('builtins.txt', [
        "compiler-rt's builtins for x86-64, as its CMakeLists.txt lists them:",
        'GENERIC_SOURCES + GENERIC_TF_SOURCES + x86_ARCH_SOURCES +',
        'x86_80_BIT_SOURCES + the x86_64/ files. Relative to',
        'sources/compiler-rt/lib/builtins.',
    ], out)
    return out


# Some of musl's x86_64 files build the generic one of the same name with the
# FPU's instruction in front -- src/math/x86_64/fma.c is #include "../fma.c" --
# so the generic files they include come along, though not in lists/musl.txt.
def take_musl_includes(musl, files):
    m_out = os.path.join(base.SRC, 'musl')
    n = 0
    for f in files:
        if '/x86_64/' not in f or not f.endswith('.c'):
            continue
        for inc in re.findall(r'^\s*#\s*include\s+"(\.\./[^"]+)"', open(os.path.join(musl, f), encoding='utf-8').read(), re.M):
            rel = os.path.normpath(os.path.join(os.path.dirname(f), inc)).replace('\\', '/')
            base.copy(os.path.join(musl, rel), os.path.join(m_out, rel))
            n += 1
    return n


# X11: arm64-linux's, as built natively (see the docstring).
def take_x11():
    base.copytree(os.path.join(ARM64, 'sources', 'x11'), os.path.join(base.SRC, 'x11'))
    n = 0
    for name in os.listdir(os.path.join(ARM64, 'lists')):
        if name.startswith(('x11', 'xcb', 'xau', 'xdmcp')):
            base.copy(os.path.join(ARM64, 'lists', name), os.path.join(base.LISTS, name))
            n += sum(1 for l in open(os.path.join(ARM64, 'lists', name)) if l.strip() and not l.startswith('#'))
    return n


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--work', default=os.path.join(HERE, '.work'),
                    help='where upstream sources are downloaded (reused if present)')
    args = ap.parse_args()
    musl, llvm = base.fetch(args.work)
    for d in (base.SRC, base.LISTS):
        if os.path.exists(d):
            shutil.rmtree(d)
    m = base.build_musl(musl)
    print('x86_64-linux: %d generic musl files that x86_64 ones include' % take_musl_includes(musl, m))
    b = build_builtins(llvm)
    base.build_cxx(llvm)
    h = base.build_llvm_libc(llvm)
    k = base.build_linux_headers(args.work)
    t = base.build_mbedtls(args.work)
    x = take_x11()
    size = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(base.OUT) for f in fs)
    print('x86_64-linux: %d musl, %d builtins, %d libc++, %d libc++abi, %d libunwind files, '
          '%d LLVM libc headers, %d kernel headers, %d mbedTLS files, %d X11 files; %.1f MB'
          % (len([f for f in m if not f.startswith('crt/')]), len(b), len(base.LIBCXX_SRC),
             len(base.LIBCXXABI_SRC), len(base.LIBUNWIND_SRC), h, k, t, x, size / 1e6))


if __name__ == '__main__':
    main()
