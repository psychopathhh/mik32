import subprocess
from pathlib import Path


# =========================================================
# PATHS
# =========================================================

MODEL_PATH = Path("models/model.tflite")

OUTPUT_DIR = Path("generated")
OUTPUT_DIR.mkdir(exist_ok=True)

FIRMWARE_DIR = Path("firmware")

BUILD_DIR = Path("build")

MODEL_CPP = FIRMWARE_DIR / "model_data.cc"

OUTPUT_BIN = OUTPUT_DIR / "firmware.bin"


# =========================================================
# GENERATE model_data.cc
# =========================================================

def generate_model_cpp():

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            f"Missing model: {MODEL_PATH}"
        )

    data = MODEL_PATH.read_bytes()

    hex_array = ", ".join(
        f"0x{b:02x}" for b in data
    )

    cpp = f"""
#include <stdint.h>

const unsigned char g_model[] = {{
{hex_array}
}};

const unsigned int g_model_len = {len(data)};
"""

    FIRMWARE_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    MODEL_CPP.write_text(cpp)

    print(
        f"[BUILD] Generated {MODEL_CPP}"
    )


# =========================================================
# CONFIGURE CMAKE
# =========================================================

def configure():

    BUILD_DIR.mkdir(exist_ok=True)

    print("[BUILD] Configuring CMake")

    subprocess.run([
    "cmake",
    "-B",
    str(BUILD_DIR),
    "-DCMAKE_TOOLCHAIN_FILE=toolchain-riscv.cmake"
], check=True)


# =========================================================
# BUILD
# =========================================================

def build():

    print("[BUILD] Building firmware")

    subprocess.run([
        "cmake",
        "--build",
        str(BUILD_DIR),
        "-j"
    ], check=True)


# =========================================================
# COPY BIN
# =========================================================

def copy_bin():

    bin_path = BUILD_DIR / "firmware.bin"

    if not bin_path.exists():

        raise RuntimeError(
            "firmware.bin not found"
        )

    OUTPUT_BIN.write_bytes(
        bin_path.read_bytes()
    )

    print(
        f"[BUILD] Firmware ready -> "
        f"{OUTPUT_BIN}"
    )


# =========================================================
# MAIN
# =========================================================

def main():

    print(
        "[BUILD] TinyML firmware build started"
    )

    generate_model_cpp()

    configure()

    build()

    copy_bin()


if __name__ == "__main__":
    main()