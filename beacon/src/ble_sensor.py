import struct
import time

import bluetooth
from micropython import const

_IRQ_SCAN_RESULT = const(5)
_IRQ_PERIPHERAL_CONNECT = const(7)
_IRQ_PERIPHERAL_DISCONNECT = const(8)
_IRQ_GATTC_SERVICE_RESULT = const(9)
_IRQ_GATTC_SERVICE_DONE = const(10)
_IRQ_GATTC_CHARACTERISTIC_RESULT = const(11)
_IRQ_GATTC_CHARACTERISTIC_DONE = const(12)
_IRQ_GATTC_DESCRIPTOR_RESULT = const(13)
_IRQ_GATTC_NOTIFY = const(18)


def get_device_name(adv_data):
    i = 0
    while i < len(adv_data) and adv_data[i]:
        length = adv_data[i]
        ad_type = adv_data[i + 1]
        if ad_type in (0x08, 0x09):
            return bytes(adv_data[i + 2 : i + 1 + length]).decode("utf-8", "ignore")
        i += 1 + length
    return "unknown"


def has_csc_service(adv_data):
    i = 0
    while i < len(adv_data) and adv_data[i]:
        length = adv_data[i]
        ad_type = adv_data[i + 1]
        if ad_type in (0x02, 0x03):
            for j in range(i + 2, i + 1 + length, 2):
                if adv_data[j : j + 2] == b"\x16\x18":
                    return True
        i += 1 + length
    return False


class GarminSensor:
    def __init__(self, wheel_circumference):
        self.wheel_circumference = wheel_circumference
        self.current_speed_kmh = 0.0
        self.last_revs = None
        self.last_ev_time = None

        self.last_sys_time = time.ticks_ms()
        self.last_rev_sys_time = time.ticks_ms()

        self.ble = bluetooth.BLE()
        self.ble.active(True)
        self.ble.irq(self._irq)

        self.conn_handle = None
        self.value_handle = None
        self.csc_start = None
        self.csc_end = None

        self.ready = False
        self._is_connecting = False
        self._chars_discovered = False
        self._descs_discovered = False

        self._scan()

    def _scan(self):
        if self.conn_handle is None:
            self._is_connecting = False
            self.ready = False
            try:
                self.ble.gap_scan(0, 30000, 30000)
            except OSError:
                pass

    def update(self):
        if self.ready:
            now = time.ticks_ms()
            inactive_ble = time.ticks_diff(now, self.last_sys_time) > 4000
            inactive_wheel = time.ticks_diff(now, self.last_rev_sys_time) > 4000

            if inactive_ble or inactive_wheel:
                self.current_speed_kmh = 0.0

    def _irq(self, event, data):
        try:
            if event == _IRQ_SCAN_RESULT:
                addr_type, addr, adv_type, rssi, adv_data = data
                adv_bytes = bytes(adv_data)

                if has_csc_service(adv_bytes):
                    if not self._is_connecting and self.conn_handle is None:
                        name = get_device_name(adv_bytes)
                        print(f"ble: found {name} (RSSI: {rssi})")
                        self._is_connecting = True
                        self.ble.gap_scan(None)
                        self.ble.gap_connect(addr_type, addr)

            elif event == _IRQ_PERIPHERAL_CONNECT:
                conn_handle, _, _ = data
                print("ble: connected to peripheral")
                self.conn_handle = conn_handle
                self._is_connecting = False
                self._chars_discovered = False
                self._descs_discovered = False
                self.ready = False
                self.ble.gattc_discover_services(conn_handle)

            elif event == _IRQ_PERIPHERAL_DISCONNECT:
                print("ble: disconnected from peripheral")
                self.conn_handle = None
                self.value_handle = None
                self.csc_start = None
                self.csc_end = None
                self.current_speed_kmh = 0.0
                self.ready = False
                self._is_connecting = False
                self._scan()

            elif event == _IRQ_GATTC_SERVICE_RESULT:
                conn_handle, start_handle, end_handle, uuid = data
                if uuid == bluetooth.UUID(0x1816):
                    self.csc_start = start_handle
                    self.csc_end = end_handle

            elif event == _IRQ_GATTC_SERVICE_DONE:
                if self.csc_start and not self._chars_discovered:
                    self._chars_discovered = True
                    self.ble.gattc_discover_characteristics(
                        self.conn_handle, self.csc_start, self.csc_end
                    )

            elif event == _IRQ_GATTC_CHARACTERISTIC_RESULT:
                conn_handle, def_handle, value_handle, properties, uuid = data
                if uuid == bluetooth.UUID(0x2A5B):
                    self.value_handle = value_handle

            elif event == _IRQ_GATTC_CHARACTERISTIC_DONE:
                if self.value_handle and not self._descs_discovered:
                    self._descs_discovered = True
                    self.ble.gattc_discover_descriptors(
                        self.conn_handle, self.value_handle, self.csc_end
                    )

            elif event == _IRQ_GATTC_DESCRIPTOR_RESULT:
                conn_handle, dsc_handle, uuid = data
                if uuid == bluetooth.UUID(0x2902):
                    self.ble.gattc_write(conn_handle, dsc_handle, b"\x01\x00", 0)
                    print("ble: notifications enabled")
                    self.ready = True
                    self.last_sys_time = time.ticks_ms()
                    self.last_rev_sys_time = time.ticks_ms()

            elif event == _IRQ_GATTC_NOTIFY:
                conn_handle, value_handle, notify_data = data
                if value_handle == self.value_handle:
                    raw_bytes = bytes(notify_data)
                    self._parse_csc(raw_bytes)

        except OSError:
            pass

    def _parse_csc(self, data):
        if len(data) < 7:
            return
        flags = data[0]
        if flags & 0x01:
            revs, ev_time = struct.unpack_from("<IH", data, 1)

            if self.last_revs is not None and self.last_ev_time is not None:
                d_revs = revs - self.last_revs
                if d_revs < 0:
                    d_revs += 4294967296

                d_time = ev_time - self.last_ev_time
                if d_time < 0:
                    d_time += 65536

                if d_time > 0 and d_revs > 0:
                    d_time_sec = d_time / 1024.0
                    speed_ms = (d_revs * self.wheel_circumference) / d_time_sec
                    self.current_speed_kmh = speed_ms * 3.6
                    self.last_rev_sys_time = time.ticks_ms()

            self.last_revs = revs
            self.last_ev_time = ev_time
            self.last_sys_time = time.ticks_ms()
