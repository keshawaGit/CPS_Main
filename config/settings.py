"""
Configuration settings for thermal fruit analysis system
"""
import depthai as dai
import os

# Display Environment
DISPLAY_ENV = {
    'DISPLAY': ':0',
    'QT_QPA_PLATFORM': 'xcb',
    'XDG_RUNTIME_DIR': '/tmp',
    'XDG_SESSION_TYPE': 'x11'
}

# Camera Configuration
FPS = 15.0
RGB_SOCKET = dai.CameraBoardSocket.CAM_A
COLOR_RESOLUTION = dai.ColorCameraProperties.SensorResolution.THE_1080_P
ISP_SCALE = 3
POE_IP = "169.254.1.222"

# YOLO Detection Parameters
CONFIDENCE_THRESHOLD = 0.7
NMS_THRESHOLD = 0.5
MAX_DETECTIONS = 10
INFERENCE_SIZE = 320
CLASS_NAMES = ["apple", "grape"]

# Thermal Alignment Parameters
RGB_WEIGHT = 0.4
THERMAL_WEIGHT = 0.6
STATIC_DEPTH_PLANE = 823

# System Monitoring Thresholds
CPU_THRESHOLD = 85
MEMORY_THRESHOLD = 85
TEMPERATURE_THRESHOLD = 70

# Display Configuration
WINDOW_SIZE = (1920, 1080)
MAIN_AREA_RATIO = 0.75
ANALYSIS_PANEL_RATIO = 0.25

# Model Paths
MODEL_CANDIDATES = [
    "ML_models/best.pt",
    "ML_models/segmentation-model.pt",
    "best.pt",
    "segmentation-model.pt"
]

# Threading Configuration
INFERENCE_QUEUE_SIZE = 1
RESULTS_QUEUE_SIZE = 2
PROCESSING_INTERVAL = 5  # Process every 5th frame

# File Paths
DATA_DIR = "data"
EXPORTS_DIR = os.path.join(DATA_DIR, "exports")
LOGS_DIR = os.path.join(DATA_DIR, "logs")

# Ensure directories exist
os.makedirs(EXPORTS_DIR, exist_ok=True)
os.makedirs(LOGS_DIR, exist_ok=True)

# Data logging settings
LOGGING_INTERVAL_SECONDS = 20.0  # Time between automatic fruit detection logs
ENABLE_AUTO_LOGGING = True      # Enable/disable automatic logging
MAX_LOG_FILES_PER_DAY = 1000    # Maximum number of image files per day