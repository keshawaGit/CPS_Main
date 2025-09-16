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
LORA_JOIN_TIMEOUT = 10  # Reduced from 15 to 10 seconds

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
    # Check if already connected first
    send_command(ser, "AT+NJS?", 1)
    response = send_command(ser, "AT+NJS?", 1)
    if "NJS: 1" in response:
        print("[LoRa] Already connected to network")
        return True
    
    print("[LoRa] Joining network...")
    send_command(ser, "AT+JOIN", 3)
    for attempt in range(LORA_JOIN_TIMEOUT):
        time.sleep(1)
        if ser.in_waiting > 0:
            response = ser.read_all().decode('utf-8', errors='ignore')
            if 'Network joined' in response or 'JOIN: Done' in response:
                print("[LoRa] Successfully joined network")
                return True
        print(f"[LoRa] Join attempt {attempt + 1}/{LORA_JOIN_TIMEOUT}...")
    
    print("[LoRa] Failed to join network")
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
    
    max_attempts = 3
    for attempt in range(max_attempts):
        try:
            ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=3)
            time.sleep(1)

            init_lora(ser)

            if not join_lora_network(ser):
                print(f"[LoRa] Join failed on attempt {attempt + 1}")
                ser.close()
                if attempt < max_attempts - 1:
                    print("[LoRa] Retrying in 5 seconds...")
                    time.sleep(5)
                    continue
                else:
                    return False

            payload = build_payload_from_detection(detection, image_id)
            hex_payload = payload.encode().hex()

            send_command(ser, f"AT+PORT={port}")
            response = send_command(ser, f"AT+MSGHEX={hex_payload}", 3)

            # Check for "Please join network first" error
            if "Please join network first" in response:
                print(f"[LoRa] Network connection lost on attempt {attempt + 1}, will retry...")
                ser.close()
                if attempt < max_attempts - 1:
                    time.sleep(5)
                    continue
                else:
                    return False

            # Check for successful transmission indicators
            success_indicators = ["Start", "Done", "RXWIN1", "RXWIN2", "ACK", "OK"]
            response_upper = response.upper()
            transmission_success = any(indicator.upper() in response_upper for indicator in success_indicators)
            
            if transmission_success:
                print(f"[LoRa] Transmission successful: {payload}")
                if "RSSI" in response:
                    print(f"[LoRa] Signal quality info: {response.strip()}")
                ser.close()
                return True
            else:
                print(f"[LoRa] Transmission may have failed: {response.strip()}")
                ser.close()
                if attempt < max_attempts - 1:
                    print("[LoRa] Retrying in 5 seconds...")
                    time.sleep(5)
                    continue
                else:
                    return False
                    
        except Exception as e:
            print(f"[LoRa] Error on attempt {attempt + 1}: {e}")
            try:
                ser.close()
            except:
                pass
            if attempt < max_attempts - 1:
                print("[LoRa] Retrying in 5 seconds...")
                time.sleep(5)
                continue
            else:
                return False
    
    return False
