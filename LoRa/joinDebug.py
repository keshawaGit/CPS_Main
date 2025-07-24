import serial
import time

# Minimal LoRa-E5 test with error handling
ser = serial.Serial('/dev/ttyAMA0', 9600, timeout=2)
time.sleep(2)

def send_command(cmd):
    print(f"Sending: {cmd}")
    
    # Clear any existing data
    ser.reset_input_buffer()
    
    # Send command
    ser.write(f"{cmd}\r\n".encode())
    time.sleep(1.5)
    
    # Read response with error handling
    try:
        response = ser.read_all().decode('utf-8', errors='ignore').strip()
    except Exception as e:
        print(f"Decode error: {e}")
        # Try reading raw bytes
        raw_data = ser.read_all()
        print(f"Raw bytes: {raw_data}")
        response = str(raw_data)
    
    print(f"Response: {response}")
    print("-" * 40)
    return response

print("=== Minimal LoRa-E5 Test ===")

# Clear buffer and test basic communication
ser.reset_input_buffer()
time.sleep(1)

send_command("AT")

# Rest of the test...
send_command("AT+VER")
send_command('AT+ID=DevEui,"d53c812d473ec40b"')
send_command('AT+ID=AppEui,"2259e6c515761218"')
send_command('AT+KEY=APPKEY,"c6936d7ed9ffa81948e114eb0b335ee0"')

send_command("AT+MODE=LWOTAA")
send_command("AT+DR=US915")
send_command("AT+DR=3")
send_command("AT+CH=NUM,0-7")
send_command("AT+POWER=14")
send_command("AT+CLASS=A")
send_command("AT+PORT=1")

print("\n=== Attempting Join ===")
response = send_command("AT+JOIN")

print("Waiting for join response...")
for i in range(30):
    time.sleep(1)
    if ser.in_waiting > 0:
        try:
            join_response = ser.read_all().decode('utf-8', errors='ignore').strip()
            print(f"Join update: {join_response}")
            if 'joined' in join_response.lower():
                print("✅ SUCCESS: Device joined!")
                break
            elif 'failed' in join_response.lower():
                print("❌ Join failed")
                break
        except Exception as e:
            print(f"Error reading join response: {e}")

ser.close()
print("Test completed.")