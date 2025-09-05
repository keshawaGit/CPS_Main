"""
LoRa Test Service for step-by-step testing
Allows testing LoRa communication with dummy data before implementing auto approach
"""
import serial
import time
import platform
import logging
from typing import Optional, Dict, Any
from models.detection_result import FruitDetection
from services.lora_send_from_detection import send_command, init_lora, join_lora_network

class LoRaTestService:
    """Service for testing LoRa communication with manual controls"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        
        # Auto-detect serial port based on OS
        if platform.system() == "Windows":
            self.serial_port = 'COM3'  # Common Windows LoRa port, adjust as needed
        else:
            self.serial_port = '/dev/ttyAMA0'  # Raspberry Pi default
            
        self.baud_rate = 9600
        self.join_timeout = 15
        self.connection_status = "disconnected"
        self.last_test_result = None
        
    def test_serial_connection(self) -> Dict[str, Any]:
        """Test basic serial connection to LoRa module"""
        try:
            self.logger.info("[LoRa Test] Testing serial connection...")
            ser = serial.Serial(self.serial_port, self.baud_rate, timeout=3)
            time.sleep(1)
            
            # Send AT command to check if module responds
            response = send_command(ser, "AT")
            ser.close()
            
            if "OK" in response or "+AT: OK" in response:
                self.connection_status = "connected"
                result = {
                    "success": True,
                    "message": "Serial connection successful",
                    "response": response.strip(),
                    "status": "connected"
                }
            else:
                self.connection_status = "error"
                result = {
                    "success": False,
                    "message": "LoRa module not responding",
                    "response": response.strip(),
                    "status": "error"
                }
                
            self.logger.info(f"[LoRa Test] Serial test result: {result['message']}")
            return result
            
        except serial.SerialException as e:
            self.connection_status = "error"
            result = {
                "success": False,
                "message": f"Serial connection failed: {str(e)}",
                "response": "",
                "status": "error"
            }
            self.logger.error(f"[LoRa Test] Serial connection failed: {e}")
            return result
        except Exception as e:
            self.connection_status = "error"
            result = {
                "success": False,
                "message": f"Unexpected error: {str(e)}",
                "response": "",
                "status": "error"
            }
            self.logger.error(f"[LoRa Test] Unexpected error: {e}")
            return result
    
    def test_lora_initialization(self) -> Dict[str, Any]:
        """Test LoRa module initialization with configuration"""
        try:
            self.logger.info("[LoRa Test] Testing LoRa initialization...")
            ser = serial.Serial(self.serial_port, self.baud_rate, timeout=3)
            time.sleep(1)
            
            # Initialize LoRa with configuration
            init_responses = []
            
            # Reset module
            response = send_command(ser, "AT+RESET", 3)
            init_responses.append(f"RESET: {response.strip()}")
            
            # Basic AT command
            response = send_command(ser, "AT")
            init_responses.append(f"AT: {response.strip()}")
            
            # Set device configuration
            response = send_command(ser, "AT+ID=DevEui,\"08413602ac691b1d\"")
            init_responses.append(f"DevEui: {response.strip()}")
            
            response = send_command(ser, "AT+ID=AppEui,\"487076da2a1cd10a\"")
            init_responses.append(f"AppEui: {response.strip()}")
            
            response = send_command(ser, "AT+KEY=APPKEY,\"8e143fa33284012bda216f040624430b\"")
            init_responses.append(f"AppKey: {response.strip()}")
            
            # Set mode and parameters
            response = send_command(ser, "AT+MODE=LWOTAA")
            init_responses.append(f"Mode: {response.strip()}")
            
            response = send_command(ser, "AT+DR=3")
            init_responses.append(f"DR: {response.strip()}")
            
            ser.close()
            
            result = {
                "success": True,
                "message": "LoRa initialization completed",
                "responses": init_responses,
                "status": "initialized"
            }
            
            self.logger.info("[LoRa Test] LoRa initialization successful")
            return result
            
        except Exception as e:
            result = {
                "success": False,
                "message": f"LoRa initialization failed: {str(e)}",
                "responses": [],
                "status": "error"
            }
            self.logger.error(f"[LoRa Test] LoRa initialization failed: {e}")
            return result
    
    def test_network_join(self) -> Dict[str, Any]:
        """Test joining the LoRaWAN network"""
        try:
            self.logger.info("[LoRa Test] Testing network join...")
            ser = serial.Serial(self.serial_port, self.baud_rate, timeout=3)
            time.sleep(1)
            
            # Initialize first
            init_lora(ser)
            
            # Attempt to join network
            join_success = join_lora_network(ser)
            ser.close()
            
            if join_success:
                result = {
                    "success": True,
                    "message": "Successfully joined LoRaWAN network",
                    "status": "joined"
                }
                self.logger.info("[LoRa Test] Network join successful")
            else:
                result = {
                    "success": False,
                    "message": "Failed to join LoRaWAN network - check gateway connection",
                    "status": "join_failed"
                }
                self.logger.warning("[LoRa Test] Network join failed")
            
            return result
            
        except Exception as e:
            result = {
                "success": False,
                "message": f"Network join test failed: {str(e)}",
                "status": "error"
            }
            self.logger.error(f"[LoRa Test] Network join test failed: {e}")
            return result
    
    def send_dummy_data(self, data_type: str = "custom", custom_data: str = "") -> Dict[str, Any]:
        """Send dummy data for testing"""
        try:
            self.logger.info(f"[LoRa Test] Sending dummy data: {data_type}")
            
            # Prepare test payload
            if data_type == "fst_test":
                payload = "TEST001,apple,85,15.2,18.5,22.1,18.7,45.2,35.8,19.0"
            elif data_type == "color_test":
                payload = "TEST002,orange,92,12.8,16.3,19.9,16.5,65.3,25.2,9.5"
            elif data_type == "full_test":
                payload = "TEST003,fruit,78,14.1,17.2,20.8,17.4,55.1,30.4,14.5"
            elif data_type == "custom" and custom_data:
                payload = custom_data
            else:
                payload = "TEST000,dummy,50,10.0,15.0,20.0,15.5,33.3,33.3,33.4"
            
            ser = serial.Serial(self.serial_port, self.baud_rate, timeout=3)
            time.sleep(1)
            
            # Initialize and join network
            init_lora(ser)
            
            if not join_lora_network(ser):
                ser.close()
                return {
                    "success": False,
                    "message": "Failed to join network before sending data",
                    "payload": payload,
                    "status": "join_failed"
                }
            
            # Send the dummy data
            hex_payload = payload.encode().hex()
            
            send_command(ser, "AT+PORT=1")
            response = send_command(ser, f"AT+MSGHEX={hex_payload}", 3)
            
            ser.close()
            
            # Check if transmission was successful
            # Look for indicators of successful transmission
            success_indicators = [
                "Start",  # Transmission started
                "Done",   # Transmission completed
                "RXWIN1", # Received in RX window 1
                "RXWIN2", # Received in RX window 2
                "ACK",    # Acknowledgment received
                "OK"      # General OK response
            ]
            
            # Check for error indicators
            error_indicators = [
                "ERROR",
                "FAIL",
                "TIMEOUT",
                "NO_NETWORK",
                "Please join network first"
            ]
            
            # Determine if transmission was successful
            response_upper = response.upper()
            has_success = any(indicator.upper() in response_upper for indicator in success_indicators)
            has_error = any(indicator.upper() in response_upper for indicator in error_indicators)
            
            # Extract RSSI and SNR if available
            rssi_snr_info = ""
            if "RSSI" in response:
                rssi_snr_info = f" (Signal quality detected)"
            
            if has_success and not has_error:
                result = {
                    "success": True,
                    "message": f"Dummy data sent successfully: {data_type}{rssi_snr_info}",
                    "payload": payload,
                    "hex_payload": hex_payload,
                    "response": response.strip(),
                    "status": "sent"
                }
                self.logger.info(f"[LoRa Test] Dummy data sent successfully: {payload}")
            else:
                result = {
                    "success": False,
                    "message": f"Failed to send dummy data: {response}",
                    "payload": payload,
                    "hex_payload": hex_payload,
                    "response": response.strip(),
                    "status": "send_failed"
                }
                self.logger.warning(f"[LoRa Test] Failed to send dummy data: {response}")
            
            self.last_test_result = result
            return result
            
        except Exception as e:
            result = {
                "success": False,
                "message": f"Error sending dummy data: {str(e)}",
                "payload": payload if 'payload' in locals() else "",
                "status": "error"
            }
            self.logger.error(f"[LoRa Test] Error sending dummy data: {e}")
            return result
    
    def send_detection_data_manual(self, detection_data: Dict[str, Any]) -> Dict[str, Any]:
        """Send detection data manually for testing"""
        try:
            # Build payload from provided detection data
            image_id = detection_data.get('image_id', 'MANUAL001')
            class_name = detection_data.get('class_name', 'fruit')
            confidence = detection_data.get('confidence', 75)
            
            # Thermal stats
            thermal_min = detection_data.get('thermal_min', 0.0)
            thermal_mean = detection_data.get('thermal_mean', 0.0)
            thermal_max = detection_data.get('thermal_max', 0.0)
            fst = detection_data.get('fst', 0.0)
            
            # Color data
            red_percent = detection_data.get('red_percent', 0.0)
            yellow_percent = detection_data.get('yellow_percent', 0.0)
            green_percent = detection_data.get('green_percent', 0.0)
            
            # Build payload
            payload = ",".join([
                str(image_id),
                str(class_name),
                f"{confidence:.0f}",
                f"{thermal_min:.1f}",
                f"{thermal_mean:.1f}",
                f"{thermal_max:.1f}",
                f"{fst:.1f}",
                f"{red_percent:.1f}",
                f"{yellow_percent:.1f}",
                f"{green_percent:.1f}"
            ])
            
            return self.send_dummy_data("custom", payload)
            
        except Exception as e:
            result = {
                "success": False,
                "message": f"Error sending detection data: {str(e)}",
                "status": "error"
            }
            self.logger.error(f"[LoRa Test] Error sending detection data: {e}")
            return result
    
    def test_complete_transmission(self, data_type: str = "basic") -> Dict[str, Any]:
        """Test complete transmission process from connection to sending data"""
        try:
            self.logger.info(f"[LoRa Test] Complete transmission test: {data_type}")
            
            # Prepare test payload
            if data_type == "fst_test":
                payload = "TEST001,apple,85,15.2,18.5,22.1,18.7,45.2,35.8,19.0"
            elif data_type == "color_test":
                payload = "TEST002,orange,92,12.8,16.3,19.9,16.5,65.3,25.2,9.5"
            elif data_type == "full_test":
                payload = "TEST003,fruit,78,14.1,17.2,20.8,17.4,55.1,30.4,14.5"
            else:
                payload = "TEST000,dummy,50,10.0,15.0,20.0,15.5,33.3,33.3,33.4"
            
            results = []
            
            # Step 1: Test serial connection
            results.append("Step 1: Testing serial connection...")
            serial_result = self.test_serial_connection()
            if not serial_result['success']:
                return {
                    "success": False,
                    "message": f"Serial connection failed: {serial_result['message']}",
                    "steps": results,
                    "status": "serial_failed"
                }
            results.append("✅ Serial connection successful")
            
            # Step 2: Open connection and keep it open for full process
            results.append("Step 2: Opening persistent connection...")
            ser = serial.Serial(self.serial_port, self.baud_rate, timeout=3)
            time.sleep(1)
            
            # Step 3: Initialize LoRa
            results.append("Step 3: Initializing LoRa module...")
            init_lora(ser)
            results.append("✅ LoRa module initialized")
            
            # Step 4: Join network
            results.append("Step 4: Joining LoRaWAN network...")
            if not join_lora_network(ser):
                ser.close()
                return {
                    "success": False,
                    "message": "Failed to join LoRaWAN network",
                    "steps": results,
                    "status": "join_failed"
                }
            results.append("✅ Successfully joined network")
            
            # Step 5: Send data immediately while connection is active
            results.append(f"Step 5: Sending {data_type} data...")
            hex_payload = payload.encode().hex()
            
            send_command(ser, "AT+PORT=1")
            response = send_command(ser, f"AT+MSGHEX={hex_payload}", 5)
            
            ser.close()
            
            # Check response
            success_indicators = ["Start", "Done", "RXWIN1", "RXWIN2", "ACK", "OK"]
            response_upper = response.upper()
            has_success = any(indicator.upper() in response_upper for indicator in success_indicators)
            
            if has_success:
                results.append("✅ Data transmission successful")
                rssi_snr_info = ""
                if "RSSI" in response:
                    results.append(f"📶 Signal quality: {response.strip()}")
                
                return {
                    "success": True,
                    "message": f"Complete transmission test successful: {data_type}",
                    "payload": payload,
                    "hex_payload": hex_payload,
                    "response": response.strip(),
                    "steps": results,
                    "status": "complete_success"
                }
            else:
                results.append(f"❌ Data transmission failed: {response.strip()}")
                return {
                    "success": False,
                    "message": f"Data transmission failed: {response}",
                    "payload": payload,
                    "steps": results,
                    "status": "transmission_failed"
                }
                
        except Exception as e:
            if 'ser' in locals():
                ser.close()
            return {
                "success": False,
                "message": f"Complete transmission test failed: {str(e)}",
                "steps": results if 'results' in locals() else [],
                "status": "error"
            }
    
    def get_status(self) -> Dict[str, Any]:
        """Get current status of LoRa test service"""
        return {
            "connection_status": self.connection_status,
            "serial_port": self.serial_port,
            "baud_rate": self.baud_rate,
            "last_test_result": self.last_test_result,
            "response_help": {
                "success_indicators": [
                    "Start - Transmission started",
                    "Done - Transmission completed", 
                    "RXWIN1/RXWIN2 - Received acknowledgment",
                    "RSSI/SNR - Signal quality metrics"
                ],
                "note": "If you see RSSI and SNR values, your transmission was successful!"
            }
        }
