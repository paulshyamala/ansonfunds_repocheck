# Zero C#

![F# and Thoth.Json on a Raspberry Pi Pico 2: the code, the board, and its output, the same as on desktop .NET](pico-thoth.png)

C# and F# compiled to small native programs with no .NET runtime and no garbage collector. On Linux a hello
world is 12 KB. It builds on [bflat](https://flattened.net/)'s zero mode, uses C# 15 with the updated
memory safety rules, and runs on Linux, macOS, Windows, WebAssembly, DOS on a 386, and UEFI with no
operating system at all. Programs that are small enough run on a Commodore 64.

You keep C#'s syntax, generics, spans, interfaces and lambdas, and F#'s unions, pattern matching,
`async` and `task` (see [F#](#f) below). You lose the garbage collector,
catchable exceptions, reflection and almost all of the base class library. Memory you want back goes in
an arena and is freed all at once.

Documentation: <https://onurgumus.github.io/zero-csharp/>

## Try it

With the .NET 10 SDK on Linux, Windows or an Apple Silicon Mac:

```bash
dotnet new install ZeroCSharp.Templates
dotnet new zero -o Hello
cd Hello
dotnet build
```

That gives you a native program in `bin/Debug/zero03/`. The template's `Program.cs`:

```csharp
using System;

Console.Write("What's your name? ");
Span<char> buffer = stackalloc char[64];
int length = In.ReadLine(buffer);
ReadOnlySpan<char> name = length switch
{
    <= 0 => "world",
    _ when length > buffer.Length => buffer,
    _ => buffer.Slice(0, length),
};
Console.Write("Hello, ");
Console.Write(name);
Console.WriteLine("!");
```

For F#, `dotnet new zero -lang F# -o Hello` makes the same kind of program in `Program.fs`.

Add `-p:ZeroTarget=win-x64` (or `win-arm64`, `linux-x64`, `linux-arm64`, `osx-arm64`, `uefi-x64`, `uefi-arm64`) to
build for another system, or `c64`, `pico2` (Raspberry Pi Pico 2) or `r4` (Arduino Uno R4) for a
machine without one; `dotnet new zeropico` starts a microcontroller project. `-p:ZeroTarget=dotnet`
builds the same source as an ordinary .NET 11 program, and `<ZeroTargets>linux-x64;c64;dotnet</ZeroTargets>`
builds several targets from one `dotnet build`.
A library project with `<NativeLib>Shared</NativeLib>` builds a `.so`, `.dylib` or `.dll` that .NET and
C programs can call. The project comes with a VS Code setup for debugging.
On an Apple Silicon Mac, `dotnet new zerogpu` makes a program whose C# kernels run on the GPU, through
Metal (`<ZeroGpu>Metal</ZeroGpu>`; it needs Xcode, its Metal Toolchain and Docker). On Linux,
`<ZeroGpu>Cuda</ZeroGpu>` runs them on NVIDIA GPUs instead (experimental; it needs a clang 18 or later).

More: [From .NET](https://onurgumus.github.io/zero-csharp/from-dotnet/index.html),
[Install with dotnet](https://onurgumus.github.io/zero-csharp/get-started/install-with-dotnet.html),
[the tutorial](https://onurgumus.github.io/zero-csharp/tutorial/index.html),
[Build a native library](https://onurgumus.github.io/zero-csharp/how-to/libraries/build-a-native-library.html),
[Debug a program](https://onurgumus.github.io/zero-csharp/how-to/errors/debug-a-program.html).
For Claude Code, this repository is a plugin marketplace whose plugin teaches it zero mode's rules
and where to read the docs: `/plugin install zero-csharp --marketplace OnurGumus/zero-csharp`
([Write programs with Claude Code](https://onurgumus.github.io/zero-csharp/get-started/install-with-dotnet.html#write-programs-with-claude-code)).

## Targets

| Target | Build from this repo | Program sizes |
|---|---|---|
| Linux x64 and arm64 | `./build.sh` | 6 KB (Tiny) to 133 KB (Collections) on x64, 7 to 137 KB on arm64 |
| macOS, Apple Silicon | `./build.sh --mac`, on a Mac | from 50 KB |
| iOS simulator, Apple Silicon | `./build.sh --ios`, on a Mac with Xcode | from 50 KB |
| Android arm64 (command-line programs) | `./build.sh --android` | 12 KB (Tiny) to 150 KB (Collections) |
| macOS with C# kernels on the GPU (Metal), experimental | `./build.sh --gpu`, on a Mac | 182 KB (the Gpu sample) |
| Linux with C# kernels on NVIDIA GPUs (CUDA), experimental: never run on a real NVIDIA GPU | `./build.sh --cuda` | 133 KB (the Gpu sample, arm64) |
| Windows x64 | `./build.sh --win`, from Linux or macOS | 17 KB (Tiny) to 130 KB (Collections) |
| Windows arm64 | `./build.sh --win-arm64`, from Linux or macOS | 13 KB (Tiny) to 134 KB (Collections) |
| WebAssembly (WASI) | `./build.sh --wasm` | 17 KB (Tiny) to 178 KB (Collections) |
| DOS, 386 with a 387 | `./build.sh --dos` | 23 KB (Tiny) to 200 KB (Collections) |
| UEFI x64 and arm64, no OS | `./build.sh --uefi` | 12 KB (Tiny) to 132 KB (Collections) |
| Commodore 64 | `./build.sh --c64` | 6 KB to 47 KB, of the 50 KB there are |
| Commander X16 (65C02, 38 KB of fixed RAM), in x16emu, with `lib/CX16.cs` and more: text, graphics, sprites, mouse, sound; community-maintained | `./build.sh --cx16` | 5 KB to 34 KB |
| Raspberry Pi Pico 2 (Cortex-M33), in QEMU | `./build.sh --pico2` | 8 KB (Tiny) to 135 KB (Collections) of flash |
| Arduino Uno R4 (Cortex-M4, 32 KB of RAM), in QEMU | `./build.sh --r4` | 8 KB (Tiny) to 252 KB (Guards) of flash |
| 32-bit RISC-V (the Pico 2's Hazard3 cores), in QEMU | `./build.sh --riscv` | 20 KB (Tiny) to 168 KB (Collections) of flash |
| .NET 11 (CoreCLR): the same source as a .NET program | `dotnet/test.sh` runs every sample there | an ordinary .NET assembly |

The sizes are examples, not bounds: Tiny, the smallest program, and Collections, a mid-sized one
(for the Commodore 64, the Commander X16 and the R4, the smallest and largest that build there).
Programs that use more of the library are bigger: Queries is 450 KB on Linux x64, the samples with
culture and collation data (Cultures, Locales, Sorting) about 1 MB, and Llama, which carries its
model, about 1.1 MB. Windows programs
are built and tested under Wine, and CI then runs them again on Windows itself, with page heap
checking every heap access. Windows arm64 programs run only on Windows itself, on CI's arm64 runner. WebAssembly, DOS
and the Commodore 64 go through [NativeAOT-LLVM](https://github.com/dotnet/runtimelab/tree/feature/NativeAOT-LLVM)
instead of bflat's own code generator. The DOS build runs under the HX DOS extender and is tested on
an emulated 386 with 4 MB. A UEFI program is started by the PC's firmware, from a USB stick or in QEMU,
and has no operating system or C library under it.
[Build for UEFI](https://onurgumus.github.io/zero-csharp/how-to/platforms/build-for-uefi.html) shows how. On the
Commodore 64 the same bitcode is rewritten for 16-bit addresses and compiled by
[llvm-mos](https://llvm-mos.org/); the samples that fit in its memory run there, in the VICE emulator
([Build for the Commodore 64](https://onurgumus.github.io/zero-csharp/how-to/retro/build-for-c64.html)). The
microcontrollers take the same bitcode to Arm's own clang, and run in QEMU for now
([Build for microcontrollers](https://onurgumus.github.io/zero-csharp/how-to/platforms/build-for-microcontrollers.html)).
The GPU target compiles a program twice: whole, for macOS, and its kernels (C# methods marked
`[RuntimeExport("Name")]`) through NativeAOT-LLVM's bitcode into AIR, the LLVM dialect Apple's
Metal compiler reads (`zero-bitcode ll2air`); `lib/Gpu.cs` launches them. It needs Apple's Metal Toolchain
(`xcodebuild -downloadComponent MetalToolchain`). AIR isn't documented by Apple, so a new Xcode can break
it. A kernel can use buffers and values, 2D grids, threadgroup memory, barriers and atomics, and nothing
that needs the runtime: no allocation, strings, `double` or calls into other methods.
`./build.sh --cuda` takes the same kernels to PTX for NVIDIA GPUs (`zero-bitcode ll2ptx`), in a Linux
program that loads CUDA's driver at run time; CI checks the PTX with `ptxas`, but no NVIDIA GPU has
run it yet. RISC-V reuses the microcontrollers' bitcode and runs in QEMU, with no real board or SDK
target yet. On .NET, `lib/` is compiled into the program and keeps its own types (`ZeroDotnetTypes=Net`
swaps in .NET's), so a program can be checked on CoreCLR, under a moving GC (`dotnet/test.sh
--gc-stress`), against the same expected output; `dotnet/known-differences*.txt` lists where .NET
answers differently ([Build for .NET](https://onurgumus.github.io/zero-csharp/how-to/platforms/build-for-dotnet.html)).
[Targets](https://onurgumus.github.io/zero-csharp/concepts/targets.html) explains how each one is built.

## What works

- Classes, structs, interfaces (with default methods), virtual calls, generics, and static abstract
  interface members
- `Span<T>`, arrays, `stackalloc`, pointers and function pointers
- Strings with `==`, `+` and `switch`, casing and `StringComparison`, numbers' `ToString(format)`,
  `Parse` and `TryParse`; `lib/` adds arena strings and span operations
- `CultureInfo` with the invariant culture and about 80 built-in ones (numbers, dates, names,
  Turkish casing, sorting in each language's order), and formats of your own
- Casts (`is`, `as`, `(T)x`), boxing, records, anonymous types, tuples
- Lambdas and delegates, `try`/`finally`, `using` (after a `throw`, `finally` blocks don't run)
- Static fields and static constructors, `Main(string[] args)`, top-level statements
- P/Invoke and `[UnmanagedCallersOnly]` callbacks
- `DateTime`, `DateTimeOffset`, `DateOnly`, `TimeOnly`, `TimeSpan`, `TimeZoneInfo` and `Stopwatch`,
  with local time from the system's zone
- Files and seeded random numbers, from `lib/`, on every target
- SIMD intrinsics (NEON, AVX2, FMA), `Interlocked`, `Volatile`, threads through `Parallel.For`, and green threads (fibers) with channels
- `async`/`await` with `Task`, `ValueTask` and cancellation, on fibers; async sockets and files
- Starting programs with .NET 11's `Process.Run`, `RunAndCaptureText` and `Process`, their standard
  streams, timeouts, signals and pipes between them (Linux, macOS, Android, Windows)

Every `new` is a `calloc` that is never freed. There is no LINQ from .NET (`lib/Seq.cs`
has `Where`, `Select` and friends without allocating), and casts that need
variance stop the program. [Limits](https://onurgumus.github.io/zero-csharp/concepts/limits.html) has
the full list.

### F#

An `.fsproj` with `ZeroCSharp.Sdk` builds the same way, against a small FSharp.Core made for zero mode:

- Records, unions (struct ones too), pattern matching, active patterns and units of measure
- `option`, `Result`, lists, `Map` and `Set`, `seq { }` and list and array comprehensions, and the
  `Seq`, `List`, `Array` and `String` modules
- `printfn`, `sprintf`, `failwithf` and the rest of printf, checked and built at compile time
- `async`, `task` and `MailboxProcessor`, on `lib/`'s tasks and fibers, with `try ... with` inside them
- `arena frame { }` for object scopes, and Thoth.Json's decoders, encoders and codecs
- The rest of `lib/` (collections, files, sockets, JSON, dates, cultures) from F# as from C#

Not there yet: `%A` (it needs reflection), `dict` and `ResizeArray` (.NET's `List` and
`Dictionary` are there), and `try ... with` outside `async` and `task` (it compiles, but a raised
exception ends the program; `Catch.result` gets it back).
[Write a program in F#](https://onurgumus.github.io/zero-csharp/how-to/fsharp/write-fsharp.html) has the
details.

## Memory

Short-lived data goes in an arena: memory handed out by moving a pointer forward and freed in one call.
`lib/Arena.cs` is the allocator, and the collections and strings in `lib/` take the arena to allocate
in:

```csharp
Arena app = Arena.Create();                  // lives as long as the program
Arena frame = Arena.Create(64 * 1024);       // reset after every frame or request

var names = ArenaList<int>.Create(app);           // collections live in the arena you give them
string line = Str.Format(frame, $"{x}, {y}");

unsafe { frame.Reset(); }                    // SAFETY: line is not used after this
```

Freeing is `unsafe`, because it is what can leave a pointer dangling. `OpenScope()` frees what a
`using` block allocated.

### Ordinary `new` in an arena

Code that wasn't written for arenas allocates the ordinary way: `new`, a lambda that captures a
variable, `a + b` on strings. Without a GC, each of those is a `calloc` that is never freed. Inside
an object scope they all go into the arena instead, so the same code stops leaking:

```csharp
Arena scratch = Arena.Create(4096);
for (int round = 0; round < 1000; round++)
{
    Arena.ObjectScope objects;
    // SAFETY: nothing created inside is used after the block.
    unsafe { objects = scratch.OpenObjectScope(); }
    using (objects)
    {
        int[] cells = new int[16];               // an array
        int offset = round;
        Func<int, int> shift = x => x + offset;  // a closure and delegate
        string text = Name() + "!";              // a new string
        Use(cells, shift, text);
    }   // cells, shift and text are freed here
}
```

The block can call code you didn't write, and its objects land in the arena too. A thousand rounds
leave the heap where it was and the arena at a single block. `AllocateObjectsHere()` does the same
without freeing when the block ends, for an arena you `Reset` yourself. A scope applies only to the
thread that opens it, so each thread of a parallel loop can use an arena of its own.

### Catching mistakes

`Arena.DebugChecks` is off by default, and on in the SDK's Debug builds (`ZeroDebugChecks`).
Elsewhere set it first thing in `Main` while testing: arenas created after that fill freed memory with `0xDD`, so a stale pointer reads garbage instead of old data that
looks right, and a collection used after its memory was freed (reset, or grown after `Save()` and
used after `Restore()`) stops the program with a message. For an arena an object scope has used,
`Reset`, `Restore` and `Destroy` also check that no static field points into what they free. Raw pointers carry nothing to check against, so with the
checks off a stale one goes unnoticed.

`Arena.GuardPages` catches those too, on Linux, macOS and Windows: arenas created after it is set take
their blocks as pages from the system, and freed pages lose all access for good, so the first use of
freed memory through any pointer, span or object stops the program with a message naming the arena.
The SDK's Debug builds for Linux, macOS, Windows and the iOS simulator have it on
(`ZeroGuardPages`). `ZERO_GUARD_PAGES=1 ./test.sh` runs every sample with it on, and
`ZERO_GUARDS=1 ./test.sh` with both, as Debug builds have them. `Arena.GuardOverruns` adds a page without
access after every allocation, so reading or writing past the end of one stops the program too
(`ZERO_GUARD_OVERRUNS=1 ./test.sh`).

See [Memory without a GC](https://onurgumus.github.io/zero-csharp/concepts/memory.html) and
[Strings without a GC](https://onurgumus.github.io/zero-csharp/concepts/strings.html).

## In this repository

| Folder | What |
|---|---|
| [`zerocore/`](zerocore/README.md) | The core library: `object`, `string`, casts, allocation. About 2,400 lines of C#, MIT licensed |
| [`lib/`](lib/) | Arenas, collections, strings, input and output, files, the clock, random numbers, SIMD kernels, `Parallel.For`, fibers (green threads) and channels, timers on fibers (`System.Timers.Timer`, `System.Threading.Timer`, `PeriodicTimer`), DOS and UEFI graphics, the Commodore 64's screen and sprites, a microcontroller board's LED, registers and timer interrupt, GPU buffers and kernel launches ([reference](https://onurgumus.github.io/zero-csharp/reference/index.html)) |
| [`samples/`](samples/) | The programs below |
| [`sdk/`](sdk/) | The `ZeroCSharp.*` NuGet packages |
| [`docs/`](docs/) | The documentation site |
| `mac/`, `win/`, `wasm/`, `dos/`, `efi/`, `c64/`, `arm/` | Each target's entry point and the C functions it needs (`efi/libm/` is from musl, MIT) |
| `gpu/` | The GPU target: Metal behind the C functions `lib/Gpu.cs` calls (`metal.m`); `sdk/ZeroCSharp.Bitcode/Air.cs` turns C# kernels into AIR |

The programs don't use bflat's own zero-mode library, zerolib, which is AGPL. zerocore replaces it, so
nothing AGPL is linked into them.

## Samples

| Sample | Shows | Size (Linux x64) |
|---|---|---|
| `Tiny` | The smallest program (`-Os`) | 6 KB |
| `Minimal` | Hello world through `puts` | 11 KB |
| `Hello` | Hello world through `Console.WriteLine` | 12 KB |
| `Arena` | The arena allocator: growth, alignment, `Save`/`Restore`, scopes, objects in an arena, debug checks | 109 KB |
| `Collections` | `ArenaList`, `Dict`, `RefList`, `StrDict`, `RefDict`: word counts, sorting, `foreach`, `Clone` | 133 KB |
| `VirtualTest` | Polymorphism three ways: function-pointer vtables, static abstract interfaces, virtual methods | 15 KB |
| `Casts` | 41 checks of `is`, `as`, `(T)x`, boxing, interface calls and delegates | 40 KB |
| `Core` | 32 checks of `Math`, `MathF`, `Interlocked`, `Volatile` and interface dispatch | 86 KB |
| `Atomics` | 11 checks of `Interlocked` beyond `int`, `long` and `nint`: references, generics, 8- and 16-bit variables beside their neighbours, `And`/`Or`, enums (not on the R4) | 35 KB |
| `Simd` | A dot product with NEON or AVX and FMA, 12x faster than scalar on Apple Silicon | 21 KB |
| `Kernels` | `lib/Kernels.cs`: exp, softmax, SiLU, RMSNorm, matrix-vector, int8 dot product; softmax is 7x faster than scalar libm on Apple Silicon | 29 KB |
| `Avx2Ops` | AVX2 integer operations (16- and 32-bit arithmetic, widening loads, saturating packs, permutes), each checked lane by lane against scalar code | 32 KB |
| `Strings` | 140 checks of span operations, parsing, `$"..."` formatting, arena strings and `StrBuilder` | 271 KB |
| `Quiz`, `QuizStep1` to `QuizStep3` | A quiz that reads answers with `In.ReadLine`, and the tutorial's steps towards it | 13 to 26 KB |
| `Guards` | One mistake per run that `lib/` stops the program for, such as marks restored out of order | 301 KB |
| `Queries` | LINQ-style queries with `lib/Seq.cs`, checked to allocate nothing | 450 KB |
| `Threads` | `Parallel.For` with one arena per thread | 49 KB |
| `Fibers` | `lib/Fibers.cs`: green threads taking turns, channels, sleeping, 2,000 fibers at once (6 on DOS or a microcontroller), and the cost of a switch | 147 KB |
| `Timers` | `lib/Timers.cs`: `System.Timers.Timer`, `System.Threading.Timer` and `PeriodicTimer` on fibers, and `TimeSpan`: repeating and one-shot timers, stopping and restarting from a handler, changing the interval | 151 KB |
| `Files` | `lib/File.cs`: whole files, and an open file read, written and moved through | 58 KB |
| `Dice` | `lib/Random.cs` and `lib/Clock.cs`: seeded dice rolls that match on every target, durations, the date | 38 KB |
| `Env` | `System.Environment`: variables, `Exit` from anywhere (writing what `Console` holds), the processor count | 18 KB |
| `Pipe` | `In.Read`: standard input as bytes, checked byte for byte through a pipe | 24 KB |
| `Records` | `record struct` and `record class`, `with`, `ToString`, `typeof`, anonymous types | 44 KB |
| `Refs` | Structs in an arena passed and returned by `ref` | 31 KB |
| `TensorTypes` | `Tensor<T>` and `TensorSpan<T>` as in .NET: broadcasting, views, a matrix product from `Dot`, SoftMax per row, temporaries freed with an arena | 121 KB |
| `Llama` | Karpathy's stories260K language model, compiled into the program; it tells the same story on every target, DOS and UEFI included | 1.1 MB |
| `Vga` | DOS and UEFI only: a small game in 320x200 with 256 colors | 35 KB (UEFI x64) to 44 KB (DOS) |
| `SmallFibers`, `SmallChannels`, `SmallScratch`, `SmallScratchBuffer` | Fibers, channels and scratch memory sized for a small machine, the Commodore 64 included: taking turns, sleeping, two fibers waiting inside the same function, a pipeline, a scratch arena per fiber, scratch memory in a buffer of the program's | 28 to 33 KB |
| `SmallStrings`, `SmallIntegers`, `SmallObjects` and 35 more | Tests sized for a small machine: what Strings, Casts, Collections and the others check, in pieces that each fit in a Commodore 64 | 13 to 59 KB |
| `C64Demo` | Commodore 64 only: text, a sprite and raster bars, with objects, a list and a lambda behind them | 35 KB (C64) |
| `Paddles` | Commodore 64 only: a paddle-and-ball game against the computer, with sprites, SID sound, records and unions | 32 KB (C64) |
| `C64Reu` | Commodore 64 only: a RAM Expansion Unit, and the clock with the KERNAL's interrupt off | 23 KB (C64) |
| `C64RomOut` | Commodore 64 only: the 8 KB of RAM under the KERNAL ROM, with printing, input and the clock still working | 25 KB (C64) |
| `Gpu` | GPU only (`--gpu`): kernels for adding, Collatz, SAXPY, a reduction, matrix multiply (plain and tiled, and on tensors), histograms and float atomics, each checked against the CPU and timed against a plain C# loop on one core | 182 KB (macOS) |
| `Blink` | Microcontrollers only: the board's LED, blinked by a C# interrupt handler, and a check that a busy handler leaves the interrupted code's references alone | 28 KB of flash (Pico 2) |

And one project, built with the SDK rather than `build.sh`:
[`samples/C64Llm`](samples/C64Llm/README.md), Karpathy's stories260K language model on a Commodore 64
with a RAM Expansion Unit, in F#, integers only: about a minute a token at 1 MHz.

Sizes are for Linux x64. `build.sh` leaves out debug information, the symbol table and the section
headers and turns off position-independent code, which halves most programs; `Tiny`, built without the
crash trace, leaves out the unwind tables too. `KEEP_SYMBOLS=1 ./build.sh` keeps them all, for gdb or
perf.

To build them, clone this repository and build the bflat fork next to it
([Install](https://onurgumus.github.io/zero-csharp/get-started/install.html)), then:

```bash
./setup.sh            # checks prerequisites; on macOS, builds the container image bflat runs in
./build.sh            # every sample, into bin/
./run.sh Arena        # one of them
./test.sh             # build and check everything
```

[CONTRIBUTING.md](CONTRIBUTING.md) covers the build, the tests and editor setup.

## License

MIT ([`LICENSE`](LICENSE)), including `zerocore/` and the `ZeroCSharp.Sdk` and `ZeroCSharp.Templates`
packages. zerocore holds code from .NET (MIT) and, in three tensor functions, from AMD (BSD 3-Clause):
[`zerocore/THIRD-PARTY-NOTICES.txt`](zerocore/THIRD-PARTY-NOTICES.txt). `lib/`'s AES-GCM is ported from
BearSSL (MIT): [`lib/THIRD-PARTY-NOTICES.txt`](lib/THIRD-PARTY-NOTICES.txt). zerocore wasn't written in a
clean room: read [its README](zerocore/README.md) before shipping a commercial product on it.

bflat and [the fork](https://github.com/OnurGumus/bflat) are AGPL-3.0, and so are the
`ZeroCSharp.Bflat.*` packages that carry it. They are used as a compiler, and nothing from them is
linked into the programs. Each program does link the C library of its target system, under that
library's license.

### How can this be MIT if bflat is AGPL?

The fork isn't MIT: it stays AGPL-3.0, and its source is public. What's MIT is this repository, which
uses the fork the way you'd use any compiler. The AGPL covers the compiler's own code, not the programs
it compiles, unless its code ends up inside them.

In bflat's zero mode, some of its code would end up inside them: its core library, zerolib, is
AGPL and gets linked into every program. So this project doesn't use zerolib. It brings its own core
library, [`zerocore/`](zerocore/README.md), written for this repository from MIT sources (.NET's
NativeAOT libraries) and the compiler's requirements, and builds with `--stdlib:none` so bflat adds no
library of its own.

What a program contains, then:

```
your program  ──  your code                       yours
              ──  zerocore, lib/                  MIT (with .NET's MIT notices)
              ──  target runtime (win/, dos/, …)  MIT
              ──  C library and start files       the target system's license
              ──  shcrt.lib (Windows only)        MIT, from bflattened/runtime
```

On Linux, bflat with `--stdlib:none` adds nothing but the system's start files and C library. On
Windows it also adds `shcrt.lib`, built from bflattened/runtime (a fork of dotnet/runtime, MIT).
zerocore was compared with zerolib mechanically; [its README](zerocore/README.md#where-the-code-comes-from-and-the-license)
says how and what matched.

### Can I ship a closed-source app built with this?

Yes. Nothing linked into a program is AGPL or GPL, so you never have to publish your source. What
you owe is the usual courtesy of permissive licenses: ship their notices with the program, in a file
next to it, its documentation or an about box.

Every program needs zerocore's [`LICENSE`](zerocore/LICENSE) and
[`THIRD-PARTY-NOTICES.txt`](zerocore/THIRD-PARTY-NOTICES.txt) (.NET's MIT notice, and AMD's BSD notice if
you use the tensor functions `SinPi`, `CosPi` or `TanPi`). `lib/` and the target runtimes are under the
same MIT license. Beyond that, it depends on the target:

| Target | Also in the program | What you do |
|---|---|---|
| Linux | glibc, linked dynamically (LGPL); gcc's start files (GCC Runtime Library Exception) | nothing |
| Windows, macOS, iOS, Android | the system's C library | nothing |
| WebAssembly | wasi-libc (MIT, Apache 2.0, BSD) | include its notice |
| UEFI | musl's math functions in `efi/libm` (MIT) | include [`efi/libm/COPYRIGHT`](efi/libm/COPYRIGHT) |
| Pico 2, Uno R4 | picolibc (BSD-style) | include its notices |
| Commodore 64 | llvm-mos's C library (Apache 2.0 with LLVM exception) | nothing |
| DOS | the HX DOS extender's runtime, needed next to the program | nothing: HX's license lets it be "freely distributed with any application" |

Libraries you add yourself keep their own licenses (SDL3's zlib license asks for nothing in a binary).

The bflat compiler and the `ZeroCSharp.Bflat.*` packages stay on your machine as tools, so their
AGPL doesn't reach your program. This isn't legal advice.
