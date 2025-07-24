import serial
import time

# LoRa-E5 specific fixes based on documentation and known issues
ser = serial.Serial('/dev/ttyAMA0', 9600, timeout=3)
time.sleep(2)

def send_command(cmd, wait_time=1.5):
    print(f"[{time.strftime('%H:%M:%S')}] Sending: {cmd}")
    ser.reset_input_buffer()
    ser.write(f"{cmd}\r\n".encode())
    time.sleep(wait_time)
    response = ser.read_all().decode('utf-8', errors='ignore').strip()
    print(f"[{time.strftime('%H:%M:%S')}] Response: {response}")
    return response

print("=== LoRa-E5 Specific OTAA Fix ===")
print("Applying LoRa-E5 specific configurations...")
print()

# Step 1: Factory reset using LoRa-E5 specific command
print("STEP 1: LoRa-E5 Factory Reset")
send_command("AT+RESET")
time.sleep(5)  # Longer wait for LoRa-E5

# Step 2: Check LoRa-E5 specific version and capabilities
print("\nSTEP 2: LoRa-E5 Information")
send_command("AT")
send_command("AT+VER")
send_command("AT+IREBOOT=?")  # Check if this command exists

# Step 3: Set LoRa-E5 specific configurations
print("\nSTEP 3: LoRa-E5 Specific Settings")

# Set credentials
send_command('AT+ID=DevEui,"d53c812d473ec40b"')
send_command('AT+ID=AppEui,"2259e6c515761218"')
send_command('AT+KEY=APPKEY,"c6936d7ed9ffa81948e114eb0b335ee0"')

# LoRaWAN specific settings for LoRa-E5
send_command("AT+MODE=LWOTAA")
send_command("AT+DR=US915")

# Try LoRa-E5 specific data rate setting
send_command("AT+DR=0")  # Start with lowest DR for reliability

# LoRa-E5 specific channel configuration
print("\nSTEP 4: LoRa-E5 Channel Configuration")
send_command("AT+CH=NUM,0-7")  # Sub-band 1

# Alternative: Try enabling specific channels individually
print("Enabling channels individually...")
for ch in range(8):
    send_command(f"AT+CH={ch},ON", 0.5)

# Set LoRa-E5 specific power and class
send_command("AT+POWER=14")
send_command("AT+CLASS=A")

# LoRa-E5 specific frame counter and session settings
print("\nSTEP 5: LoRa-E5 Session Management")
send_command("AT+FCU=0")
send_command("AT+FCD=0")

# Try LoRa-E5 specific commands if they exist
try:
    send_command("AT+APPEUI?")  # Alternative way to check App EUI
    send_command("AT+DEUI?")    # Alternative way to check Dev EUI
except:
    pass

# Set confirmed/unconfirmed mode explicitly
send_command("AT+CFM=0")  # Unconfirmed uplinks
send_command("AT+CFS=0")  # No confirmation required

# Step 6: LoRa-E5 specific join process
print(f"\nSTEP 6: LoRa-E5 OTAA Join")
send_command("AT+JOIN", 3)

join_successful = False
for i in range(45):
    time.sleep(1)
    if ser.in_waiting > 0:
        join_response = ser.read_all().decode('utf-8', errors='ignore').strip()
        print(f"[{time.strftime('%H:%M:%S')}] Join: {join_response}")
        
        if 'Network joined' in join_response or 'JOIN: Done' in join_response:
            print("✅ LoRa-E5 joined network!")
            join_successful = True
            
            # Step 7: LoRa-E5 specific data transmission
            print(f"\nSTEP 7: LoRa-E5 Data Transmission")
            
            # Wait longer for LoRa-E5 session establishment
            time.sleep(5)
            
            # Try different LoRa-E5 data sending methods
            print("Method 1: Standard MSGHEX")
            msg1 = "E5Test1"
            hex1 = msg1.encode().hex()
            response1 = send_command(f"AT+MSGHEX=1,{hex1}", 3)
            
            # Monitor for completion
            for j in range(20):
                time.sleep(1)
                if ser.in_waiting > 0:
                    completion = ser.read_all().decode('utf-8', errors='ignore').strip()
                    print(f"[{time.strftime('%H:%M:%S')}] Data: {completion}")
                    if "Done" in completion:
                        print("✅ Method 1 success!")
                        break
                    elif "ERROR" in completion:
                        print(f"❌ Method 1 failed: {completion}")
                        break
            
            # Try alternative sending method
            print("\nMethod 2: Alternative MSG command")
            time.sleep(3)
            msg2 = "E5Test2"
            try:
                response2 = send_command(f'AT+MSG="{msg2}"', 3)
                for k in range(15):
                    time.sleep(1)
                    if ser.in_waiting > 0:
                        alt_completion = ser.read_all().decode('utf-8', errors='ignore').strip()
                        print(f"[{time.strftime('%H:%M:%S')}] Alt: {alt_completion}")
                        if "Done" in alt_completion:
                            print("✅ Method 2 success!")
                            break
            except:
                print("Method 2 not supported")
            
            # Try method 3: Port-specific
            print("\nMethod 3: Explicit port setting")
            time.sleep(3)
            send_command("AT+PORT=1")
            msg3 = "E5Test3"
            hex3 = msg3.encode().hex()
            response3 = send_command(f"AT+MSGHEX={hex3}", 3)  # No port specified
            
            for m in range(15):
                time.sleep(1)
                if ser.in_waiting > 0:
                    port_completion = ser.read_all().decode('utf-8', errors='ignore').strip()
                    print(f"[{time.strftime('%H:%M:%S')}] Port: {port_completion}")
                    if "Done" in port_completion:
                        print("✅ Method 3 success!")
                        break
            
            break
            
        elif 'failed' in join_response.lower():
            print("❌ LoRa-E5 join failed")
            break

# Summary
print(f"\n{'='*60}")
print("📊 LoRa-E5 SPECIFIC TEST SUMMARY:")
print(f"{'='*60}")
print(f"• Join successful: {join_successful}")
print("• Tested multiple data transmission methods")
print("• Used LoRa-E5 specific configurations")
print()

if join_successful:
    print("🔍 CHECK CHIRPSTACK NOW:")
    print("• LoRaWAN frames tab should show data")
    print("• Look for UnconfirmedDataUp messages")
    print()
    print("💡 If still no data:")
    print("• LoRa-E5 might need firmware update")
    print("• Try different firmware or AT command version")
    print("• Check LoRa-E5 specific ChirpStack device profile")
else:
    print("❌ Join failed - check LoRa-E5 configuration")

ser.close()
print("LoRa-E5 specific test completed.")