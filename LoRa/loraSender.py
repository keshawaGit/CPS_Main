# File: lora_e5_payload_send.py

import serial
import time
import base64

# --- Configuration ---
SERIAL_PORT = '/dev/ttyAMA0'
BAUD_RATE = 9600
JOIN_TIMEOUT = 45

# --- Initialize Serial ---
ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=3)
time.sleep(2)

# --- Command Sender ---
def send_command(cmd, wait_time=1.5):
    print(f"[{time.strftime('%H:%M:%S')}] >> {cmd}")
    ser.reset_input_buffer()
    ser.write(f"{cmd}\r\n".encode())
    time.sleep(wait_time)
    response = ser.read_all().decode('utf-8', errors='ignore').strip()
    print(f"[{time.strftime('%H:%M:%S')}] << {response}")
    return response

# --- LoRa-E5 Setup ---
print("\n[INIT] LoRa-E5 OTAA Setup\n")
send_command("AT+RESET")
time.sleep(5)

send_command("AT")
send_command("AT+VER")
send_command("AT+ID=DevEui,\"d53c812d473ec40b\"")
send_command("AT+ID=AppEui,\"2259e6c515761218\"")
send_command("AT+KEY=APPKEY,\"c6936d7ed9ffa81948e114eb0b335ee0\"")
send_command("AT+MODE=LWOTAA")
send_command("AT+DR=3")
send_command("AT+CH=NUM,0-7")
for ch in range(8):
    send_command(f"AT+CH={ch},ON", 0.5)
send_command("AT+POWER=14")
send_command("AT+CLASS=A")
send_command("AT+CFM=0")
send_command("AT+CFS=0")
send_command("AT+FCU=0")
send_command("AT+FCD=0")

# --- OTAA Join ---
print("\n[JOIN] Attempting OTAA join\n")
send_command("AT+JOIN", 3)
join_successful = False
for _ in range(JOIN_TIMEOUT):
    time.sleep(1)
    if ser.in_waiting > 0:
        join_response = ser.read_all().decode('utf-8', errors='ignore').strip()
        print(f"[{time.strftime('%H:%M:%S')}] Join: {join_response}")
        if 'Network joined' in join_response or 'JOIN: Done' in join_response:
            join_successful = True
            break
        elif 'failed' in join_response.lower():
            break

if not join_successful:
    print("❌ Join failed.")
    ser.close()
    exit(1)

# --- Dummy Payload ---
payload = {
    "ImageID": 1234,
    "FruitType": "Apple",
    "Confidence": 85,
    "ThermalMin_C": 28.5,
    "ThermalAvg_C": 32.2,
    "ThermalMax_C": 35.1,
    "FST_C": 36.0,
    "RedPercent": 12.5,
    "YellowPercent": 30.0,
    "GreenPercent": 57.5
}

# Format: comma-separated, then base64-encoded
csv_data = "{ImageID},{FruitType},{Confidence},{ThermalMin_C},{ThermalAvg_C},{ThermalMax_C},{FST_C},{RedPercent},{YellowPercent},{GreenPercent}".format(**payload)
hex_payload = csv_data.encode().hex()

# --- Send Data ---
print("\n[SEND] Transmitting dummy sensor payload\n")
send_command("AT+PORT=1")
response = send_command(f"AT+MSGHEX={hex_payload}", 3)

# Monitor for success
for _ in range(15):
    time.sleep(1)
    if ser.in_waiting > 0:
        result = ser.read_all().decode('utf-8', errors='ignore').strip()
        print(f"[{time.strftime('%H:%M:%S')}] Uplink: {result}")
        if "Done" in result:
            print("✅ Payload sent successfully!")
            break
        elif "ERROR" in result:
            print("❌ Failed to send data.")
            break

ser.close()
print("[DONE] Transmission complete.")
