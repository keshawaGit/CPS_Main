import serial
import time

# Comprehensive OTAA debugging
ser = serial.Serial('/dev/ttyAMA0', 9600, timeout=3)
time.sleep(2)

def send_command(cmd):
    print(f"[{time.strftime('%H:%M:%S')}] Sending: {cmd}")
    ser.reset_input_buffer()
    ser.write(f"{cmd}\r\n".encode())
    time.sleep(1.5)
    response = ser.read_all().decode('utf-8', errors='ignore').strip()
    print(f"[{time.strftime('%H:%M:%S')}] Response: {response}")
    return response

print("=== Comprehensive OTAA Debug ===")
print("Systematically debugging OTAA data transmission...")
print()

# Step 1: Complete device reset and configuration
print("STEP 1: Complete Device Reset")
send_command("AT+RESET")
time.sleep(3)

# Step 2: Set credentials
print("\nSTEP 2: Setting Credentials")
send_command('AT+ID=DevEui,"d53c812d473ec40b"')
send_command('AT+ID=AppEui,"2259e6c515761218"')
send_command('AT+KEY=APPKEY,"c6936d7ed9ffa81948e114eb0b335ee0"')

# Step 3: Reset all counters and settings
print("\nSTEP 3: Resetting Counters")
send_command("AT+FCU=0")  # Reset uplink frame counter
send_command("AT+FCD=0")  # Reset downlink frame counter

# Step 4: Configure OTAA settings
print("\nSTEP 4: OTAA Configuration")
send_command("AT+MODE=LWOTAA")
send_command("AT+DR=US915")
send_command("AT+DR=1")  # Try DR1 instead of DR3 (SF9 vs SF7)
send_command("AT+CH=NUM,0-7")  # Sub-band 1
send_command("AT+POWER=14")
send_command("AT+CLASS=A")
send_command("AT+PORT=1")

# Step 5: Set specific OTAA parameters
print("\nSTEP 5: OTAA-Specific Settings")
send_command("AT+DELAY=RX1,1")  # RX1 delay 1 second
send_command("AT+DELAY=RX2,2")  # RX2 delay 2 seconds
send_command("AT+RXWIN2=923.3,8")  # RX2 window: 923.3MHz, DR8

# Step 6: Verify configuration
print("\nSTEP 6: Configuration Verification")
send_command("AT+ID")
send_command("AT+DR")
send_command("AT+CH")
send_command("AT+FCU")
send_command("AT+FCD")
send_command("AT+RXWIN1")
send_command("AT+RXWIN2")

# Step 7: Join with detailed monitoring
print(f"\nSTEP 7: OTAA Join")
print("📡 Starting join process...")

response = send_command("AT+JOIN")
join_successful = False
current_devaddr = None

for i in range(45):  # Extended timeout
    time.sleep(1)
    if ser.in_waiting > 0:
        join_response = ser.read_all().decode('utf-8', errors='ignore').strip()
        print(f"[{time.strftime('%H:%M:%S')}] Join: {join_response}")
        
        if 'Network joined' in join_response:
            print(f"✅ OTAA Join successful!")
            join_successful = True
            
            # Extract DevAddr
            if 'DevAddr' in join_response:
                current_devaddr = join_response.split('DevAddr ')[1].split('\n')[0].split(' ')[0]
                print(f"📋 DevAddr: {current_devaddr}")
            
            # Step 8: Immediate post-join verification
            print(f"\nSTEP 8: Post-Join Verification")
            time.sleep(2)  # Small delay for session establishment
            
            # Check session state
            id_response = send_command("AT+ID")
            print(f"Session state: {id_response}")
            
            # Check frame counters after join
            fcu_response = send_command("AT+FCU")
            fcd_response = send_command("AT+FCD")
            
            # Step 9: First data transmission attempt
            print(f"\nSTEP 9: First Data Transmission")
            message1 = "OTAA_Test_1"
            hex1 = message1.encode().hex()
            
            print(f"📤 Sending: '{message1}' -> {hex1}")
            ser.write(f"AT+MSGHEX=1,{hex1}\r\n".encode())
            
            # Detailed monitoring of first send
            send_success = False
            for j in range(20):
                time.sleep(1)
                if ser.in_waiting > 0:
                    send_resp = ser.read_all().decode('utf-8', errors='ignore').strip()
                    print(f"[{time.strftime('%H:%M:%S')}] Send1: {send_resp}")
                    
                    if "Done" in send_resp:
                        print("✅ First message sent!")
                        send_success = True
                        break
                    elif "ERROR" in send_resp or "FAIL" in send_resp:
                        print(f"❌ First message failed: {send_resp}")
                        break
            
            if send_success:
                # Step 10: Second data transmission
                print(f"\nSTEP 10: Second Data Transmission")
                time.sleep(3)
                
                message2 = "OTAA_Test_2"
                hex2 = message2.encode().hex()
                
                print(f"📤 Sending: '{message2}' -> {hex2}")
                ser.write(f"AT+MSGHEX=1,{hex2}\r\n".encode())
                
                for k in range(15):
                    time.sleep(1)
                    if ser.in_waiting > 0:
                        send2_resp = ser.read_all().decode('utf-8', errors='ignore').strip()
                        print(f"[{time.strftime('%H:%M:%S')}] Send2: {send2_resp}")
                        
                        if "Done" in send2_resp:
                            print("✅ Second message sent!")
                            break
                        elif "ERROR" in send2_resp:
                            print(f"❌ Second message failed: {send2_resp}")
                            break
                
                # Step 11: Frame counter check
                print(f"\nSTEP 11: Final Frame Counter Check")
                final_fcu = send_command("AT+FCU")
                print(f"Final uplink counter: {final_fcu}")
            
            break
            
        elif 'failed' in join_response.lower():
            print("❌ OTAA Join failed")
            break

# Summary
print(f"\n{'='*60}")
print("📊 OTAA DEBUG SUMMARY:")
print(f"{'='*60}")
print(f"• Join successful: {join_successful}")
if current_devaddr:
    print(f"• DevAddr: {current_devaddr}")
print("• Data rate: DR1 (SF9/125kHz)")
print("• Channels: 0-7 (Sub-band 1)")
print("• Frame counters reset before join")
print()

if join_successful:
    print("🔍 NEXT STEPS:")
    print("1. Check ChirpStack → ThermalCam1 → LoRaWAN frames")
    print("2. Monitor ChirpStack logs: sudo journalctl -u chirpstack -f")
    print("3. Look for 'Uplink received f_type=UnconfirmedDataUp'")
    print()
    print("💡 If still no data in ChirpStack:")
    print("• Frame counter validation issue")
    print("• Device profile RX2 settings wrong")  
    print("• ChirpStack dropping packets for some reason")
else:
    print("❌ Join failed - fix join issue first")

ser.close()
print("Comprehensive OTAA debug completed.")