"""SW-1..SW-4 (feature 025, DX-T003): the sample developer workspace builds five ELFs.

The workspace is configured and built out of tree in pytest's tmp_path with
`cmake -S <sample> -B <tmp_path>` (no in-tree build directory is created). Needs `cmake`,
`arm-none-eabi-gcc` and `arm-none-eabi-nm` of the pinned Arm GNU toolchain on PATH; a missing tool
fails the test.
"""

import hashlib
import shutil
import struct
import subprocess
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[4]
SAMPLE = REPOSITORY / "examples/rtl-cosim/virtual-hdk/m55-apb3/sample-workspace"
TARGETS = ("firmware-v1", "firmware-v2", "firmware-probe", "firmware-probe-live-irq", "firmware-probe-delay")
PROBE_TARGETS = ("firmware-probe", "firmware-probe-live-irq", "firmware-probe-delay")
COMMON_HOOKS = ("dx_probe_before_id_read", "dx_probe_before_start", "dx_probe_after_start")
PT_LOAD = 1


def tool(name):
    path = shutil.which(name)
    if path is None:
        pytest.fail(f"{name} is not on PATH")
    return path


@pytest.fixture(scope="module")
def elves(tmp_path_factory):
    build = tmp_path_factory.mktemp("sample-build")
    for argv in ([tool("cmake"), "-S", str(SAMPLE), "-B", str(build)], [tool("cmake"), "--build", str(build)]):
        completed = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, timeout=600, check=False)
        assert completed.returncode == 0, completed.stdout.decode() + completed.stderr.decode()
    return {target: build / f"{target}.elf" for target in TARGETS}


def symbols(path):
    completed = subprocess.run([tool("arm-none-eabi-nm"), str(path)], stdin=subprocess.DEVNULL,
                               capture_output=True, timeout=60, check=True)
    return {line.split()[-1] for line in completed.stdout.decode().splitlines() if line.strip()}


def program_headers(data):
    assert data[:4] == b"\x7fELF" and data[4] == 1 and data[5] == 1  # ELF32, little-endian
    phoff, = struct.unpack_from("<I", data, 28)
    phentsize, phnum = struct.unpack_from("<HH", data, 42)
    assert phentsize == 32
    return [struct.unpack_from("<IIIIIIII", data, phoff + index * phentsize) for index in range(phnum)]


def test_sw_01_five_elves_are_built(elves):
    assert all(path.is_file() and path.stat().st_size > 0 for path in elves.values())
    assert sorted(path.name for path in elves.values()) == sorted(f"{target}.elf" for target in TARGETS)
    for path in elves.values():
        data = path.read_bytes()
        assert data[:4] == b"\x7fELF" and data[4] == 1
        assert struct.unpack_from("<HH", data, 16) == (2, 40)  # ET_EXEC, EM_ARM


def test_sw_02_v1_and_v2_differ(elves):
    first, second = (hashlib.sha256(elves[target].read_bytes()).hexdigest() for target in ("firmware-v1", "firmware-v2"))
    assert first != second


def test_sw_03_each_elf_loads_initialized_data_with_lma_different_from_vma(elves):
    for target, path in elves.items():
        loads = [header for header in program_headers(path.read_bytes()) if header[0] == PT_LOAD]
        # (p_type, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_flags, p_align)
        assert any(header[3] != header[2] and header[4] > 0 for header in loads), target


def test_sw_04_probe_hooks_exist_only_in_their_probe_builds(elves):
    found = {target: symbols(path) for target, path in elves.items()}
    for target in TARGETS:
        probe = target in PROBE_TARGETS
        for hook in COMMON_HOOKS:
            assert (hook in found[target]) == probe, (target, hook)
        assert ("dx_probe_irq_pending" in found[target]) == (target == "firmware-probe"), target
        assert ("dx_probe_irq_armed" in found[target]) == (target == "firmware-probe-live-irq"), target
