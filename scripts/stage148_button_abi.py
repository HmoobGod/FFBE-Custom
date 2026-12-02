"""Compare two possible C++ declarations at an Android ARM64 call boundary."""
import re
import subprocess
import tempfile
from pathlib import Path

from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM
from unicorn import arm64_const as reg

SYMBOL = "_ZN12SpriteButton19initForChangeSpriteEiffiP10GameSpriteS1_ib"
# The small integers below only distinguish the parameters of this synthetic call.
CALLER = """
struct GameSprite;
struct SpriteButton {
#if STATIC
    static
#endif
    int initForChangeSprite(int, float, float, int, GameSprite*, GameSprite*, int, bool);
};
extern "C" int probe() {
    auto normal = reinterpret_cast<GameSprite*>(0x2100);
    auto pressed = reinterpret_cast<GameSprite*>(0x3200);
#if STATIC
    return SpriteButton::initForChangeSprite(3, 1.f, 2.f, 37, normal, pressed, 5, true);
#else
    auto button = reinterpret_cast<SpriteButton*>(0x1000);
    return button->initForChangeSprite(3, 1.f, 2.f, 37, normal, pressed, 5, true);
#endif
}
"""


def check_call(work, static, expected):
    obj = work / "probe.o"
    subprocess.run(["clang", "--target=aarch64-linux-android24", "-x", "c++",
                    "-std=c++17", "-O2", f"-DSTATIC={int(static)}",
                    "-c", "-", "-o", obj], input=CALLER, text=True, check=True)
    relocs = subprocess.check_output(["llvm-readelf", "--wide", "--relocs", obj], text=True)
    calls = re.findall(r"^([0-9a-fA-F]+)\s+\S+\s+R_AARCH64_(?:JUMP|CALL)26\s+"
                       r"\S+\s+" + SYMBOL + r"\s+\+\s+0$", relocs, re.MULTILINE)
    if len(calls) != 1:
        raise ValueError("Expected exactly one call or tail call to the named method")
    raw = work / "text.bin"
    subprocess.run(["llvm-objcopy", "-O", "binary", "--only-section=.text", obj, raw], check=True)
    code = raw.read_bytes()
    base = 0x10000
    stop = base + int(calls[0], 16)
    cpu = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
    cpu.mem_map(base, 0x2000)
    cpu.mem_write(base, code)
    cpu.reg_write(reg.UC_ARM64_REG_SP, base + 0x2000)
    cpu.emu_start(base, stop, count=100)
    actual = [cpu.reg_read(getattr(reg, f"UC_ARM64_REG_X{i}")) for i in range(len(expected))]
    floats = [cpu.reg_read(r) for r in (reg.UC_ARM64_REG_S0, reg.UC_ARM64_REG_S1)]
    if cpu.reg_read(reg.UC_ARM64_REG_PC) != stop or actual != expected or floats != [0x3f800000, 0x40000000]:
        raise ValueError(f"Unexpected argument layout at call boundary: {actual}, {floats}")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check_call(Path(directory), True, [3, 37, 0x2100, 0x3200, 5, 1])
        check_call(Path(directory), False, [0x1000, 3, 37, 0x2100, 0x3200, 5, 1])
    print("PASS static declaration: sprite arguments x2 and x3")
    print("PASS instance declaration: sprite arguments x3 and x4")
    print("Both fixture callers reference the same mangled symbol.")
