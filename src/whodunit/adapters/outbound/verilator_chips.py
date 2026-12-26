import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path

from whodunit.adapters.outbound.diagnostics import summarize_errors
from whodunit.adapters.outbound.sandbox import GIGABYTE, Limits, Sandbox
from whodunit.adapters.outbound.workspace_folder import ContentAddressedFolder
from whodunit.domain.board import CHIP_FILES
from whodunit.domain.casefiles import CleanSources
from whodunit.domain.errors import ConfigurationError, PatchRejected
from whodunit.domain.faults import Fault, plant_chip_switches
from whodunit.ports.outbound import ChipModel

LIMITS = Limits(seconds=900, memory=6 * GIGABYTE)
SYSTEM_FILE = "soc.sv"
SIMULATOR = "whosim"
SIMULATOR_SOURCES = ("main.cpp", "public_signals.vlt")
OPTIMISATION = ["-O3", "--x-assign", "fast", "--x-initial", "fast", "--noassert"]
WARNINGS = ["-Wno-fatal", "-Wno-lint", "-Wno-style", "-Wno-UNOPTFLAT"]
PACKAGES = (
    "vendor/lowrisc_ip/ip/prim/rtl/prim_util_pkg.sv",
    "vendor/lowrisc_ip/ip/prim/rtl/prim_mubi_pkg.sv",
    "vendor/lowrisc_ip/ip/prim/rtl/prim_secded_pkg.sv",
    "vendor/lowrisc_ip/ip/prim/rtl/prim_count_pkg.sv",
    "vendor/lowrisc_ip/ip/prim/rtl/prim_cipher_pkg.sv",
    "vendor/lowrisc_ip/ip/prim_generic/rtl/prim_ram_1p_pkg.sv",
    "rtl/ibex_pkg.sv",
    "rtl/ibex_cheriot_pkg.sv",
)
INCLUDES = ("vendor/lowrisc_ip/ip/prim/rtl", "vendor/lowrisc_ip/dv/sv/dv_utils")
LIBRARIES = ("rtl", "vendor/lowrisc_ip/ip/prim/rtl", "vendor/lowrisc_ip/ip/prim_generic/rtl")


class VerilatorChipBuilder:
    def __init__(
        self,
        *,
        sources: CleanSources,
        faults: Sequence[Fault],
        simulator_folder: Path,
        ibex_folder: Path,
        build_folder: Path,
        sandbox: Sandbox,
    ) -> None:
        self._sources = sources
        self._faults = faults
        self._simulator = simulator_folder
        self._ibex = ibex_folder
        self._chips = ContentAddressedFolder(build_folder / "chips")
        self._sandbox = sandbox
        self._switchable: ChipModel | None = None

    def switchable_chip(self) -> ChipModel:
        if self._switchable is None:
            clean = {**self._sources.chip, SYSTEM_FILE: self._sources.system}
            planted = plant_chip_switches(clean, self._faults)
            self._switchable = self._build(planted, ["-O2", "-DWHODUNIT_FAULT_SWITCH"])
        return self._switchable

    def build(self, sources: Mapping[str, str]) -> ChipModel:
        return self._build({**sources, SYSTEM_FILE: self._sources.system}, ["-O1"])

    def _build(self, sources: Mapping[str, str], compiler_flags: Sequence[str]) -> ChipModel:
        if not (self._ibex / PACKAGES[-1]).is_file():
            raise ConfigurationError("the Ibex core is missing, run `make setup` first")
        harness = {name: (self._simulator / name).read_text() for name in SIMULATOR_SOURCES}
        command = self._command(compiler_flags)

        def compile_chip(folder: Path) -> None:
            compiled = self._sandbox.run(command, LIMITS, folder)
            if not compiled.succeeded or not (folder / SIMULATOR).is_file():
                detail = summarize_errors(compiled.output + compiled.errors, sources)
                raise PatchRejected(f"the chip does not compile: {detail}")
            shutil.rmtree(folder / "objects", ignore_errors=True)

        return ChipModel(self._chips.get_or_build({**harness, **sources}, SIMULATOR, compile_chip))

    def _command(self, compiler_flags: Sequence[str]) -> list[str]:
        ibex = self._ibex.resolve()
        libraries = [option for name in LIBRARIES for option in ("-y", str(ibex / name))]
        return [
            *["verilator", "--cc", "--exe", "--build", "-j", "2", *OPTIMISATION, *WARNINGS],
            *["-CFLAGS", " ".join(["-std=c++17", *compiler_flags]), "--top-module", "soc"],
            *["--Mdir", "objects", "-o", f"../{SIMULATOR}"],
            *[f"+incdir+{ibex / name}" for name in INCLUDES],
            *[str(ibex / name) for name in PACKAGES],
            *libraries,
            *["public_signals.vlt", SYSTEM_FILE, *CHIP_FILES, "main.cpp"],
        ]
