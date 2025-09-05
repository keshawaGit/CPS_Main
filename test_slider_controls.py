#!/usr/bin/env python3
"""
Test Script for Camera Slider Controls
Tests each individual slider to ensure they update the camera in real-time
"""

import requests
import time
import json

# Configuration
WEB_PANEL_URL = "http://localhost:5000"

def test_slider_parameter(parameter, test_value, original_value, description):
    """Test a single camera parameter slider"""
    print(f"\n🧪 Testing {description} ({parameter})")
    print(f"   Original value: {original_value}")
    print(f"   Test value: {test_value}")
    
    # Update parameter
    response = requests.post(f"{WEB_PANEL_URL}/api/update_camera_parameter", 
                           json={"parameter": parameter, "value": test_value})
    
    if response.status_code == 200:
        data = response.json()
        if data.get('success') and data.get('camera_updated'):
            print(f"   ✅ Parameter updated successfully")
            time.sleep(1)  # Wait for camera to apply change
            
            # Reset to original value
            reset_response = requests.post(f"{WEB_PANEL_URL}/api/update_camera_parameter", 
                                         json={"parameter": parameter, "value": original_value})
            if reset_response.status_code == 200:
                reset_data = reset_response.json()
                if reset_data.get('success'):
                    print(f"   ↩️ Reset to original value")
                else:
                    print(f"   ⚠️ Failed to reset to original value")
            else:
                print(f"   ❌ Error resetting parameter")
        else:
            print(f"   ❌ Failed to update: {data.get('error', 'Unknown error')}")
    else:
        print(f"   ❌ HTTP Error: {response.status_code}")

def test_reset_functionality():
    """Test the reset functionality"""
    print(f"\n🔄 Testing Reset Functionality")
    
    # First, change several parameters
    print("   Changing multiple parameters...")
    changes = [
        ("brightness", 5),
        ("contrast", 3),
        ("saturation", -2),
        ("iso_sensitivity", 800)
    ]
    
    for param, value in changes:
        requests.post(f"{WEB_PANEL_URL}/api/update_camera_parameter", 
                     json={"parameter": param, "value": value})
        time.sleep(0.5)
    
    print("   Parameters changed")
    time.sleep(2)
    
    # Reset to defaults
    print("   Resetting to defaults...")
    response = requests.post(f"{WEB_PANEL_URL}/api/reset_camera_defaults", json={})
    
    if response.status_code == 200:
        data = response.json()
        if data.get('success'):
            print("   ✅ Reset successful")
            if 'camera_state' in data:
                print("   📊 New camera state:")
                for param, value in data['camera_state'].items():
                    print(f"      {param}: {value}")
        else:
            print(f"   ❌ Reset failed: {data.get('error')}")
    else:
        print(f"   ❌ HTTP Error: {response.status_code}")

def main():
    """Run all slider control tests"""
    print("🎛️ Camera Slider Controls Test")
    print("=" * 50)
    
    # Test parameters with their ranges and defaults
    test_parameters = [
        ("exposure_time", 15000, 8000, "Exposure Time"),
        ("iso_sensitivity", 800, 400, "ISO Sensitivity"),
        ("focus_position", 200, 130, "Focus Position"),
        ("white_balance_temperature", 5500, 4000, "White Balance Temperature"),
        ("brightness", 5, 0, "Brightness"),
        ("contrast", 3, 0, "Contrast"),
        ("saturation", -2, 0, "Saturation"),
        ("sharpness", 2, 0, "Sharpness")
    ]
    
    print(f"Testing {len(test_parameters)} slider parameters...")
    
    for parameter, test_value, original_value, description in test_parameters:
        try:
            test_slider_parameter(parameter, test_value, original_value, description)
            time.sleep(1)  # Brief pause between tests
        except Exception as e:
            print(f"   ❌ Error testing {parameter}: {e}")
    
    # Test reset functionality
    test_reset_functionality()
    
    print(f"\n✨ Slider control testing complete!")
    print("\n📝 Instructions:")
    print("1. Watch the camera feed while this test runs")
    print("2. You should see visible changes as each parameter is tested")
    print("3. Parameters should return to original values after each test")
    print("4. Reset should restore all default values and slider positions")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n⏹️ Test interrupted by user")
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
