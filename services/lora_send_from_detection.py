import serial
import time
import platform
from models.detection_result import FruitDetection

# Auto-detect serial port based on OS
if platform.system() == "Windows":
    SERIAL_PORT = 'COM3'  # Common Windows LoRa port, adjust as needed
else:
    SERIAL_PORT = '/dev/ttyAMA0'  # Raspberry Pi default

BAUD_RATE = 9600
LORA_JOIN_TIMEOUT = 15

def send_command(ser, cmd, wait=1.2):
    ser.reset_input_buffer()
    ser.write(f"{cmd}\r\n".encode())
    time.sleep(wait)
    return ser.read_all().decode('utf-8', errors='ignore').strip()

def init_lora(ser):
    send_command(ser, "AT+RESET", 3)
    send_command(ser, "AT")
    send_command(ser, "AT+ID=DevEui,\"08413602ac691b1d\"")
    send_command(ser, "AT+ID=AppEui,\"487076da2a1cd10a\"")
    send_command(ser, "AT+KEY=APPKEY,\"8e143fa33284012bda216f040624430b\"")
    send_command(ser, "AT+MODE=LWOTAA")
    send_command(ser, "AT+DR=3")
    send_command(ser, "AT+CH=NUM,8-15")
    for ch in range(8):
        send_command(ser, f"AT+CH={ch},ON", 0.3)
    send_command(ser, "AT+POWER=14")
    send_command(ser, "AT+CLASS=A")

def join_lora_network(ser):
    send_command(ser, "AT+JOIN", 3)
    for _ in range(LORA_JOIN_TIMEOUT):
        time.sleep(1)
        if ser.in_waiting > 0:
            response = ser.read_all().decode('utf-8', errors='ignore')
            if 'Network joined' in response or 'JOIN: Done' in response:
                return True
    return False

def build_payload_from_detection(detection: FruitDetection, image_id: str) -> str:
    return ",".join([
        image_id,
        detection.class_name,
        f"{detection.confidence:.0f}",
        f"{detection.thermal_stats.min:.1f}" if detection.thermal_stats else "",
        f"{detection.thermal_stats.mean:.1f}" if detection.thermal_stats else "",
        f"{detection.thermal_stats.max:.1f}" if detection.thermal_stats else "",
        f"{detection.fst_data.fst:.1f}" if detection.fst_data and detection.fst_data.fst is not None else "",
        f"{detection.color_data.red_percent:.1f}" if detection.color_data else "",
        f"{detection.color_data.yellow_percent:.1f}" if detection.color_data else "",
        f"{detection.color_data.green_percent:.1f}" if detection.color_data else ""
    ])

def send_detection_over_lora(detection: FruitDetection, image_id: str, port: int = 1):
    print("[LoRa] Starting LoRa transmission...")
    ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=3)
    time.sleep(1)

    init_lora(ser)

    if not join_lora_network(ser):
        print("[LoRa] Join failed.")
        ser.close()
        return False

    payload = build_payload_from_detection(detection, image_id)
    hex_payload = payload.encode().hex()

    send_command(ser, f"AT+PORT={port}")
    response = send_command(ser, f"AT+MSGHEX={hex_payload}", 3)

    # Check for successful transmission indicators
    success_indicators = ["Start", "Done", "RXWIN1", "RXWIN2", "ACK", "OK"]
    response_upper = response.upper()
    transmission_success = any(indicator.upper() in response_upper for indicator in success_indicators)
    
    if transmission_success:
        print(f"[LoRa] Transmission successful: {payload}")
        if "RSSI" in response:
            print(f"[LoRa] Signal quality info: {response.strip()}")
    else:
        print(f"[LoRa] Transmission may have failed: {response.strip()}")
    
    ser.close()
    return transmission_success
