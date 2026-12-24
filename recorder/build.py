"""Build frame_map.nro. Use --fetch on the first build to get the header and linker script."""

import hashlib
import io
import struct
import subprocess
import sys
import tarfile
from pathlib import Path
from urllib.request import urlopen

from elftools.elf.elffile import ELFFile

here = Path(__file__).resolve().parent
source = here / "frame_map.cpp"
output_name = source.stem
build = here / "build"
build.mkdir(exist_ok=True)
zig = [sys.executable, "-m", "ziglang"]


def checked(data, digest):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Build input failed its SHA-256 check.")
    return data


def sdk(name, url, digest):
    path = build / name
    if not path.exists():
        if "--fetch" not in sys.argv:
            raise SystemExit(
                f"Provide {path} or pass --fetch for pinned public build inputs"
            )
        with urlopen(url, timeout=45) as stream:
            data = stream.read(2_000_000)
        if name == "link.T":
            checked(
                data, "54a6ade4ef87f0ec40426aeac44e4b188cd1cda4f1869c7eb31233c463b43df1"
            )
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as crate:
                data = crate.extractfile("cargo-skyline-3.5.0/src/link.T").read()
        path.write_bytes(checked(data, digest))
    return checked(path.read_bytes(), digest).decode()


sdk(
    "link.T",
    "https://static.crates.io/crates/cargo-skyline/cargo-skyline-3.5.0.crate",
    "68bfedc3230a7035d9bc62a9531e616879228ef1f4709c513faecf2a04986082",
)
mod0 = sdk(
    "mod0.s",
    "https://raw.githubusercontent.com/ultimate-research/skyline-rs/6b52d321275639f26c2371d8142550ba0013a5e4/src/mod0.s",
    "2e2e03908f241384786ebd21f80a40a780a0d7ef023b6d29dfa805e280cd5284",
)


def run(*args):
    subprocess.run([*zig, *map(str, args)], cwd=build, check=True)


def align(size):
    return (size + 4095) & ~4095


# Skyline's NRO header refers to the module header relative to the load base.
header = mod0.replace(".word _mod_header\n", ".word _mod_header - . + 4\n")
# The SDK linker wildcard consumes .bss.module_runtime before assigning its
# __nx_module_runtime symbol. Point MOD0 at the space actually reserved in the object.
header = header.replace(
    "__nx_module_runtime - _mod_header", "probe_module_runtime - _mod_header"
).replace(
    ".section .bss.module_runtime",
    '.section .bss.module_runtime,"aw",%nobits\n.balign 8\nprobe_module_runtime:',
)
(build / "header.s").write_text(header)

flags = ["-target", "aarch64-none-elf", "-fPIC", "-c"]
# These freestanding objects use no target runtime. Invoke Zig's bundled Clang directly.
run(
    "clang",
    *flags,
    "-O2",
    "-ffreestanding",
    "-fno-exceptions",
    "-fno-rtti",
    "-fno-stack-protector",
    source,
    "-o",
    "probe.o",
)
run("clang", *flags, "header.s", "-o", "header.o")
run(
    "ld.lld",
    "-shared",
    "-Bsymbolic",
    "--hash-style=sysv",
    "-T",
    "link.T",
    "header.o",
    "probe.o",
    "-o",
    "probe.elf",
)

with (build / "probe.elf").open("rb") as stream:
    elf = ELFFile(stream)
    # The test profile's Skyline loader preserves only GPRs at inline
    # observation points. Check the generated code before packaging it.
    import re

    from capstone import CS_ARCH_ARM64, Cs

    text_section = elf.get_section_by_name(".text")
    code = text_section.data()
    decoder = Cs(CS_ARCH_ARM64, 0)
    expected = {
        "sphere_first",
        "sphere_second",
        "mixed_radii",
        "capsule_first",
        "capsule_second",
        "after_shape_filter",
        "status_primary_write",
        "status_redirect_write",
        "status_exit_sample",
        "cliff_ranked",
        "cliff_returned",
        "cliff_stick_checked",
        "cliff_term_checked",
        "cliff_status_checked",
        "cliff_timer_checked",
    }
    expected.update(
        (
            "fox_landing_flag_result",
            "ink_finisher_flag_result",
            "aerial_choice_returned",
            "fighter_command_read",
        )
    )
    verified_handlers = set()
    for symbol in elf.get_section_by_name(".symtab").iter_symbols():
        name = next((n for n in expected if n in symbol.name), None)
        if name is None:
            continue
        start, size = symbol["st_value"], symbol["st_size"]
        offset = start - text_section["sh_addr"]
        instructions = list(decoder.disasm(code[offset : offset + size], start))
        if len(instructions) * 4 != size or not size:
            raise ValueError(f"Could not verify the compiled handler {name}")
        for ins in instructions:
            if re.search(r"\b[bhdqsv][0-9]+\b", ins.op_str) or ins.mnemonic in (
                "bl",
                "blr",
                "br",
            ):
                raise ValueError(
                    f"{name} must preserve the game's vector registers: {ins.mnemonic} {ins.op_str}"
                )
            if (
                ins.mnemonic == "b"
                and not start <= int(ins.op_str.lstrip("#"), 0) < start + size
            ):
                raise ValueError(f"Unverified tail call in {name}")
        verified_handlers.add(name)
    if verified_handlers != expected:
        raise ValueError(f"Missing recorder hooks: {expected - verified_handlers}")
    image = bytearray()
    segments = []
    for segment in elf.iter_segments():
        if segment["p_type"] != "PT_LOAD" or not segment["p_filesz"]:
            continue
        start = segment["p_vaddr"]
        assert start == len(image)
        raw = segment.data()
        image.extend(raw.ljust(align(len(raw)), b"\0"))
        segments.extend([start, align(len(raw))])
    assert len(segments) == 6
    (mod0,) = struct.unpack_from("<I", image, 4)
    assert image[mod0 : mod0 + 4] == b"MOD0"
    bss_start, bss_end = struct.unpack_from("<ii", image, mod0 + 8)
    (runtime,) = struct.unpack_from("<i", image, mod0 + 24)
    assert bss_start <= runtime and runtime + 0xD0 <= bss_end
    struct.pack_into(
        "<4sIII6II",
        image,
        0x10,
        b"NRO0",
        0,
        len(image),
        0,
        *segments,
        align(elf.get_section_by_name(".bss")["sh_size"]),
    )
    image[0x40:0x60] = hashlib.sha256(image).digest()
    for name, offset in [(".dynstr", 0x70), (".dynsym", 0x78)]:
        sec = elf.get_section_by_name(name)
        struct.pack_into("<II", image, offset, sec["sh_addr"], sec["sh_size"])
    output = build / (output_name + ".nro")
    output.write_bytes(image)
    print(output)
