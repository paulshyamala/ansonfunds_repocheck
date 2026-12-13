 # MacroMag OS: Modular Linux Distribution with Xfce by Adrian Morawski

<p align="center">
  <img src="img.jpg" alt="MacroMag OS Demo" width="100%">
</p>


[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24590073.svg)](https://doi.org/10.5281/zenodo.24590073) 

[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/16688/badge)](https://www.bestpractices.dev/projects/16688)

[![MacroMag OS | AlternativeTo](https://alternativeto.net/static/badges/badge-compact-color.svg)](https://alternativeto.net/software/macromag-os/about/?utm_source=badge&utm_medium=referral)
[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Status: Active](https://img.shields.io/badge/Status-Released-orange.svg)](#)
[![Language: Rust & C](https://img.shields.io/badge/Language-Rust%20%26%20C-dea584.svg)](#)
[![Zero Telemetry](https://img.shields.io/badge/Telemetry-Zero-brightgreen.svg)](#)
[![Build MacroMag ISO](https://github.com/MacroMag-os/MacroMag-32/actions/workflows/release.yml/badge.svg)](https://github.com/MacroMag-os/MacroMag-32/actions/workflows/release.yml)
[![GitHub Stars](https://img.shields.io/github/stars/MacroMag-os/MacroMag-32?style=social)](https://github.com/MacroMag-os/MacroMag-32/stargazers)
[![GitHub Forks](https://img.shields.io/github/forks/MacroMag-os/MacroMag-32?style=social)](https://github.com/MacroMag-os/MacroMag-32/network/members)
[![GitHub Issues](https://img.shields.io/github/issues/MacroMag-os/MacroMag-32)](https://github.com/MacroMag-os/MacroMag-32/issues)
[![Last Commit](https://img.shields.io/github/last-commit/MacroMag-os/MacroMag-32)](https://github.com/MacroMag-os/MacroMag-32/commits/main)
[![Open Collective](https://img.shields.io/opencollective/all/macromag?label=Open%20Collective)](https://opencollective.com/macromag)

## MacroMag OS 3.0 – Xfce Graphical Interface (GUI)

MacroMag OS is now an official, lightweight Linux distribution featuring the Xfce desktop environment alongside the Virtual Object Shell (VOS).

### What's New in Version 3.0
* **Graphical User Interface (GUI):** Ships with the Xfce desktop environment, dock, login screen, file manager, and settings panel.
* **Pre-installed Software:** Includes Chromium Browser, LibreOffice, GIMP, Text Editor, Validrive, and MUR & VOS terminals.
* **Hardware & Connectivity:** Adds support for UEFI mode, Wi-Fi, and Bluetooth.
* **Supported Architectures:** Available as ISO images for PC (`x86-64`) and Mobile (`arm64`).

[Download MacroMag OS 3.0 Xfce ISO](https://macromag.org/iso.html)


## Download ISO Images & Official Mirrors

Bootable `.iso` images (tested on real hardware and virtual machines) are available through our official channels:

* **Official Website:** [macromag.org](https://macromag.org)
* **Primary Releases (GitHub):** [Download Latest ISO (x86_64 & ARM64)](https://github.com/Macromag-os/Macromag-os)
* **European Mirror (Codeberg):** [codeberg.org/Macromag-os/MacroMag-os](https://codeberg.org/Macromag-os/Macromag-os)
Minimalist,Linux distribution (`x86_64` & `aarch64`) powered by a stripped-down Linux Kernel and the **Virtualized Object Shell (VOS)**, written in Rust and C to replace legacy GNU/POSIX utilities with typed in-memory object pipelines.

## Website of Macromag
**[Website](https://macromag.org)**

## How to install tools

**mur sync**    **mur install <pkg>**         **mur list**

# MacroMag OS – UEFI Secure Boot Support

## Technical Changes
- **Bootloader:** Replaced the default EFI bootloader with a Microsoft-signed `shim` (`BOOTX64.EFI`) and MokManager (`mmx64.efi`).
- **Signing:** Generated a project X.509 RSA-2048 keypair and signed both the standalone `grubx64.efi` bootloader and the Linux kernel (`/boot/vmlinuz`) using `sbsign`.
- **ISO Packaging:** Embedded the public certificate (`MOK.der`) into the EFI partition (`boot/grub/efiboot.img`) and rebuilt the hybrid UEFI ISO using `xorriso` with the `ISOIMAGE` volume label.

## User Boot Instructions (First Boot Only)
You do not need to disable Secure Boot in your BIOS to run MacroMag OS.

1. Flash the ISO to a USB drive using **Rufus** (GPT / UEFI) or copy it to a **Ventoy** drive.
2. Boot from the USB drive. When the blue **Shim UEFI key management** screen appears, press any key.
3. Select **Enroll key from disk**, choose your USB drive, and select **`MOK.der`**.
4. Confirm with **Continue** > **Yes**, then select **Reboot**.

After rebooting, MacroMag OS will start normally with Secure Boot enabled.



## Architecture Overview

- **Init & VOS Runtime (`userspace/vos`):** Statically compiled Rust PID 1 (`/init`, ~400 KB) that mounts virtual filesystems, handles zombie processes, initializes networking, and executes typed object pipelines with a fallback to `/bin/sh`.
- **Package Manager (`userspace/mur`):** Lightweight Rust CLI fetching `mur.pkg` manifests via `curl` and `tar` with SHA-256 verification.
- **Base Image Builder (`buildiso.sh`):** Creates hybrid bootable ISOs combining the Linux kernel, static BusyBox, Dropbear SSH, `fastfetch`, and GRUB.

## VOS Syntax & Built-in Modules

Passes structured `VosObject` vectors (`Int`, `Float`, `Bytes`, `Bool`, `Text`) in RAM instead of parsing text streams:

```text
sandbox(net: false) -> sys.ps() | where memory > 256MB && status == "running" | select pid, name, memory | limit 10
```

- **System & Installer:** `sys.ps()`, `sys.mem()`, `sys.cpu()`, `sys.uptime()`, `sys.install("/dev/sda")`, `sys.reboot()`, `sys.poweroff()`
- **Storage & Network:** `disk.list()`, `net.interfaces()`, `fs.ls()`, `fs.cat()`
- **Package Management:** `mur sync`, `mur list`, `mur info <pkg>`, `mur install <pkg>`, `mur remove <pkg>`

## Building & Running

* **Requirements (`x86_64`):** Requires a 64-bit CPU, 4+ GB RAM for Xfce, and UEFI/Legacy BIOS support.
* **Build from Source:** Clone the repository and execute `./buildiso.sh`.
* **Install on Hardware:** Flash `MacroMag-x86_64.iso` from [Releases](https://github.com/MacroMag-os/MacroMag-os/releases/download/v0.3.0/MacroMag-Desktop-x86_64.iso) to a USB, boot the live session, and run `sys.install("/dev/sda")`.
* **Test in QEMU:** Run the live ISO in a virtual machine using QEMU with KVM and 4GB RAM.
* **Useful Controls & Optional Disk:** Create a virtual disk (`qcow2`) for testing installation and sync packages via `mur sync`.


### Download (.iso) File
x86-64 Bit & arm64 versions in Github Releases Page
**Links**
[X86-64](https://github.com/MacroMag-os/MacroMag-os/releases/download/v0.2.0-arm64/MacroMag-x86_64.iso)

[x86-64 with xfce interface](https://github.com/MacroMag-os/MacroMag-os/releases/download/v0.3.0/MacroMag-Desktop-x86_64.iso)

[arm64](https://github.com/MacroMag-os/MacroMag-os/releases/download/v0.2.0-arm64/MacroMag-aarch64.iso) 

## License
Licensed under **GNU GPL v3.0**.

**If you want to create, pull a request, ask for something about MUR (MacroMag User Repository), please do it at MUR Repository [Here](https://github.com/Macromag-os/mur) don't do it here in MacroMag-os**

**You can give us a new ideas but don't change our Philosophy like VOS, MUR, Architecture.**

**MacroMag is an experimental Linux Distribution architecture designed for, modularity, and zero-telemetry online execution.** 

## 💽 Versions
# 📱 ARM64 (Mobile) 
# 🖥 x86-64 (PC) 

## Core Of MacroMag OS
I have always been fascinated by operating systems — from old Nokia Series 40, through Windows and macOS, to Linux. Every time, I hit the same wall: closed systems or outdated tools from the 1980s that I couldn't truly shape myself. So I said: enough. Instead of living in someone else's world, I decided to build my own — a system that actually responds to me, written in Rust and C. This is MacroMag OS.
   


# MacroMag OS — Linux Distribution System Creating Context
*Snapshot of architecture, completed milestones, and remaining roadmap for people continuity.*

### Code: Rust/C/C++


## MUR (MacroMag User Repository) 
Inspired Arch User Repository, Tools build in system connecting with VOS simple commands, connected with system. 
visit Repository: **[MUR](https://github.com/MacroMag-os/mur)**



## VOS (Virtual Object Shell)

Virtualized Object Shell (VOS)

## 1. Abstract & Architectural Overview

The **Virtualized Object Shell (VOS)** is the primary userspace execution environment and `PID 1` initialization runtime of **MacroMag OS**. Engineered from the ground up in **Rust** with zero external crate dependencies, VOS replaces traditional POSIX/GNU text-based command-line interpreters (such as `bash`, `sh`, `grep`, and `awk`) with a **strongly-typed, object-oriented memory pipeline** combined with **native kernel-level process sandboxing**.

By eliminating the computational overhead of text serialization, stream parsing, and legacy GNU userland binaries, VOS achieves deterministic execution, minimal memory footprint (~400 KB static binary), and immediate responsiveness on both modern `x86_64` systems and resource-constrained legacy hardware.

---



## GitLab Copy
[GitLab](https://gitlab.com/maldyrek/macro-mag-32)

### Project Leader: Adrian Morawski

## Support the Project

MacroMag OS is an independent, community-driven open-source project built out of passion for clean, deterministic systems engineering. All core code is and will remain free under the GPL v3 license.

If you find this architecture interesting or want to support infrastructure costs (such as the `macromag.org` domain, build servers, and test hardware), you can contribute via **[OpenCollective](https://opencollective.com/macromag)** or GitHub Sponsors. Every contribution goes directly toward maintaining and advancing the project.


---

## Current Status & Roadmap

- [x] **Phase 1: Architectural Concept & Python Prototype** (`powershell32.py`, basic assembler & simulation scripts).
- [X] **Phase 2: Create MUR (MacroMag User Repository)** — Write The Arch inspired user Repository with tools build in system MacroMag **Rust / C** for deterministic performance.
- [X] **Phase 3: Minimalist Value Product** — Linux Based system graphic with new "linux-os" for all and enterprise model
- [X] **Phase 4: Get full working system** — With MUR connect, working commands, VOS. 
- [X] **Phase 5: Get working GUI added to system** - Graphical interface and most powerful tools with VOS
- [ ] **Phase 6: Update and promote Xfce Version** - Set live it.
---

If you have any questions about a specific file or want to verify a build, feel free to open an Issue or check the source directories!

## Team 
(Start a discussion to find yourself here.) 

MacroMag OS is built and maintained by an active team of core developers and community contributors:

* **Adrian Morawski** – Lead Architect, VOS & Kernel Integration

* **Alan Morawski** – Core Admin, MUR & Userspace Tools

* **Maldyrek** – Testing, ISO Builds & Documentation

* **Juliusz87** – Website Editor

* **Sychosid** – Idea Creator & Feature Design



We especially welcome help with:
1. **Linux Distribution Creators:**
2. **Linux Based system Architecture:**
3. **Rust & C Engineers:**

Check the **Issues** tab to see current tasks, or open a Discussion to share architectural feedback.

---


*Initiated by Adrian Morawski (2026)*
