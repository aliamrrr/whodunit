from pathlib import Path

from whodunit.adapters.outbound.diagnostics import summarize_errors
from whodunit.adapters.outbound.sandbox import GIGABYTE, Limits, Sandbox
from whodunit.adapters.outbound.workspace_folder import ContentAddressedFolder
from whodunit.domain.errors import PatchRejected
from whodunit.ports.outbound import FirmwareImage

LIMITS = Limits(seconds=60, memory=4 * GIGABYTE)
TARGET = ["--target=riscv32-unknown-elf", "-march=rv32imc", "-mabi=ilp32"]
FREESTANDING = ["-O2", "-ffreestanding", "-fno-builtin", "-nostdlib", "-nostdlibinc"]
DIAGNOSTICS = ["-Wno-everything", "-fno-caret-diagnostics", "-fno-color-diagnostics"]
LINKING = ["-fuse-ld=lld", "-Wl,-e,0x00100080"]


class ClangFirmwareCompiler:
    def __init__(self, firmware_folder: Path, build_folder: Path, sandbox: Sandbox) -> None:
        self._firmware = firmware_folder
        self._images = ContentAddressedFolder(build_folder / "firmware")
        self._sandbox = sandbox

    def compile(self, driver: str, test: str, register_header: str) -> FirmwareImage:
        inputs = {"driver.c": driver, "test.c": test, "regs_gen.h": register_header}
        fixed = {name: (self._firmware / name).read_text() for name in ("board.h", "probe.c", "start.S", "link.ld")}
        return FirmwareImage(self._images.get_or_build({**fixed, **inputs}, "firmware.bin", self._build))

    def _build(self, folder: Path) -> None:
        sources = ["start.S", "driver.c", "test.c", "probe.c"]
        output = ["-o", "firmware.elf"]
        command = ["clang", *TARGET, *FREESTANDING, *DIAGNOSTICS, *LINKING, "-I.", "-T", "link.ld", *sources, *output]
        compiled = self._sandbox.run(command, LIMITS, folder)
        if not compiled.succeeded:
            files = {name: (folder / name).read_text() for name in ("driver.c", "test.c")}
            raise PatchRejected(f"the firmware does not compile: {summarize_errors(compiled.errors, files)}")
        extracted = self._sandbox.run(["llvm-objcopy", "-O", "binary", "firmware.elf", "firmware.bin"], LIMITS, folder)
        if not extracted.succeeded:
            raise PatchRejected("the firmware image could not be extracted")
        (folder / "firmware.elf").unlink()
