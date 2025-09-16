# WittyPi Scheduled Fruit Analysis - Main.py Usage Guide

## Overview

The `main.py` script is designed to work seamlessly with WittyPi scheduler for automated fruit analysis and LoRa data transmission. This script captures a configured number of photos, applies AI inference, saves data, and sends results via LoRa - all according to the latest saved configuration.

## Features

- **Configuration-Driven**: Uses latest settings from web control panel
- **Camera Control Integration**: Applies saved camera settings (exposure, white balance, etc.)
- **AI Inference**: Runs YOLO detection with thermal and color analysis
- **Data Logging**: Saves images, thermal data, and analysis results
- **LoRa Transmission**: Sends detection results wirelessly
- **System Monitoring**: Tracks performance and health
- **Session Reporting**: Generates comprehensive session summaries
- **WittyPi Compatible**: Designed for scheduled execution

## Prerequisites

### Hardware Requirements
- Oak Thermal Camera (DepthAI)
- LoRa Module (connected to serial port)
- WittyPi 4 for scheduling
- Raspberry Pi or compatible system

### Software Requirements
- Python 3.8+
- All project dependencies (see requirements.txt)
- YOLO model files in ML_models/ directory
- Proper camera and LoRa hardware configuration

### Required Files
```
project_root/
├── main.py                          # Main execution script
├── config/
│   ├── scheduled_analysis.json      # Main configuration file
│   ├── config_manager.py           # Configuration management
│   └── settings.py                 # System settings
├── services/
│   ├── camera_service.py           # Camera control
│   ├── inference_service.py        # AI inference
│   ├── data_logger.py              # Data saving
│   └── lora_send_from_detection.py # LoRa transmission
├── models/
│   └── detection_result.py         # Data models
├── utils/                          # Utility modules
├── ML_models/
│   └── best.pt                     # YOLO model file
└── data/                           # Output directory
```

## Configuration

### 1. Camera Settings Configuration

Use the web control panel to configure camera settings:

```bash
# Start web control panel for configuration
python services/enhanced_web_panel.py
```

- Open browser to `http://localhost:5000`
- Adjust camera controls (exposure, focus, white balance, etc.)
- Apply desired presets (outdoor, indoor, sunlight, low light)
- Settings are automatically saved to configuration

### 2. Analysis Configuration

Edit `config/scheduled_analysis.json`:

```json
{
  "capture_settings": {
    "total_captures": 10,        // Number of photos to capture
    "interval_seconds": 300,     // Seconds between captures
    "warmup_time": 10,          // Camera warmup time
    "capture_timeout": 30       // Max time per capture
  },
  "camera_settings": {
    "confidence_threshold": 0.7, // AI detection confidence
    "depth_plane": 823,         // Thermal alignment
    "rgb_weight": 0.4,          // RGB blend weight
    "thermal_weight": 0.6       // Thermal blend weight
  },
  "analysis_settings": {
    "save_images": true,            // Save RGB/thermal images
    "save_thermal_data": true,      // Save thermal raw data
    "create_annotated_images": true,// Create detection overlays
    "enable_fst_analysis": true,    // Enable FST analysis
    "enable_color_analysis": true   // Enable color analysis
  },
  "lora_settings": {
    "enable_transmission": true,    // Enable LoRa transmission
    "transmission_port": 1,         // LoRa port
    "retry_failed": true,          // Retry failed transmissions
    "max_retries": 3               // Maximum retry attempts
  }
}
```

### 3. LoRa Configuration

Ensure LoRa module is properly configured:
- Serial port connection
- Network credentials (DevEUI, AppEUI, AppKey)
- Proper antenna and range testing

## WittyPi Integration

### 1. WittyPi Setup

Install and configure WittyPi according to the [official documentation](https://www.uugear.com/doc/WittyPi4_UserManual.pdf).

### 2. Schedule Configuration

Create a WittyPi schedule file (`schedule.wpi`):

```
# Example: Run every 4 hours
BEGIN	2025-01-01 08:00:00
END	2025-12-31 23:59:59
ON	M30
OFF	H4
```

### 3. Startup Script Configuration

Edit WittyPi's `afterStartup.sh`:

```bash
#!/bin/bash

# Navigate to project directory
cd /path/to/your/CPS_Main2

# Activate Python environment if using virtual environment
# source venv/bin/activate

# Run the main analysis script
python3 main.py

# Log execution
echo "Fruit analysis completed at $(date)" >> /var/log/wittypi_execution.log
```

### 4. Installation Commands

```bash
# Make startup script executable
sudo chmod +x /home/pi/wittypi/afterStartup.sh

# Set WittyPi schedule
sudo /home/pi/wittypi/wittypi.sh

# Enable WittyPi service
sudo systemctl enable wittypi
```

## Execution Flow

When WittyPi triggers execution, `main.py` follows this sequence:

1. **Initialization**
   - Setup logging for the session
   - Load configuration from `scheduled_analysis.json`
   - Validate configuration parameters

2. **Service Initialization**
   - Initialize camera service with PoE connection
   - Apply saved camera control settings
   - Initialize AI inference service with YOLO model
   - Setup data logger for session

3. **Capture Loop**
   - System health monitoring
   - Camera warmup period
   - Capture RGB and thermal frames
   - Run AI inference (YOLO detection)
   - Thermal and color analysis
   - Save images and data
   - LoRa transmission of results
   - Wait for next capture interval

4. **Session Completion**
   - Generate session summary
   - Cleanup resources
   - Exit with appropriate code

## Output Structure

Each session creates organized output:

```
data/exports/session_YYYYMMDD_HHMMSS/
├── fruit_analysis_log.csv           # Detection data CSV
├── session_summary_*.json           # Session statistics
└── images/
    ├── rgb_original/                # Original RGB images
    ├── thermal_raw/                 # Raw thermal data
    ├── thermal_viz/                 # Thermal visualizations
    └── detections/                  # Annotated detection images
```

## LoRa Data Format

Detection data transmitted via LoRa:

```
Format: ImageID,FruitType,Confidence,ThermalMin,ThermalAvg,ThermalMax,FST,RedPercent,YellowPercent,GreenPercent

Example: session_20250905_143000_frame_001,apple,85,18.5,22.3,26.1,24.8,15.2,8.7,76.1
```

## Monitoring and Troubleshooting

### 1. Log Files

```bash
# Session logs
tail -f data/logs/session_*.log

# System logs
tail -f /var/log/wittypi_execution.log

# WittyPi logs
tail -f /home/pi/wittypi/wittypi.log
```

### 2. Testing Before Deployment

```bash
# Test main.py functionality
python test_main_py.py

# Manual execution test
python main.py

# Check configuration
python -c "from config.config_manager import config_manager; print(config_manager.load_camera_settings())"
```

### 3. Common Issues

**Camera Connection Issues:**
- Check PoE connection and IP (169.254.1.222)
- Verify camera power and network cables
- Test with web control panel first

**LoRa Transmission Issues:**
- Check serial port connection
- Verify network credentials and coverage
- Test with standalone LoRa scripts

**Model Loading Issues:**
- Ensure YOLO model files exist in ML_models/
- Check file permissions and paths
- Verify model compatibility

**Configuration Issues:**
- Validate JSON syntax in scheduled_analysis.json
- Check file permissions
- Ensure all required sections exist

### 4. Performance Optimization

**Capture Settings:**
- Adjust `total_captures` based on battery life
- Set appropriate `interval_seconds` for monitoring needs
- Use `capture_timeout` to prevent hanging

**System Settings:**
- Monitor CPU and memory thresholds
- Enable system monitoring for health checks
- Adjust processing parameters for performance

## Scheduling Examples

### Hourly Monitoring
```json
{
  "capture_settings": {
    "total_captures": 12,
    "interval_seconds": 300,
    "warmup_time": 10
  }
}
```

### Daily Sampling
```json
{
  "capture_settings": {
    "total_captures": 24,
    "interval_seconds": 3600,
    "warmup_time": 15
  }
}
```

### Intensive Study
```json
{
  "capture_settings": {
    "total_captures": 60,
    "interval_seconds": 60,
    "warmup_time": 5
  }
}
```

## Integration with Other Systems

### Data Export
- CSV files for spreadsheet analysis
- JSON summaries for programmatic processing
- Raw thermal data for scientific analysis

### Remote Monitoring
- LoRa data can be received by gateway systems
- Session summaries include transmission statistics
- Log files provide detailed execution history

### Maintenance
- Regular model updates
- Configuration adjustments via web panel
- Battery and connectivity monitoring

## Security Considerations

- Store LoRa credentials securely
- Limit network access to camera
- Regular security updates
- Monitor for unauthorized access

## Support and Updates

For issues or improvements:
1. Check log files for error details
2. Verify hardware connections
3. Test individual components
4. Review configuration settings
5. Update models and dependencies as needed

This system provides a complete automated fruit monitoring solution with WittyPi scheduling, designed for reliable field deployment and remote data collection.
