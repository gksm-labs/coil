import adafruit_rfm9x
import config
import machine
from adafruit_gps import GPS
from adafruit_mcp2515 import MCP2515


class NativeSPI:
    def __init__(self, spi_id, sck, mosi, miso):
        self.spi = machine.SPI(
            spi_id,
            baudrate=5000000,
            sck=machine.Pin(sck),
            mosi=machine.Pin(mosi),
            miso=machine.Pin(miso),
        )

    def try_lock(self):
        return True

    def unlock(self):
        pass

    def configure(self, baudrate=100000, polarity=0, phase=0, bits=8):
        self.spi.init(baudrate=baudrate, polarity=polarity, phase=phase)

    def write(self, buf, start=0, end=None):
        if end is None:
            end = len(buf)
        self.spi.write(buf[start:end])

    def readinto(self, buf, start=0, end=None, write_value=0):
        if end is None:
            end = len(buf)
        length = end - start
        out_buf = bytearray([write_value] * length)
        in_buf = bytearray(length)
        self.spi.write_readinto(out_buf, in_buf)
        buf[start:end] = in_buf

    def write_readinto(
        self, buffer_out, buffer_in, out_start=0, out_end=None, in_start=0, in_end=None
    ):
        if out_end is None:
            out_end = len(buffer_out)
        if in_end is None:
            in_end = len(buffer_in)
        out_buf = buffer_out[out_start:out_end]
        in_buf = bytearray(in_end - in_start)
        self.spi.write_readinto(out_buf, in_buf)
        buffer_in[in_start:in_end] = in_buf


class NativePin:
    def __init__(self, pin_num):
        self.pin = machine.Pin(pin_num, machine.Pin.OUT)
        self.pin.value(1)

    def switch_to_output(self, value=False):
        self.pin.init(machine.Pin.OUT)
        self.pin.value(value)

    def switch_to_input(self, pull=None):
        self.pin.init(machine.Pin.IN)

    @property
    def value(self):
        return bool(self.pin.value())

    @value.setter
    def value(self, val):
        self.pin.value(int(val))


class NativeUART:
    def __init__(self, uart_id, tx, rx, baudrate, rxbuf=64, timeout=0):
        self.uart = machine.UART(
            uart_id,
            baudrate=baudrate,
            tx=machine.Pin(tx),
            rx=machine.Pin(rx),
            rxbuf=rxbuf,
            timeout=int(timeout * 1000),
        )

    @property
    def in_waiting(self):
        return self.uart.any()

    def read(self, count=None):
        if count is None:
            return self.uart.read()
        return self.uart.read(count)

    def readline(self):
        return self.uart.readline()

    def write(self, buf):
        self.uart.write(buf)


def init_lora():
    spi = NativeSPI(0, config.LORA_SCK, config.LORA_MOSI, config.LORA_MISO)
    cs = NativePin(config.LORA_CS)
    rst = NativePin(config.LORA_RESET)
    try:
        rfm = adafruit_rfm9x.RFM9x(spi, cs, rst, config.LORA_FREQ)
        rfm.tx_power = config.LORA_POWER
        rfm.spreading_factor = config.LORA_SF
        rfm.signal_bandwidth = config.LORA_BW
        rfm.coding_rate = config.LORA_CR
        rfm.enable_crc = True
        print("lora success!")
        return rfm
    except Exception as e:
        print(f"lora error: {e}")
        return None


def init_can():
    spi = NativeSPI(1, config.CAN_SCK, config.CAN_MOSI, config.CAN_MISO)
    cs = NativePin(config.CAN_CS)
    try:
        mcp = MCP2515(spi, cs, baudrate=config.CAN_BAUDRATE)
        print("can success!")
        return mcp
    except Exception as e:
        print(f"can error: {e}")
        return None


def init_uart():
    uart = NativeUART(
        0, config.UART_TX, config.UART_RX, config.UART_BAUDRATE, rxbuf=2048
    )
    print("uart success!")
    return uart


def init_gps():
    try:
        uart = NativeUART(
            1, config.GPS_TX, config.GPS_RX, config.GPS_BAUDRATE, timeout=0.1
        )
        gps = GPS(uart, debug=False)
        gps.send_command(b"PMTK314,0,1,0,1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0")
        gps.send_command(b"PMTK220,1000")
        print("gps success!")
        return gps
    except Exception as e:
        print(f"gps error: {e}")
        return None


def init_led():
    led = machine.Pin(config.LED, machine.Pin.OUT)
    return led
