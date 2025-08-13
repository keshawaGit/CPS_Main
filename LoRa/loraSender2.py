# File: lora_e5_payload_send.py

import serial
import time
import sys

SERIAL_PORT = '/dev/ttyAMA0'
BAUD_RATE = 9600

# --- Command Sender ---
def send_command(cmd, wait_time=1.2):
    ser.reset_input_buffer()
    ser.write(f"{cmd}\r\n".encode())
    time.sleep(wait_time)
    return ser.read_all().decode('utf-8', errors='ignore').strip()

# --- Init Serial ---
ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=3)
time.sleep(1)

print("[LoRa] Initializing...")

# --- Essential Configuration ---
send_command("AT+RESET", 3)
send_command("AT")
send_command("AT+ID=DevEui,\"d53c812d473ec40b\"")
send_command("AT+ID=AppEui,\"2259e6c515761218\"")
send_command("AT+KEY=APPKEY,\"c6936d7ed9ffa81948e114eb0b335ee0\"")
send_command("AT+MODE=LWOTAA")
send_command("AT+DR=3")
send_command("AT+CH=NUM,8-15")
for ch in range(8):
    send_command(f"AT+CH={ch},ON", 0.3)
send_command("AT+POWER=14")
send_command("AT+CLASS=A")

print("[LoRa] Joining network...")
send_command("AT+JOIN", 3)

joined = False
for _ in range(15):
    time.sleep(1)
    if ser.in_waiting > 0:
        resp = ser.read_all().decode('utf-8', errors='ignore')
        if 'Network joined' in resp or 'JOIN: Done' in resp:
            joined = True
            break

if not joined:
    print("[LoRa] Join failed. Retrying...")
    send_command("AT+JOIN", 3)
    for _ in range(15):
        time.sleep(1)
        if ser.in_waiting > 0:
            resp = ser.read_all().decode('utf-8', errors='ignore')
            if 'Network joined' in resp or 'JOIN: Done' in resp:
                joined = True
                break

if not joined:
    print("[LoRa] Join failed after retry. Exiting.")
    ser.close()
    sys.exit(1)

# --- Send Payload ---
print("[LoRa] Sending data...")

# Get optional CLI payload and port
payload = sys.argv[1] if len(sys.argv) > 1 else "1234,Apple,85,28.5,32.2,35.1,36.0,12.5,30.0,57.5"
port = sys.argv[2] if len(sys.argv) > 2 else "1"

hex_payload = payload.encode().hex()
send_command(f"AT+PORT={port}")
send_command(f"AT+MSGHEX={hex_payload}", 3)

print("[LoRa] Data sent.")
ser.close()
