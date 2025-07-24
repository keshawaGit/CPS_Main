import serial
import time
from datetime import datetime

class LoRaE5SubBandTest:
    def __init__(self, port='/dev/ttyAMA0', baudrate=9600):
        self.ser = serial.Serial(port, baudrate, timeout=3)
        time.sleep(2)
        print(f"Connected to {port} at {baudrate} baud")
    
    def send_command(self, command, wait_time=1):
        """Send AT command and return response"""
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Sending: {command}")
        self.ser.write((command + '\r\n').encode())
        time.sleep(wait_time)
        response = self.ser.read_all().decode().strip()
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Response: {response}")
        return response
    
    def configure_for_subband_2(self):
        """Configure device for US915 Sub-band 2 (channels 8-15)"""
        print("\n=== Configuring for US915 Sub-band 2 ===")
        
        # Reset device
        self.send_command('AT+RESET', 3)
        self.send_command('AT')
        
        # Set your credentials
        self.send_command('AT+ID=DevEui,"d53c812d473ec40b"')
        self.send_command('AT+ID=AppEui,"2259e6c515761218"')
        self.send_command('AT+KEY=APPKEY,"c6936d7ed9ffa81948e114eb0b335ee0"')
        
        # Set region to US915
        self.send_command('AT+DR=US915')
        
        # Configure for OTAA
        self.send_command('AT+MODE=LWOTAA')
        self.send_command('AT+CLASS=A')
        
        # CRITICAL: Configure for Sub-band 2 (most common for ChirpStack)
        # Disable all channels first
        for i in range(72):
            self.send_command(f'AT+CH={i},OFF', 0.1)
        
        print("Channels disabled, now enabling Sub-band 2...")
        
        # Enable Sub-band 2 channels (8-15) and corresponding 500kHz channels
        for i in range(8, 16):  # Channels 8-15 (125kHz)
            self.send_command(f'AT+CH={i},ON', 0.1)
        
        # Enable corresponding 500kHz channel for downlink
        self.send_command('AT+CH=65,ON', 0.1)  # 500kHz channel for sub-band 2
        
        # Set ADR and power
        self.send_command('AT+ADR=ON')
        self.send_command('AT+POWER=14')  # Set to 14 dBm (adjust as needed)
        
        # Verify channel configuration
        print("\n=== Channel Configuration ===")
        self.send_command('AT+CH')
        
        print("=== Sub-band 2 Configuration Complete ===")
    
    def test_join_with_debug(self):
        """Test join with detailed debugging"""
        print("\n=== Join Test with Debug Info ===")
        
        # Show current configuration
        self.send_command('AT+ID')
        self.send_command('AT+KEY')
        self.send_command('AT+DR')
        self.send_command('AT+POWER')
        
        # Clear any previous session
        self.send_command('AT+RESET', 3)
        time.sleep(2)
        
        # Reconfigure credentials (lost after reset)
        self.send_command('AT+ID=DevEui,"d53c812d473ec40b"')
        self.send_command('AT+ID=AppEui,"2259e6c515761218"') 
        self.send_command('AT+KEY=APPKEY,"c6936d7ed9ffa81948e114eb0b335ee0"')
        self.send_command('AT+DR=US915')
        self.send_command('AT+MODE=LWOTAA')
        self.send_command('AT+CLASS=A')
        
        # Re-enable Sub-band 2 after reset
        for i in range(72):
            self.send_command(f'AT+CH={i},OFF', 0.05)
        for i in range(8, 16):
            self.send_command(f'AT+CH={i},ON', 0.05)
        self.send_command('AT+CH=65,ON', 0.05)
        
        print("\n--- Starting Join Attempt ---")
        
        # Attempt join
        response = self.send_command('AT+JOIN', 2)
        
        if '+JOIN: Start' in response:
            print("✅ Join request initiated")
            
            # Wait for response with timeout
            timeout = 45  # Longer timeout for sub-band testing
            for second in range(timeout):
                time.sleep(1)
                
                if self.ser.in_waiting > 0:
                    join_response = self.ser.read_all().decode().strip()
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] Join update: {join_response}")
                    
                    if 'joined' in join_response.lower() and 'failed' not in join_response.lower():
                        print("🎉 SUCCESS: Device joined the network!")
                        return True
                    elif 'failed' in join_response.lower():
                        print("❌ Join failed")
                        return False
                
                # Progress indicator
                if second % 10 == 0 and second > 0:
                    print(f"   Still waiting... {second}s elapsed")
            
            print("⏰ Join attempt timed out")
            return False
        else:
            print("❌ Failed to initiate join request")
            return False
    
    def run_comprehensive_test(self):
        """Run comprehensive test with multiple sub-bands"""
        try:
            print("=== LoRa E5 Comprehensive Sub-band Test ===")
            print("Testing US915 Sub-band 2 (most common)")
            print("=" * 60)
            
            # Test Sub-band 2 first (most common)
            self.configure_for_subband_2()
            
            if self.test_join_with_debug():
                print("\n🎉 SUCCESS with Sub-band 2!")
                print("Your device is now connected to ChirpStack")
                
                # Test sending data
                time.sleep(5)
                print("\n=== Testing Data Transmission ===")
                test_msg = "Hello from Sub-band 2!"
                hex_msg = test_msg.encode().hex()
                response = self.send_command(f'AT+MSGHEX=1,{hex_msg}', 3)
                
                if 'Done' in response or 'OK' in response:
                    print("✅ Data sent successfully!")
                else:
                    print("❌ Failed to send data:", response)
                    
            else:
                print("\n❌ Sub-band 2 failed")
                print("\n=== Troubleshooting Suggestions ===")
                print("1. Check ChirpStack Events tab for join requests")
                print("2. Verify device is enabled in ChirpStack")
                print("3. Check gateway is receiving packets")
                print("4. Try different sub-bands if needed")
                print("5. Verify physical distance to gateway")
                
        except Exception as e:
            print(f"❌ Error during test: {e}")
    
    def close(self):
        """Close serial connection"""
        if self.ser.is_open:
            self.ser.close()
            print("Serial connection closed")

# Main execution
if __name__ == "__main__":
    lora = None
    try:
        lora = LoRaE5SubBandTest()
        lora.run_comprehensive_test()
        
    except serial.SerialException as e:
        print(f"❌ Serial error: {e}")
    except KeyboardInterrupt:
        print("\n⏹️ Test interrupted")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
    finally:
        if lora:
            lora.close()
        print("\nTest completed.")