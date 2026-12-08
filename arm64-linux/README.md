# arm64-linux

64-bit ARM Linux (AArch64): Raspberry Pi OS 64-bit, ARM cloud servers, Linux
VMs and containers on Apple Silicon.

```sh
nexapkg target install arm64-linux
NexaC hello.nxa --target arm64-linux      # writes ./hello, an AArch64 Linux program
```

## What you get

A **static** executable: everything it needs is inside it, including its C
library, so it runs on any 64-bit ARM Linux — any distribution, any version,
nothing to install on the machine it runs on. Copy it over and run it.

```sh
scp hello pi@raspberrypi.local:
ssh pi@raspberrypi.local ./hello
```

On an Apple Silicon Mac with Docker, which runs ARM Linux containers natively:

```sh
docker run --rm -v "$PWD:/w" alpine /w/hello
```

## Supported

- **Modules:** `std/io`, `std/math`, `std/os`, `std/file`, `std/random`,
  `std/crypto`, `std/json`, `std/time`, `std/thread`, `std/network`,
  `std/inline`, `std/gfx`, `std/ui`
- **`std/term`** — terminal colour, cursor control and raw key input — works here too.
- **Windows and sound** in `std/gfx`: X11 is built into the program, so it
  opens a window on any X server -- or, on a Wayland desktop such as
  Raspberry Pi OS's, through XWayland -- with no X libraries installed. Sound
  goes straight to the kernel, including the Raspberry Pi 4 and 5 HDMI ports.
  See [How windows work here](#how-windows-work-here). `std/ui` -- widgets,
  themes and smooth text -- is plain C++ on top of it and needs nothing more.
- **The whole C++ standard library** for `inline_cpp!` — iostreams,
  `<filesystem>`, `<regex>`, `<charconv>`, locales, threads and the rest —
  plus musl's Linux system calls, so inline C++ can open `/dev/gpiochip0`,
  an I2C bus or a serial port the way any Linux program does
- **HTTPS** in `std/network`, TLS 1.2 and 1.3, checked against the device's
  own trusted roots (`/etc/ssl/certs/ca-certificates.crt` on Raspberry Pi OS,
  Debian and Ubuntu; other distributions' bundles too; `SSL_CERT_FILE` or
  `SSL_CERT_DIR` to choose). An expired, self-signed or wrong-host
  certificate fails with `TLS certificate verify failed` before anything is
  sent. See [How HTTPS works here](#how-https-works-here).
- **C++ exceptions**, so `io.to_int`, `Result` and `try`/`catch` work
- **`char` is signed**, as on every other Nexa platform. AArch64 Linux makes
  a C `char` unsigned by default, so programs are built with `-fsigned-char`;
  without it `'\x80'` would be 128 here and -128 everywhere else.

**Not supported**, and refused by NexaC before it compiles anything:

- `std/gfx3d` — no OpenGL is built for this target
- `std/dll` — a static program cannot load a shared library

## What is inside

All source, compiled by your clang the first time you build for this target,
then cached in `~/.nexa/cache/targets/arm64-linux/`: about 10 seconds on Linux,
under a minute on Windows, where clang is slower per file. Most of libc++ --
iostreams, locales, `<filesystem>`, `<regex>` -- is compiled only the first
time a program includes `std/inline` (another 5-15 seconds), since nothing else
uses it. The same goes for X11: it is compiled the first time a program
includes `std/gfx` (about 20 more seconds on Windows).

| | Upstream | License |
|---|---|---|
| `sources/musl` | [musl](https://musl.libc.org) 1.2.5 — the C library | MIT, `sources/musl/COPYRIGHT` |
| `sources/libcxx` | [libc++](https://libcxx.llvm.org) from LLVM 22.1.4 — the C++ library | Apache 2.0 with LLVM exception, `sources/libcxx/LICENSE.TXT` |
| `sources/libcxxabi` | libc++abi from LLVM 22.1.4 — exceptions, RTTI, static-init guards | Apache 2.0 with LLVM exception, `sources/libcxxabi/LICENSE.TXT` |
| `sources/libunwind` | libunwind from LLVM 22.1.4 — unwinds the stack when an exception is thrown | Apache 2.0 with LLVM exception, `sources/libunwind/LICENSE.TXT` |
| `sources/compiler-rt` | compiler-rt builtins from LLVM 22.1.4 — 128-bit `long double` arithmetic and friends | Apache 2.0 with LLVM exception, `sources/compiler-rt/LICENSE.TXT` |
| `sources/llvm-libc` | the LLVM libc 22.1.4 headers libc++'s `from_chars` is built from | Apache 2.0 with LLVM exception, `sources/llvm-libc/LICENSE.TXT` |
| `sources/linux-headers` | [Linux](https://kernel.org) 6.18.53 (longterm) — the arm64 user-space API, as `make headers_install` exports it: `<linux/...>`, `<asm/...>` | GPL-2.0 WITH Linux-syscall-note, `sources/linux-headers/COPYING` — the note means a program that uses them is not a derived work of the kernel. Eight pairs of netfilter headers whose names differ only in case (`xt_MARK.h`, `xt_mark.h`) are left out, so the package installs the same on Windows and macOS |
| `sources/mbedtls` | [mbedTLS](https://github.com/Mbed-TLS/mbedtls) 3.6.7 (LTS) — TLS for HTTPS | Apache 2.0, `sources/mbedtls/LICENSE` |
| `tls/` | written for this package: `openssl-shim.c`, and mbedTLS's settings | MIT (this repository) |
| `sources/x11` | [X11](https://www.x.org): libX11 1.8.13, libxcb 1.17.0, libXau 1.0.12, libXdmcp 1.1.5, and the headers of xorgproto 2025.1 and xtrans 1.6.0 — the window behind `std/gfx`. Includes the files their own builds generate: the protocol C from xcb-proto 1.17.0, the keysym tables, and each library's `config.h` | MIT/X11 licenses, `sources/x11/*/COPYING` |
| `sources/musl-gen`, `sources/libcxx-gen` | the headers musl's Makefile and libc++'s CMake would have generated | MIT (this repository) |

Only the parts that are used are here: musl's AArch64 sources; all of libc++
(so `inline_cpp!` has the whole standard library); and of libc++abi, libunwind
and compiler-rt, the source files a C++ program on AArch64 Linux links against.
The linker keeps only what a program calls: a program that uses none of it is
16 bytes bigger than it was before the rest of libc++ was added.

## How HTTPS works here

On Linux, Nexa's HTTP runtime does not link OpenSSL; it `dlopen`s `libssl.so`
when a program first makes an HTTPS request. A static program has no dynamic
loader, and musl's `dlopen` is a stub that always fails -- a *weak* stub, as is
the `__dlsym` behind `dlsym`, there to be replaced. `tls/openssl-shim.c`
replaces them: asked for `libssl` or `libcrypto`, `dlopen` returns a handle, and
`dlsym` on it answers with the OpenSSL calls Nexa makes, implemented on
mbedTLS. Any other `dlopen` fails exactly as musl's would. Nothing in Nexa
knows; it is the same runtime a desktop Linux program gets.

The `tls` library is built only for programs that include `std/network`, the
first time one is built (about 6 more seconds on Linux), and is listed before
`c` in `target.json` so the linker takes the shim's `dlopen` over musl's. A
program that includes `std/network` but makes no HTTP client call (`http.get`
and the rest, `http.request`) carries none of it -- a client carries it for
`http://` URLs too, since the same code serves both.

mbedTLS is built for a client that checks the server and nothing else
(`tls/nexa-mbedtls-config.h`): TLS 1.2 and 1.3, ECDHE with RSA or ECDSA
certificates, AES-GCM, ChaCha20-Poly1305 and AES-CBC, P-256, P-384, P-521 and
X25519. Server code, DTLS, pre-shared keys, static RSA and DH key exchange, old
ciphers and curves, certificate writing, debug output and self-tests are left
out: an HTTPS program is 330 KB, where it was 604 KB.

## How windows work here

On Linux, Nexa's gfx runtime draws through Xlib, linked statically, so a
program never needs X libraries on the machine it runs on. For this target the
package builds that Xlib: libX11 on libxcb, which authenticates with libXau
and libXdmcp. They are five libraries in `target.json` -- libX11 is three,
since its files are compiled for different transports -- each built only for
programs that include `std/gfx`, with exactly the files and settings its own
build uses. The program finds the display the usual way, through `DISPLAY`
(and `XAUTHORITY`), over the X server's local socket or TCP.

Sound needs nothing from X: it opens the kernel's sound devices directly, as
on every Linux. A Raspberry Pi 4 or 5 HDMI port takes no ordinary 16-bit
audio, only IEC958 frames, and Nexa's runtime builds those when a card asks
for them, the same way the Pi's own sound library does.

## Programs that never throw

libc++'s compiled core is here twice: `c++`, built with exceptions, and
`c++-nx`, the same files built with `-fno-exceptions` and linked first for a
program that has no `try`, `catch` or `throw` (NexaC knows; `"when":
["no-exceptions"]` in `target.json`). `operator new` in the first can throw
`bad_alloc`, which alone brought the unwinder and the exception runtime into
every program that allocated anything; in the second it cannot, and such a
program links none of it. A program that does throw gets them as before --
without the C++ name demangler, which libc++abi used only to print the type of
an uncaught exception (`-DLIBCXXABI_NON_DEMANGLING_TERMINATE`). Nexa prints
its own `Uncaught error:` line and never reached it.

A program that fills a list and builds a string went from 209 KB to 43 KB;
one that throws and catches, to 78 KB.

libc++abi is here twice too (1.9.0): `c++abi-nx` is built the way its CMake
builds it with `LIBCXXABI_ENABLE_EXCEPTIONS` off -- `cxa_noexception.cpp` in
place of the throwing and the personality routine -- and the unwinder is
linked only for a program that throws. The exception-built libc++abi's
static-initialisation guard, which every program with a function-local static
calls, still named the personality routine, and through it the unwinder.
musl is built `-Oz`, and NexaC drops a stripped program's section headers,
which the kernel never reads. Hello world went from 6,680 bytes to 5,388, and NexaC's
everyday test program, which cannot throw, from 135.9 KB to 99.2 KB.

## Regenerating

`sources/` and `lists/` are produced by
[`../tools/make-arm64-linux.py`](../tools/make-arm64-linux.py) from the
upstream releases above. To move to a newer musl, LLVM or Linux, change the
versions at the top of that script, run it, and bump `"version"` in
`target.json` so installed copies rebuild their runtime. Run it on Linux: the
kernel headers come from the kernel's own `make headers_install`, which needs
make and a C compiler, and X11 is configured and built once natively (it also
needs python3 and pkg-config) so its generated files and exact file lists can
be taken from that build.

## Requirements

clang 21 or newer (the libc++ here is LLVM 22's, which supports the two most
recent clang releases), with `ld.lld` and `llvm-ar` beside it — all part of an
ordinary LLVM install.

`target.json` names the ELF emulation (`-m aarch64linux`) in `"link"`: MSYS2's
`ld.lld` links Windows programs unless told otherwise, and with it this
target builds with MSYS2's clang as well as with the llvm.org one.
