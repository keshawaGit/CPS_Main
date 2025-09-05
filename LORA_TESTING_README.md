# LoRa Testing Documentation

## Overview
This implementation adds comprehensive LoRa testing capabilities to the web control panel, allowing step-by-step testing of LoRa communication before implementing automatic fruit detection data transmission.

## Features Added

### 1. LoRa Test Service (`services/lora_test_service.py`)
A dedicated service for testing LoRa functionality with manual controls:

- **Serial Connection Test**: Verifies basic communication with LoRa module
- **LoRa Initialization Test**: Tests module configuration and setup
- **Network Join Test**: Attempts to join the LoRaWAN network
- **Dummy Data Transmission**: Sends predefined test payloads
- **Manual Detection Data**: Allows sending custom FST and color data
- **Custom Payload Test**: Enables testing with any custom data

### 2. Enhanced Web Panel Integration
The existing web panel now includes a dedicated "LoRa Testing" section with:

- **Connection Status Indicator**: Shows current LoRa module status
- **Step-by-step Test Buttons**: Progressive testing approach
- **Manual Data Entry**: Input fields for FST and coloration values
- **Real-time Results Display**: Live feedback from LoRa tests
- **Custom Payload Input**: Text area for custom test data

### 3. Cross-Platform Support
- **Windows**: Uses COM3 (configurable)
- **Linux/Raspberry Pi**: Uses /dev/ttyAMA0

## Usage Instructions

### Running the Demo
```bash
python lora_test_demo.py
```

### Web Interface Access
1. Open http://localhost:5000 in your browser
2. Navigate to the "LoRa Testing" section
3. Follow the step-by-step testing process

### Testing Sequence
1. **Serial Test**: Verify LoRa module connection
2. **Init Test**: Configure LoRa module settings
3. **Join Test**: Connect to LoRaWAN gateway
4. **Send Test Data**: Try different data types

### Test Data Types

#### FST Test Data
```
TEST001,apple,85,15.2,18.5,22.1,18.7,45.2,35.8,19.0
```
- Image ID: TEST001
- Class: apple
- Confidence: 85%
- Thermal: min=15.2°C, mean=18.5°C, max=22.1°C
- FST: 18.7°C
- Color: Red=45.2%, Yellow=35.8%, Green=19.0%

#### Color Test Data
```
TEST002,orange,92,12.8,16.3,19.9,16.5,65.3,25.2,9.5
```
- Optimized for testing color detection values

#### Full Test Data
```
TEST003,fruit,78,14.1,17.2,20.8,17.4,55.1,30.4,14.5
```
- Complete dataset for comprehensive testing

### Manual Detection Input
Use the manual input fields to test specific values:

- **Class Name**: Type of fruit (e.g., "apple", "orange")
- **Confidence**: Detection confidence (0-100%)
- **FST Temperature**: Fruit Surface Temperature in °C
- **Color Percentages**: Red, Yellow, Green percentages (0-100%)

## Configuration

### Serial Port Configuration
Edit the port in `services/lora_test_service.py`:

```python
# For Windows
self.serial_port = 'COM3'  # Change to your COM port

# For Raspberry Pi
self.serial_port = '/dev/ttyAMA0'
```

### LoRa Module Settings
The following settings are configured in `lora_send_from_detection.py`:

- **DevEui**: `08413602ac691b1d`
- **AppEui**: `487076da2a1cd10a`
- **AppKey**: `8e143fa33284012bda216f040624430b`
- **Mode**: LWOTAA (LoRaWAN Over-The-Air Activation)
- **Data Rate**: 3
- **Power**: 14 dBm
- **Class**: A

## Payload Format
The data payload follows this CSV format:
```
ImageID,ClassName,Confidence,ThermalMin,ThermalMean,ThermalMax,FST,RedPercent,YellowPercent,GreenPercent
```

Example:
```
IMG_001,apple,85,15.2,18.5,22.1,18.7,45.2,35.8,19.0
```

## Troubleshooting

### LoRa Response Interpretation

The LoRa module provides detailed feedback about transmission status:

#### ✅ Successful Transmission Indicators
- **`+MSGHEX: Start`**: Transmission has started
- **`+MSGHEX: Done`**: Transmission completed successfully
- **`+MSGHEX: RXWIN1`**: Received acknowledgment in RX window 1
- **`+MSGHEX: RXWIN2`**: Received acknowledgment in RX window 2
- **`RSSI -XX, SNR XX.X`**: Signal quality metrics (good signal!)

#### Example Successful Response
```
+MSGHEX: Start +MSGHEX: FPENDING +MSGHEX: RXWIN1, RSSI -15, SNR 11.0 +MSGHEX: Done
```
This means:
- ✅ Transmission started successfully
- ✅ Frame pending (normal for LoRaWAN)
- ✅ Received in RX window 1 with excellent signal quality
- ✅ Transmission completed

#### Signal Quality Guide
- **RSSI (Received Signal Strength Indicator)**:
  - -50 to -70 dBm: Excellent
  - -70 to -85 dBm: Good
  - -85 to -100 dBm: Fair
  - Below -100 dBm: Poor

- **SNR (Signal-to-Noise Ratio)**:
  - Above 5 dB: Excellent
  - 0 to 5 dB: Good
  - -5 to 0 dB: Fair
  - Below -5 dB: Poor

### Common Issues

1. **Serial Connection Failed**
   - Check if LoRa module is connected
   - Verify correct COM port/device path
   - Ensure no other applications are using the port

2. **Network Join Failed**
   - Verify LoRaWAN gateway is operational
   - Check DevEui, AppEui, and AppKey configuration
   - Ensure module is in range of gateway

3. **Module Not Responding**
   - Check power supply to LoRa module
   - Verify baud rate (default: 9600)
   - Try resetting the module

### Debugging
Enable detailed logging by setting log level to DEBUG in the demo script:
```python
logging.basicConfig(level=logging.DEBUG)
```

## Next Steps

After successful testing:

1. **Integrate with Detection Pipeline**: Connect the working LoRa functionality with the fruit detection system
2. **Implement Auto-sending**: Add automatic transmission when detections are made
3. **Add Error Handling**: Implement robust error handling for production use
4. **Optimize Payload**: Fine-tune data format for your specific requirements

## File Structure
```
services/
├── lora_test_service.py      # LoRa testing service
├── lora_send_from_detection.py  # Core LoRa functionality
├── enhanced_web_panel.py     # Web interface with LoRa controls
└── lora_queue_worker.py      # Queue-based LoRa worker

lora_test_demo.py             # Demo script
LORA_TESTING_README.md        # This documentation
```

## Dependencies
- pyserial: For serial communication with LoRa module
- flask: For web interface
- Other existing project dependencies
