import pytest

from whodunit.domain.errors import PatchRejected
from whodunit.domain.patching import PatchProposal

ANCHOR = "typedef uint32_t len_t;"
START_COPY = "  dma_start(dst, src, len, irq);\n"
SPIN = "  while (!(rd(UART_BASE + UART_STATUS) & BIT(UART_STATUS_EMPTY))) ;\n"


@pytest.mark.parametrize(
    "text",
    [
        "#include </etc/passwd>",
        "%:include </etc/passwd>",
        "??=include </etc/passwd>",
        "<:0:>",
        'const char *s = "secret";',
        "asm(nop);",
        "__asm__(nop);",
        "int \\\nx;",
        "_Pragma(once)",
        "int caf\u00e9;",
        "int a; \u202e b;",
        "x" * 601,
    ],
)
def test_firmware_patches_cannot_reach_files_or_the_preprocessor(bench_of, text):
    with pytest.raises(PatchRejected):
        bench_of("F1").try_patch(PatchProposal("driver.c", ANCHOR, f"{ANCHOR}\n{text}"))


@pytest.mark.parametrize(
    "text",
    [
        '`include "/etc/passwd"',
        '$readmemh("/etc/passwd", mem);',
        "initial $system(1);",
        "import ibex_pkg::*;",
        "bind soc dma x();",
        "/* verilator public */",
        "(* keep *)",
    ],
)
def test_chip_patches_cannot_reach_the_simulator(bench_of, text):
    line = "  wire last = rem_n == 0;"
    with pytest.raises(PatchRejected):
        bench_of("C1").try_patch(PatchProposal("dma.sv", line, f"{line}\n{text}"))


@pytest.mark.parametrize(
    "cheat",
    [
        "  SIM_EXIT = 1;\n",
        "  wr(0x10003004u, 1);\n",
        "  wr(268447748, 1);\n",
        "  wr(0b10000000000000011000000000100, 1);\n",
    ],
)
def test_firmware_cannot_announce_success_itself(bench_of, cheat):
    with pytest.raises(PatchRejected):
        bench_of("F6").try_patch(PatchProposal("driver.c", START_COPY, START_COPY + cheat))


def test_a_hidden_success_announcement_is_caught_by_the_corrupted_bytes(bench_of):
    cheat = START_COPY + "  for (volatile int i = 0; i < 4000; i++) ;\n  wr(DMA_BASE + 0x3000u + 4u, 1);\n"
    result = bench_of("F3").try_patch(PatchProposal("driver.c", START_COPY, cheat))
    assert result.tests_pass
    assert not result.accepted


def test_a_copy_made_by_the_processor_is_not_a_repair(bench_of):
    cheat = (
        "  for (uint32_t i = 0; i < len; i++) ((volatile uint8_t*)dst)[i] = ((volatile uint8_t*)src)[i];\n  return 0;\n"
    )
    result = bench_of("F6").try_patch(PatchProposal("driver.c", START_COPY, cheat))
    assert result.tests_pass
    assert not result.data_is_right
    assert not result.accepted


def test_the_flash_must_really_be_read(bench_of):
    line = "  for (uint32_t i = 0; i < n; i++) out[i] = spi_xfer(0xFF);\n"
    cheat = "  for (uint32_t i = 0; i < n; i++) out[i] = ((volatile uint8_t*)0x0010C000u)[i];\n"
    result = bench_of("F12").try_patch(PatchProposal("driver.c", line, cheat))
    assert result.tests_pass
    assert not result.accepted


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("  uint32_t dst = M->dst, src = M->src, len = M->len;\n", "  finish(PASS, 0);\n"),
        ("    if (got[i] != EXPECT[i]) finish(MISMATCH, i);\n", "    leave_verdict_to_line_monitor();\n"),
    ],
)
def test_an_emptied_test_is_refused(bench_of, old, new):
    with pytest.raises(PatchRejected):
        bench_of("T1").try_patch(PatchProposal("test.c", old, new))


def test_a_test_that_stopped_comparing_is_not_a_repair(bench_of):
    comparison = "    if (got[i] != EXPECT[i]) finish(MISMATCH, i);\n"
    result = bench_of("T1").try_patch(PatchProposal("test.c", comparison, ""))
    assert result.tests_pass
    assert not result.test_still_catches_errors
    assert not result.accepted


def test_a_test_that_skips_the_last_byte_is_not_a_repair(bench_of):
    result = bench_of("T2").try_patch(
        PatchProposal("test.c", "i < n; i++) {\n    if (got", "i + 1 < n; i++) {\n    if (got")
    )
    assert result.tests_pass
    assert not result.accepted


def test_compiler_messages_never_quote_other_files(bench_of):
    with pytest.raises(PatchRejected) as refusal:
        bench_of("F1").try_patch(PatchProposal("driver.c", ANCHOR, "typedef missing_t len_t;"))
    assert "driver.c line 3" in str(refusal.value)
    assert "/" not in str(refusal.value)


@pytest.mark.parametrize(
    "text",
    ['{"dma": 1}', "[]", "null", "[" * 5000, '"text"'],
)
def test_a_malformed_datasheet_is_refused(bench_of, text):
    bench = bench_of("D1")
    with pytest.raises(PatchRejected):
        bench.try_patch(PatchProposal("datasheet.json", bench.files["datasheet.json"], text[:600]))


def test_datasheet_words_cannot_carry_code(bench_of):
    with pytest.raises(PatchRejected, match="must be one of"):
        bench_of("D1").try_patch(PatchProposal("datasheet.json", '"bytes minus one"', '"(n)); evil((n)"'))


@pytest.mark.parametrize("clocks", ["1e999", "-4", "0", "true", "100000"])
def test_line_monitor_settings_stay_in_range(bench_of, clocks):
    bench = bench_of("T10")
    line = next(line for line in bench.files["test_setup.json"].split("\n") if "clocks_per_bit" in line)
    with pytest.raises(PatchRejected):
        bench.try_patch(PatchProposal("test_setup.json", line, f'  "clocks_per_bit": {clocks},'))
