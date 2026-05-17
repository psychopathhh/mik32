import numpy as np
from pathlib import Path


OUTPUT_DIR = Path("generated")
OUTPUT_DIR.mkdir(exist_ok=True)


TEST_FILE = OUTPUT_DIR / "tests.bin"


NUM_SAMPLES = 100
INPUT_SIZE = 128


def generate_tests():

    tests = np.random.rand(
        NUM_SAMPLES,
        INPUT_SIZE
    ).astype(np.float32)

    TEST_FILE.write_bytes(
        tests.tobytes()
    )

    print(
        f"Generated {NUM_SAMPLES} tests -> {TEST_FILE}"
    )


if __name__ == "__main__":
    generate_tests()