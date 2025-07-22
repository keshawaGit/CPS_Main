# Enhanced Thermal Fruit Analysis System

A comprehensive system for real-time thermal and visual analysis of fruits using DepthAI cameras and YOLO segmentation.

## Features

- **Real-time Fruit Detection**: YOLO-based segmentation for apples and grapes
- **Thermal Analysis**: FST (Fruit Surface Temperature) estimation using hottest 20% pixels
- **Color Quantification**: HSV-based color distribution analysis
- **Interactive UI**: Four-panel display with detailed analysis sidebar
- **Data Export**: Comprehensive JSON export with all metrics

## Installation

### 1. Clone or Create Project Structure

```bash
mkdir thermal_fruit_analysis
cd thermal_fruit_analysis
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Setup Project Structure

Create the folder structure as shown below and place the provided files:

```
thermal_fruit_analysis/
├── main.py
├── requirements.txt
├── config/
│   ├── __init__.py
│   ├── settings.py
│   └── constants.py
├── services/
│   ├── __init__.py
│   ├── camera_service.py
│   ├── inference_service.py
│   └── display_service.py
├── utils/
│   ├── __init__.py
│   ├── thermal_analyzer.py
│   ├── color_quantifier.py
│   ├── system_monitor.py
│   └── fps_counter.py
├── models/
│   ├── __init__.py
│   └── detection_result.py
├── ui/
│   ├── __init__.py
│   ├── analysis_panel.py
│   ├── display_manager.py
│   └── plot_generator.py
├── ML_models/
│   └── best.pt  # Your YOLO segmentation model
└── data/
    ├── exports/
    └── logs/
```

### 4. Place YOLO Model

Place your YOLO segmentation model (`best.pt`) in the `ML_models/` directory.

## Usage

### 1. Basic Run

```bash
python main.py
```

### 2. Controls

**Trackbars:**
- **RGB Weight %**: Blend thermal/RGB (0=thermal only, 100=RGB only)
- **Depth Plane**: Thermal alignment depth in mm
- **Confidence %**: YOLO detection confidence threshold
- **Select Fruit**: Choose fruit for detailed analysis

**Keyboard Shortcuts:**
- **Numbers 1-9**: Quick fruit selection
- **'q'**: Quit application
- **'s'**: Save comprehensive analysis data
- **'r'**: Reset all settings to defaults
- **'h'**: Show help

### 3. Display Layout

**Main Display (75% width):**
1. **RGB + Detections**: Basic fruit detection boxes
2. **Thermal Aligned**: Thermal-RGB blend with detections
3. **Fruit Mask**: Binary mask of detected fruit regions
4. **Thermal Analysis**: RGB with detailed temperature stats

**Analysis Panel (25% width):**
- Fruit selection list
- Thermal statistics (min, max, mean, std)
- FST values and temperature ranges
- Color distribution (Red, Yellow, Green percentages)
- Interactive color distribution graph

## Configuration

### Camera Settings

Edit `config/settings.py`:

```python
# Camera Configuration
FPS = 15.0
POE_IP = "169.254.1.222"  # Your camera IP
```

### Color Ranges

Edit `config/constants.py` to adjust HSV color ranges:

```python
COLOR_RANGES = {
    COLOR_RED: [...],
    COLOR_YELLOW: [...],
    COLOR_GREEN: [...]
}
```

### Detection Parameters

Edit `config/settings.py`:

```python
CONFIDENCE_THRESHOLD = 0.7
NMS_THRESHOLD = 0.5
MAX_DETECTIONS = 10
```

## Data Export

The system exports comprehensive analysis data in JSON format:

```json
{
  "timestamp": "20241221_143022",
  "total_fruits": 3,
  "apple_count": 2,
  "grape_count": 1,
  "fruits": [
    {
      "index": 0,
      "class_name": "apple",
      "confidence": 0.95,
      "thermal_stats": {
        "min": 18.5,
        "max": 22.3,
        "mean": 20.1,
        "std": 1.2
      },
      "fst_data": {
        "fst": 21.8,
        "min_temp": 18.5,
        "max_temp": 22.3
      },
      "color_data": {
        "red_percent": 65.2,
        "yellow_percent": 25.1,
        "green_percent": 9.7
      }
    }
  ]
}
```

## Troubleshooting

### Camera Connection Issues

1. Check camera IP address in `config/settings.py`
2. Ensure camera is powered and connected
3. Verify network connectivity

### Model Loading Issues

1. Ensure `best.pt` is in `ML_models/` directory
2. Check model is a segmentation model (not just detection)
3. Verify ultralytics installation

### Display Issues

1. Check X11 forwarding if using SSH
2. Verify OpenCV installation with GUI support
3. System will run in headless mode if display unavailable

### Performance Issues

1. Adjust `PROCESSING_INTERVAL` in settings
2. Lower camera FPS if needed
3. Monitor CPU/memory usage in system panel

## Hardware Requirements

- **Camera**: OAK-D Thermal camera with PoE
- **CPU**: Multi-core processor (4+ cores recommended)
- **Memory**: 8GB+ RAM
- **GPU**: Optional (CPU inference used by default)

## Advanced Features

### Custom Analysis

Extend the system by:

1. Adding new analyzers in `utils/`
2. Creating custom visualization in `ui/`
3. Implementing new data models in `models/`

### Integration

The modular design allows easy integration with:

- Database storage systems
- REST APIs for remote monitoring
- Custom alerting systems
- External analysis tools

## License

This project is provided as-is for research and educational purposes.