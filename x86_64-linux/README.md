# x86_64-linux

x86-64 Linux, built on musl instead of glibc: desktops, servers, VMs and
containers, any distribution.

```sh
nexapkg target install x86_64-linux
NexaC hello.nxa --target x86_64-linux     # writes ./hello, an x86-64 Linux program
```

Or, in a project, let `nexapkg.json` say so, and every build of the program on
an x86-64 Linux machine is a musl one -- `NexaC build`, `NexaC main.nxa` and
`--run` alike:

```json
{
  "name": "app",
  "libc": "musl"
}
```

## What you get

A **static** executable: its C library is inside it, so it runs on any x86-64
Linux -- old or new glibc, Alpine, a `FROM scratch` container -- with nothing
installed. A glibc build (NexaC's default on Linux) needs the glibc it was
built against, or a newer one, on the machine it runs on.

Hello world is 3,820 bytes with nothing else needed (3,712 with `"relro":
false` in nexapkg.json), against 4,104 for NexaC's glibc build plus the glibc
it loads: musl's startup, `puts` and the flush at exit, and nothing else. It starts faster too, with no dynamic loader
to run. A loop building strings and filling a map ran in 0.36s, against 0.44s
on glibc.

A program that cannot throw links libc++abi built without exceptions and no
unwinder (see [arm64-linux](../arm64-linux/README.md#programs-that-never-throw)):
NexaC's everyday test program is 96.9 KB. It is 59 KB on glibc, whose
`printf`, `malloc` and `strtod` live in the system's libc.so instead of in the
program. One that throws C++ exceptions carries the unwinder too: about 64 KB
for a few lines of `inline_cpp!` with a try/catch.

Everything else is [arm64-linux](../arm64-linux/README.md)'s, built for x86-64
instead: the same modules (all but `std/gfx3d` and `std/dll`), HTTPS through
mbedTLS, windows and sound through X11 linked into the program, the whole C++
standard library for `inline_cpp!`, C++ exceptions, and the same libc++ built
without exceptions for programs that never throw.

## What is inside

The same upstream releases as arm64-linux -- musl 1.2.5, libc++, libc++abi,
libunwind and compiler-rt from LLVM 22.1.4, the Linux 6.18.53 user-space
headers, mbedTLS 3.6.7 and X11 -- with musl's x86_64 sources, compiler-rt's
x86-64 builtins (80-bit `long double` included) and the kernel's x86 headers
in place of AArch64's. The licenses are the ones listed in
[arm64-linux's README](../arm64-linux/README.md#what-is-inside), and every
`sources/*` directory carries its own.

All source, compiled by your clang the first time you build for this target,
then cached in `~/.nexa/cache/targets/x86_64-linux/`.

## Regenerating

`sources/` and `lists/` are produced by
[`../tools/make-x86_64-linux.py`](../tools/make-x86_64-linux.py), which runs
make-arm64-linux.py's code for x86-64. X11 is taken from arm64-linux as it is:
its sources and generated files are the same for every CPU. Run it on Linux,
for the kernel's `make headers_install`, and bump `"version"` in `target.json`
so installed copies rebuild their runtime.

## Requirements

clang 21 or newer, with `ld.lld` and `llvm-ar` beside it. Ubuntu 24.04's own
`clang` is 18: install a newer one from apt.llvm.org (`clang-21`, `lld-21`), or
point `NEXA_TARGET_CLANG` at one.
