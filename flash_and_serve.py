#!/usr/bin/env python3

import sys
import time
import zlib
import signal
import struct
import logging
import argparse
import threading
import subprocess

from pathlib import Path
from typing import Optional

import serial
import serial.tools.list_ports


# =========================================================
# CONFIG
# =========================================================

START_BYTE = 0xAA

CMD_HANDSHAKE = 0x01
CMD_DATA = 0x02
CMD_ACK = 0x03
CMD_RUN_TESTS = 0x04
CMD_RESULTS = 0x05
CMD_FINISH = 0x06
CMD_JUMP_BOOT = 0x07

HEADER_FMT = "<BBII"
HEADER_SIZE = struct.calcsize(HEADER_FMT)

DEFAULT_BAUD = 115200
DEFAULT_TIMEOUT = 5.0
DEFAULT_CHUNK_SIZE = 1024
DEFAULT_RETRIES = 5

CDC_VID = 0x2E8A
CDC_PID = 0x000A

RESULT_FILE = "generated/results.bin"


# =========================================================
# LOGGING
# =========================================================

logging.basicConfig(
    level=logging.INFO,
    format="[%(levelname)s] %(message)s",
)

log = logging.getLogger("tinyml")


# =========================================================
# CRC
# =========================================================


def crc32(data: bytes):
    return zlib.crc32(data) & 0xFFFFFFFF


# =========================================================
# SERIAL DISCOVERY
# =========================================================


def find_serial_port(timeout=30):

    deadline = time.time() + timeout

    while time.time() < deadline:

        for port in serial.tools.list_ports.comports():

            if port.vid == CDC_VID and port.pid == CDC_PID:

                log.info(f"Found device: {port.device}")

                return port.device

        time.sleep(1)

    raise RuntimeError("CDC device not found")


# =========================================================
# OPENOCD FLASHER
# =========================================================


class OpenOCDFlasher:

    def __init__(self):

        self.interface = "interface/cmsis-dap.cfg"
        self.target = "openocd/mik32.cfg"

    def flash(self, firmware):

        firmware = Path(firmware)

        if not firmware.exists():
            raise RuntimeError("Firmware missing")

        cmd = [
            "openocd",
            "-f", self.interface,
            "-f", self.target,
            "-c",
            (
                "init; "
                "reset halt; "
                f"program {firmware} verify reset exit;"
            )
        ]

        log.info("Flashing firmware")

        result = subprocess.run(cmd)

        if result.returncode != 0:
            raise RuntimeError("Flash failed")

        log.info("Flash OK")


# =========================================================
# PACKETS
# =========================================================


class Packet:

    def __init__(
        self,
        cmd,
        offset,
        payload,
    ):

        self.cmd = cmd
        self.offset = offset
        self.payload = payload
        self.length = len(payload)

    def encode(self):

        header = struct.pack(
            HEADER_FMT,
            START_BYTE,
            self.cmd,
            self.offset,
            self.length,
        )

        crc = struct.pack(
            "<I",
            crc32(self.payload)
        )

        return header + crc + self.payload


# =========================================================
# CLIENT
# =========================================================


class TinyMLClient:

    def __init__(
        self,
        port,
        baud=DEFAULT_BAUD,
        chunk_size=DEFAULT_CHUNK_SIZE,
    ):

        self.port = port
        self.baud = baud
        self.chunk_size = chunk_size

        self.ser = None

        self.rx_thread = None

        self.running = True

        self.results = bytearray()

        self.ack_event = threading.Event()

    # -----------------------------------------------------

    def open(self):

        self.ser = serial.Serial(
            self.port,
            self.baud,
            timeout=0.01,
        )

        log.info("Serial connected")

        self.rx_thread = threading.Thread(
            target=self.rx_loop,
            daemon=True,
        )

        self.rx_thread.start()

    # -----------------------------------------------------

    def close(self):

        self.running = False

        if self.ser:
            self.ser.close()

    # -----------------------------------------------------

    def send_packet(self, packet):

        self.ser.write(packet.encode())

    # -----------------------------------------------------

    def handshake(self):

        packet = Packet(
            CMD_HANDSHAKE,
            0,
            b""
        )

        self.send_packet(packet)

        log.info("Handshake sent")

        if not self.ack_event.wait(5):
            raise RuntimeError("Handshake timeout")

        self.ack_event.clear()

    # -----------------------------------------------------

    def upload_tests(self, test_file):

        data = Path(test_file).read_bytes()

        log.info(f"Uploading tests ({len(data)} bytes)")

        offset = 0

        while offset < len(data):

            chunk = data[
                offset:
                offset + self.chunk_size
            ]

            packet = Packet(
                CMD_DATA,
                offset,
                chunk,
            )

            self.send_packet(packet)

            if not self.ack_event.wait(5):
                raise RuntimeError(
                    f"ACK timeout at {offset}"
                )

            self.ack_event.clear()

            offset += len(chunk)

            percent = offset / len(data) * 100

            print(
                f"\rUpload {percent:.1f}%",
                end=""
            )

        print()

        log.info("Upload complete")

    # -----------------------------------------------------

    def run_inference(self):

        packet = Packet(
            CMD_RUN_TESTS,
            0,
            b""
        )

        self.send_packet(packet)

        log.info("Inference started")

    # -----------------------------------------------------

    def save_results(self):

        Path(RESULT_FILE).write_bytes(
            self.results
        )

        log.info(
            f"Results saved -> {RESULT_FILE}"
        )

    # -----------------------------------------------------

    def rx_loop(self):

        rx = bytearray()

        while self.running:

            raw = self.ser.read(4096)

            if raw:
                rx.extend(raw)

            while True:

                if len(rx) < HEADER_SIZE + 4:
                    break

                if rx[0] != START_BYTE:
                    rx.pop(0)
                    continue

                start, cmd, offset, length = struct.unpack(
                    HEADER_FMT,
                    rx[:HEADER_SIZE]
                )

                full = HEADER_SIZE + 4 + length

                if len(rx) < full:
                    break

                packet_crc = struct.unpack(
                    "<I",
                    rx[HEADER_SIZE:HEADER_SIZE + 4]
                )[0]

                payload = bytes(
                    rx[
                        HEADER_SIZE + 4:
                        full
                    ]
                )

                del rx[:full]

                if crc32(payload) != packet_crc:
                    log.error("CRC mismatch")
                    continue

                self.handle_packet(
                    cmd,
                    offset,
                    payload,
                )

    # -----------------------------------------------------

    def handle_packet(
        self,
        cmd,
        offset,
        payload,
    ):

        if cmd == CMD_ACK:

            self.ack_event.set()

        elif cmd == CMD_RESULTS:

            self.results.extend(payload)

            ack = Packet(
                CMD_ACK,
                offset,
                b""
            )

            self.send_packet(ack)

        elif cmd == CMD_FINISH:

            log.info("Inference finished")

            self.save_results()


# =========================================================
# MAIN
# =========================================================


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--firmware",
        default="generated/firmware.bin"
    )

    parser.add_argument(
        "--tests",
        default="generated/tests.bin"
    )

    parser.add_argument(
        "--baud",
        type=int,
        default=115200,
    )

    parser.add_argument(
        "--no-flash",
        action="store_true"
    )

    args = parser.parse_args()

    # -----------------------------------------------------

    signal.signal(
        signal.SIGINT,
        lambda *_: sys.exit(0)
    )

    # -----------------------------------------------------
    # FLASH
    # -----------------------------------------------------

    if not args.no_flash:

        flasher = OpenOCDFlasher()

        flasher.flash(args.firmware)

        time.sleep(3)

    # -----------------------------------------------------
    # CONNECT
    # -----------------------------------------------------

    port = find_serial_port()

    client = TinyMLClient(
        port,
        args.baud,
    )

    client.open()
    client.handshake()
    client.upload_tests(args.tests)
    client.run_inference()
    while True:
        time.sleep(1)


if __name__ == "__main__":
    main()