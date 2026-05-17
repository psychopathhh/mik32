set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR riscv)

set(TOOLCHAIN_PATH
    $ENV{HOME}/toolchains/xpack-riscv-none-elf-gcc-13.2.0-2/bin
)

set(CMAKE_C_COMPILER
    ${TOOLCHAIN_PATH}/riscv-none-elf-gcc
)

set(CMAKE_CXX_COMPILER
    ${TOOLCHAIN_PATH}/riscv-none-elf-g++
)

set(CMAKE_ASM_COMPILER
    ${TOOLCHAIN_PATH}/riscv-none-elf-gcc
)

set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)