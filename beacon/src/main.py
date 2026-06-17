import sys
import time


class PatchedTime:
    pass


patched_time = PatchedTime()
for k in dir(time):
    setattr(patched_time, k, getattr(time, k))

patched_time.monotonic = lambda: time.ticks_ms() / 1000.0

sys.modules["time"] = patched_time

import random
import time

import ble_sensor
import config
import hardware
import protocol
import uos

rfm = hardware.init_lora()
mcp = hardware.init_can()
uart = hardware.init_uart()
gps = hardware.init_gps()
led = hardware.init_led()

garmin = ble_sensor.GarminSensor(config.WHEEL_CIRCUMFERENCE)

uart_buffer = bytearray()
echook_data = {}

last_lora_tx = time.ticks_ms()
led_last = time.ticks_ms()
led_state = False

try:
    boot_id = int.from_bytes(uos.urandom(2), "little")
except Exception:
    boot_id = random.randint(1, 65535)
seq = 0

while True:
    garmin.update()

    if gps is not None:
        gps.update()

    if uart.in_waiting > 0:
        uart_buffer.extend(uart.read(uart.in_waiting))

        while b"{" in uart_buffer:
            start_idx = uart_buffer.index(b"{")
            uart_buffer = uart_buffer[start_idx:]

            if len(uart_buffer) < 5:
                break

            if uart_buffer[4] == 125:
                packet = uart_buffer[:5]
                ident, value = protocol.parse_packet(packet)

                if ident == "s":
                    value = garmin.current_speed_kmh

                echook_data[ident] = value

                if config.DEBUG:
                    print(f"echook: id='{ident}', value={value:.2f}")

                if mcp is not None:
                    protocol.send_to_can(mcp, ident, value)

                uart_buffer = uart_buffer[5:]
            else:
                uart_buffer = uart_buffer[1:]

    current_time = time.ticks_ms()

    if time.ticks_diff(current_time, last_lora_tx) >= config.LORA_INTERVAL * 1000:
        echook_data["s"] = garmin.current_speed_kmh

        if rfm is not None:
            protocol.send_lora(rfm, echook_data, gps, boot_id, seq)
            seq += 1

        last_lora_tx = current_time

    if time.ticks_diff(current_time, led_last) >= config.LED_INTERVAL * 1000:
        led_state = not led_state
        led.value(led_state)
        led_last = current_time

    time.sleep(0.01)
