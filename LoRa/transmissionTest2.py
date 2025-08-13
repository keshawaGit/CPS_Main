import serial
import time

# US915 Sub-band and RX1 Channel Debug for RAK Gateway + ChirpStack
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

def get_detailed_channel_info():
    """Get comprehensive channel and RX window information"""
    print("\n📡 DETAILED CHANNEL & RX CONFIGURATION:")
    
    # Get all channel info
    ch_response = send_command("AT+CH")
    print(f"📋 Channel Status: {ch_response}")
    
    # Get RX window details - critical for RAK gateway compatibility
    rxwin1_resp = send_command("AT+RXWIN1")
    rxwin2_resp = send_command("AT+RXWIN2")
    print(f"🔽 RX1 Window: {rxwin1_resp}")
    print(f"🔽 RX2 Window: {rxwin2_resp}")
    
    # Get frequency plan details
    dr_resp = send_command("AT+DR")
    print(f"📊 Data Rate Config: {dr_resp}")
    
    return {
        'channels': ch_response,
        'rx1': rxwin1_resp,
        'rx2': rxwin2_resp,
        'datarate': dr_resp
    }

def test_subband_with_rx_debug(subband_num, channels, rx1_channel, description):
    """Test sub-band with specific focus on RX1 channel configuration"""
    print(f"\n{'='*90}")
    print(f"🧪 TESTING SUB-BAND {subband_num}: {description}")
    print(f"📡 Uplink Channels: {channels}")
    print(f"🔽 Expected RX1 Channel: {rx1_channel} (903.0 MHz)")
    print(f"{'='*90}")
    
    # Device reset
    print(f"\n🔄 Device Reset...")
    send_command("AT+RESET")
    time.sleep(3)
    
    # Credentials
    print(f"🔐 Setting Credentials...")
    send_command('AT+ID=DevEui,"d53c812d473ec40b"')
    send_command('AT+ID=AppEui,"2259e6c515761218"')
    send_command('AT+KEY=APPKEY,"c6936d7ed9ffa81948e114eb0b335ee0"')
    
    # Reset counters
    send_command("AT+FCU=0")
    send_command("AT+FCD=0")
    
    # Configure basic OTAA
    print(f"⚙️ Basic OTAA Configuration...")
    send_command("AT+MODE=LWOTAA")
    send_command("AT+DR=US915")
    send_command("AT+CLASS=A")
    send_command("AT+PORT=1")
    send_command("AT+POWER=14")
    
    # Critical: Set specific sub-band channels
    print(f"📡 Setting Sub-band {subband_num} Channels...")
    send_command(f"AT+CH=NUM,{channels}")
    
    # IMPORTANT: Configure RX windows to match RAK gateway expectations
    print(f"🔽 Configuring RX Windows for RAK Gateway...")
    send_command("AT+DR=1")  # SF9/125kHz - good for testing
    
    # RX1 settings - critical for RAK gateway compatibility
    send_command("AT+DELAY=RX1,1")  # 1 second delay
    send_command("AT+DELAY=RX2,2")  # 2 second delay
    
    # US915 RX2 standard settings
    send_command("AT+RXWIN2=923.3,8")  # 923.3MHz, DR8 (SF12/500kHz)
    
    # Get detailed config before join
    config_info = get_detailed_channel_info()
    
    # OTAA Join with detailed monitoring
    print(f"\n🔗 OTAA JOIN ATTEMPT (Sub-band {subband_num})...")
    print(f"🎯 Target: Use uplink channels {channels}, expect RX1 on channel {rx1_channel}")
    
    join_response = send_command("AT+JOIN")
    join_successful = False
    join_details = {
        'subband': subband_num,
        'uplink_channels': channels,
        'expected_rx1': rx1_channel,
        'config': config_info
    }
    
    # Extended join monitoring with RX analysis
    for i in range(60):
        time.sleep(1)
        if ser.in_waiting > 0:
            response = ser.read_all().decode('utf-8', errors='ignore').strip()
            print(f"[{time.strftime('%H:%M:%S')}] Join: {response}")
            
            # Parse join response for critical details
            if 'Network joined' in response:
                print(f"✅ SUB-BAND {subband_num} JOIN SUCCESSFUL!")
                join_successful = True
                
                # Extract all critical join information
                lines = response.split('\n')
                for line in lines:
                    line = line.strip()
                    if 'DevAddr' in line:
                        devaddr = line.split('DevAddr ')[1].split()[0] if 'DevAddr ' in line else 'Unknown'
                        join_details['DevAddr'] = devaddr
                        print(f"🏷️  DevAddr: {devaddr}")
                    
                    if 'NetID' in line:
                        netid = line.split('NetID ')[1].split()[0] if 'NetID ' in line else 'Unknown'
                        join_details['NetID'] = netid
                        print(f"🌐 NetID: {netid}")
                    
                    # Look for channel information in join response
                    if any(keyword in line.upper() for keyword in ['CHANNEL', 'CH', 'FREQ']):
                        join_details['Join_Channel_Info'] = line
                        print(f"📡 Join Channel Info: {line}")
                
                # Immediate post-join verification
                print(f"\n📊 POST-JOIN SESSION VERIFICATION:")
                time.sleep(2)
                
                # Check session establishment
                session_resp = send_command("AT+ID")
                join_details['Session_Info'] = session_resp
                
                # Verify frame counters
                fcu_resp = send_command("AT+FCU")
                fcd_resp = send_command("AT+FCD")
                join_details['FCU_After_Join'] = fcu_resp
                join_details['FCD_After_Join'] = fcd_resp
                
                print(f"📈 FCU: {fcu_resp}, FCD: {fcd_resp}")
                
                # Critical: Test data transmission to verify RX1 channel works
                print(f"\n📤 TESTING DATA TRANSMISSION (RX1 Channel {rx1_channel} verification)...")
                
                tx_results = []
                for msg_num in range(1, 4):
                    message = f"SB{subband_num}_RX{rx1_channel}_Msg{msg_num}"
                    hex_msg = message.encode().hex()
                    
                    print(f"\n📨 TX {msg_num}: '{message}' -> {hex_msg}")
                    print(f"🎯 Expected: Uplink on channel {channels.split('-')[0]}-{channels.split('-')[1]}, RX1 response on channel {rx1_channel}")
                    
                    tx_start_time = time.time()
                    ser.write(f"AT+MSGHEX=1,{hex_msg}\r\n".encode())
                    
                    tx_success = False
                    downlink_received = False
                    tx_details = {}
                    
                    for j in range(25):  # Extended timeout for TX + RX
                        time.sleep(1)
                        if ser.in_waiting > 0:
                            tx_resp = ser.read_all().decode('utf-8', errors='ignore').strip()
                            elapsed = time.time() - tx_start_time
                            print(f"[{time.strftime('%H:%M:%S')}] TX{msg_num} (+{elapsed:.1f}s): {tx_resp}")
                            
                            # Analyze TX response for channel and RX info
                            if "Done" in tx_resp:
                                tx_success = True
                                tx_details['Status'] = 'Success'
                                tx_details['Response'] = tx_resp
                                print(f"✅ Message {msg_num} transmitted successfully!")
                                
                                # Look for RX or downlink info
                                if any(keyword in tx_resp.upper() for keyword in ['RX', 'DOWNLINK', 'ACK']):
                                    downlink_received = True
                                    tx_details['Downlink'] = 'Received'
                                    print(f"📥 Downlink detected in response!")
                                
                                break
                                
                            elif "ERROR" in tx_resp or "FAIL" in tx_resp:
                                tx_details['Status'] = 'Failed'
                                tx_details['Error'] = tx_resp
                                print(f"❌ Message {msg_num} failed: {tx_resp}")
                                break
                                
                            elif any(keyword in tx_resp.upper() for keyword in ['RX', 'DOWNLINK']):
                                # Separate downlink message
                                downlink_received = True
                                tx_details['Separate_Downlink'] = tx_resp
                                print(f"📥 Separate downlink received: {tx_resp}")
                    
                    if not tx_success:
                        tx_details['Status'] = 'Timeout'
                        print(f"⏰ Message {msg_num} timeout - no TX confirmation")
                    
                    tx_details['Downlink_Received'] = downlink_received
                    tx_results.append({f'Message_{msg_num}': tx_details})
                    
                    time.sleep(3)  # Gap between messages
                
                join_details['TX_Results'] = tx_results
                
                # Final frame counter check
                final_fcu = send_command("AT+FCU")
                join_details['Final_FCU'] = final_fcu
                
                break
                
            elif any(fail_keyword in response.lower() for fail_keyword in ['failed', 'join failed', 'timeout']):
                join_details['Join_Error'] = response
                print(f"❌ SUB-BAND {subband_num} JOIN FAILED: {response}")
                break
    
    if not join_successful:
        if 'Join_Error' not in join_details:
            join_details['Join_Error'] = 'Join timeout - no response received'
            print(f"⏰ SUB-BAND {subband_num} JOIN TIMEOUT")
    
    join_details['Join_Successful'] = join_successful
    return join_details

def main():
    print("=== RAK GATEWAY + CHIRPSTACK US915 SUB-BAND DEBUG ===")
    print("Specifically testing RX1 channel compatibility")
    print("RAK Gateway Config: Channels 0-15 + 64-65")
    print("ChirpStack Region: us915_0")
    print()
    
    # US915 sub-band definitions with RX1 channel mapping
    subbands = [
        {
            'num': 1,
            'channels': '0-7',
            'rx1_channel': 64,
            'description': 'Channels 0-7 → RX1 Channel 64 (903.0 MHz)'
        },
        {
            'num': 2, 
            'channels': '8-15',
            'rx1_channel': 65,
            'description': 'Channels 8-15 → RX1 Channel 65 (903.0 MHz)'
        }
    ]
    
    all_results = []
    
    # Test each sub-band with RX focus
    for subband in subbands:
        print(f"\n🚀 Starting Sub-band {subband['num']} test...")
        
        result = test_subband_with_rx_debug(
            subband['num'],
            subband['channels'], 
            subband['rx1_channel'],
            subband['description']
        )
        
        all_results.append(result)
        
        # Pause between tests
        if result['Join_Successful']:
            print(f"⏳ Waiting 15 seconds before next test...")
            time.sleep(15)
        else:
            print(f"⏳ Brief pause before next test...")
            time.sleep(5)
    
    # Comprehensive analysis
    print(f"\n{'='*100}")
    print("🎯 COMPREHENSIVE RAK GATEWAY + CHIRPSTACK ANALYSIS")
    print(f"{'='*100}")
    
    working_subbands = []
    
    for result in all_results:
        sb_num = result['subband']
        success = result['Join_Successful']
        
        print(f"\n📊 SUB-BAND {sb_num} ANALYSIS:")
        print(f"   📡 Channels: {result['uplink_channels']} → RX1 Channel {result['expected_rx1']}")
        print(f"   🔗 Join: {'✅ SUCCESS' if success else '❌ FAILED'}")
        
        if success:
            working_subbands.append(sb_num)
            
            # Critical connection details
            if 'DevAddr' in result:
                print(f"   🏷️  DevAddr: {result['DevAddr']}")
            if 'NetID' in result:
                print(f"   🌐 NetID: {result['NetID']}")
            
            # Analyze TX results for RX1 functionality
            if 'TX_Results' in result:
                successful_tx = 0
                downlinks_received = 0
                
                for tx_result in result['TX_Results']:
                    for msg, details in tx_result.items():
                        if details.get('Status') == 'Success':
                            successful_tx += 1
                        if details.get('Downlink_Received'):
                            downlinks_received += 1
                
                print(f"   📤 Successful TX: {successful_tx}/3")
                print(f"   📥 Downlinks: {downlinks_received}/3")
                
                if successful_tx == 3 and downlinks_received > 0:
                    print(f"   ✅ RX1 Channel {result['expected_rx1']} working perfectly!")
                elif successful_tx == 3 and downlinks_received == 0:
                    print(f"   ⚠️  TX works, but no downlinks - RX1 Channel {result['expected_rx1']} issue?")
                else:
                    print(f"   ❌ TX issues detected")
        
        else:
            if 'Join_Error' in result:
                print(f"   ❌ Error: {result['Join_Error']}")
    
    # Final recommendations
    print(f"\n🏆 CHIRPSTACK CONFIGURATION RECOMMENDATIONS:")
    
    if len(working_subbands) == 2:
        print(f"   ✅ Both sub-bands work - Your RAK gateway is configured correctly!")
        print(f"   🎯 ChirpStack Device Profile: Use 'channels 0-7 + 64' (sub-band 1 preferred)")
        print(f"   💡 Sub-band 2 also works, but sub-band 1 typically has better compatibility")
        
    elif len(working_subbands) == 1:
        sb = working_subbands[0]
        if sb == 1:
            print(f"   ✅ Sub-band 1 works perfectly!")
            print(f"   🎯 ChirpStack Device Profile: 'channels 0-7 + 64'")
            print(f"   ❌ Sub-band 2 issue: Channel 65 problem in RAK gateway or ChirpStack")
        else:
            print(f"   ✅ Sub-band 2 works!")
            print(f"   🎯 ChirpStack Device Profile: 'channels 8-15 + 65'") 
            print(f"   ❌ Sub-band 1 issue: Channel 64 problem")
    
    else:
        print(f"   ❌ Neither sub-band works - Configuration issue detected!")
        print(f"   🔧 Troubleshooting steps:")
        print(f"      1. Verify RAK gateway channels 0-15, 64-65 are enabled")
        print(f"      2. Check ChirpStack device profile RX2: 923.3MHz, DR8")
        print(f"      3. Verify OTAA keys exactly match in ChirpStack application")
        print(f"      4. Check gateway bridge logs for packet reception")
    
    print(f"\n📋 SPECIFIC RAK GATEWAY FIXES:")
    if 1 in working_subbands and 2 not in working_subbands:
        print(f"   • Channel 65 issue: Check RAK gateway channel 65 enable/frequency")
        print(f"   • ChirpStack: Verify RX1 settings for channels 8-15 → channel 65")
    elif 2 in working_subbands and 1 not in working_subbands:
        print(f"   • Channel 64 issue: Check RAK gateway channel 64 enable/frequency") 
        print(f"   • ChirpStack: Verify RX1 settings for channels 0-7 → channel 64")
    
    print(f"\n📡 Monitoring Commands:")
    print(f"   • ChirpStack frames: Applications → ThermalCam1 → LoRaWAN frames")
    print(f"   • ChirpStack logs: sudo journalctl -u chirpstack -f")
    print(f"   • RAK gateway: Check packet forwarder logs")
    
    ser.close()
    print(f"\nRAK Gateway + ChirpStack debug completed at {time.strftime('%H:%M:%S')}")

if __name__ == "__main__":
    main()