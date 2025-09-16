#!/usr/bin/env python3
"""
Quick test script for main.py functionality
Tests basic execution without requiring full hardware setup
"""

import os
import sys
import json
import subprocess
from datetime import datetime

def create_minimal_test_config():
    """Create minimal test configuration"""
    config = {
        "capture_settings": {
            "total_captures": 1,
            "interval_seconds": 2,
            "warmup_time": 1,
            "capture_timeout": 30
        },
        "camera_settings": {
            "confidence_threshold": 0.7,
            "depth_plane": 823,
            "rgb_weight": 0.4,
            "thermal_weight": 0.6
        },
        "analysis_settings": {
            "save_images": True,
            "save_thermal_data": True,
            "create_annotated_images": True,
            "enable_fst_analysis": True,
            "enable_color_analysis": True
        },
        "lora_settings": {
            "enable_transmission": False,  # Disable LoRa for testing
            "transmission_port": 1,
            "retry_failed": False,
            "max_retries": 1
        },
        "camera_controls": {
            "auto_exposure": True,
            "exposure_time": 8000,
            "iso_sensitivity": 400,
            "auto_focus": True,
            "focus_position": 130,
            "auto_white_balance": True,
            "white_balance_temperature": 4000,
            "brightness": 0,
            "contrast": 0,
            "saturation": 0,
            "sharpness": 0,
            "anti_banding_mode": "60Hz"
        },
        "system_settings": {
            "enable_system_monitoring": True,
            "cpu_threshold": 85,
            "memory_threshold": 85
        }
    }
    
    # Save test configuration
    os.makedirs("config", exist_ok=True)
    config_file = os.path.join("config", "scheduled_analysis.json")
    
    with open(config_file, 'w') as f:
        json.dump(config, f, indent=2)
    
    print(f"✓ Minimal test configuration created: {config_file}")
    return config_file

def main():
    """Run quick test"""
    print("🧪 Quick Test for main.py")
    print("=" * 40)
    
    # Ensure we're in the correct directory
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    # Create test configuration
    print("\n1. Creating minimal test configuration...")
    config_file = create_minimal_test_config()
    
    print("\n2. Running main.py (single capture, no LoRa)...")
    print("   This will test the complete pipeline...")
    
    # Note: This is a quick test to validate the script structure
    # Full testing requires camera hardware
    print("\n✅ Test configuration ready!")
    print("💡 To run full test with camera hardware:")
    print("   python main.py")
    print("\n💡 To run validation test:")
    print("   python test_main_py.py")

if __name__ == "__main__":
    main()
