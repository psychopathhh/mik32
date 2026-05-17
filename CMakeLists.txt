cmake_minimum_required(VERSION 3.15)

project(mik32_tinyml C CXX ASM)

set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 17)

set(MCU_FLAGS
    -march=rv32imc
    -mabi=ilp32
    -Os
    -ffreestanding
    -nostdlib
    -fno-exceptions
    -fno-rtti
    -ffunction-sections
    -fdata-sections
)
add_executable(firmware.elf

    firmware/startup.s
    firmware/runtime.c

    firmware/main.cc
    firmware/model_data.cc
    firmware/tinyml_runtime.cc
    firmware/usb_transport.cc
)
target_compile_options(firmware.elf PRIVATE
    ${MCU_FLAGS}
)

target_link_options(firmware.elf PRIVATE
    ${MCU_FLAGS}
    -Wl,--gc-sections
    -T${CMAKE_SOURCE_DIR}/firmware/linker.ld
)

add_custom_command(
    TARGET firmware.elf
    POST_BUILD

    COMMAND
    riscv64-unknown-elf-objcopy
    -O binary
    firmware.elf
    firmware.bin
)