"""
Constants for color analysis and other fixed values
"""
import numpy as np

# Color Constants
COLOR_RED = "red"
COLOR_YELLOW = "yellow"
COLOR_GREEN = "green"

# Color range boundaries in HSV color space
COLOR_RANGES = {
    COLOR_RED: [
        np.array([0, 50, 50]), np.array([19, 255, 255]),
        np.array([165, 50, 50]), np.array([180, 255, 255])
    ],
    COLOR_YELLOW: [
        np.array([20, 40, 40]), np.array([34, 255, 255])
    ],
    COLOR_GREEN: [
        np.array([35, 40, 40]), np.array([85, 255, 255])
    ]
}

# FST Analysis Constants
FST_HOTTEST_PIXELS_RATIO = 0.2  # Top 20% hottest pixels

# Display Colors (BGR format for OpenCV)
DISPLAY_COLORS = {
    'selected_fruit': (0, 255, 255),  # Yellow
    'apple': (0, 255, 0),             # Green
    'grape': (255, 0, 255),           # Magenta
    'text_primary': (255, 255, 255),  # White
    'text_secondary': (100, 100, 100), # Gray
    'success': (0, 255, 0),           # Green
    'error': (0, 0, 255),             # Red
    'warning': (0, 255, 255)          # Yellow
}

# Chart Colors for matplotlib
CHART_COLORS = {
    'red': '#FF4444',
    'yellow': '#FFDD44', 
    'green': '#44DD44'
}

# UI Layout Constants
PANEL_LABELS = {
    'rgb_detected': "1. RGB + Detections",
    'thermal_aligned': "2. Thermal Aligned", 
    'fruit_mask': "3. Fruit Mask",
    'thermal_analysis': "4. Thermal Analysis"
}

# Trackbar Names
TRACKBAR_NAMES = {
    'rgb_weight': "RGB Weight %",
    'depth_plane': "Depth Plane (mm)",
    'confidence': "Confidence %",
    'select_fruit': "Select Fruit"
}

# Key Bindings
KEY_BINDINGS = {
    'quit': ord('q'),
    'save': ord('s'),
    'reset': ord('r'),
    'help': ord('h'),
    'fruit_1': ord('1'),
    'fruit_9': ord('9')
}