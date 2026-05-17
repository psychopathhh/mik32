#pragma once

#include <stdint.h>

void usb_init();
void usb_send(const uint8_t* data, uint32_t size);
uint32_t usb_receive(uint8_t* data, uint32_t max_size);