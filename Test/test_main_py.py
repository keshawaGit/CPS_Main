#!/usr/bin/env python3
"""
Test script for main.py scheduled analysis
Simulates WittyPi execution and validates main.py functionality
"""

import os
import sys
import json
import subprocess
import time
from datetime import datetime
from pathlib import Path

# Ensure we're in the correct directory
project_root = os.path.dirname(os.path.abspath(__file__))
os.chdir(project_root)

def create_test_configuration():
    """Create a test configuration for validation"""
    test_config = {
        "capture_settings": {
            "total_captures": 3,
            "interval_seconds": 5,
            "warmup_time": 2,
            "capture_timeout": 30,
            "description": "Test configuration for main.py validation"
        },
        "camera_settings": {
            "confidence_threshold": 0.7,
            "depth_plane": 823,
            "rgb_weight": 0.4,
            "thermal_weight": 0.6,
            "fps": 15.0,
            "resolution": "1080p",
            "poe_ip": "169.254.1.222"
        },
        "analysis_settings": {
            "save_images": True,
            "save_thermal_data": True,
            "create_annotated_images": True,
            "enable_fst_analysis": True,
            "enable_color_analysis": True
        },
        "lora_settings": {
            "enable_transmission": True,
            "transmission_port": 1,
            "retry_failed": True,
            "max_retries": 2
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
            "max_processing_time": 180,
            "cpu_threshold": 85,
            "memory_threshold": 85,
            "temperature_threshold": 70,
            "enable_system_monitoring": True
        }
    }
    
    # Save test configuration
    config_file = os.path.join("config", "scheduled_analysis.json")
    os.makedirs("config", exist_ok=True)
    
    with open(config_file, 'w') as f:
        json.dump(test_config, f, indent=2)
    
    print(f"✓ Test configuration created: {config_file}")
    return config_file

def check_prerequisites():
    """Check if all required files and directories exist"""
    required_files = [
        "main.py",
        "config/config_manager.py",
        "services/camera_service.py",
        "services/inference_service.py",
        "services/data_logger.py",
        "services/lora_send_from_detection.py",
        "models/detection_result.py"
    ]
    
    required_dirs = [
        "config",
        "services",
        "models",
        "utils",
        "ML_models"
    ]
    
    missing_files = []
    missing_dirs = []
    
    for file_path in required_files:
        if not os.path.exists(file_path):
            missing_files.append(file_path)
    
    for dir_path in required_dirs:
        if not os.path.exists(dir_path):
            missing_dirs.append(dir_path)
    
    if missing_files:
        print("❌ Missing required files:")
        for file_path in missing_files:
            print(f"   - {file_path}")
    
    if missing_dirs:
        print("❌ Missing required directories:")
        for dir_path in missing_dirs:
            print(f"   - {dir_path}")
    
    if missing_files or missing_dirs:
        return False
    
    print("✓ All prerequisites check passed")
    return True

def check_model_files():
    """Check if YOLO model files exist"""
    model_candidates = [
        "ML_models/best.pt",
        "ML_models/segmentation-model.pt",
        "best.pt",
        "segmentation-model.pt"
    ]
    
    found_models = []
    for model_path in model_candidates:
        if os.path.exists(model_path):
            found_models.append(model_path)
    
    if found_models:
        print(f"✓ Found YOLO models: {found_models}")
        return True
    else:
        print("⚠️  No YOLO model files found. Main.py will fail without a model.")
        print("   Expected model files:")
        for model_path in model_candidates:
            print(f"   - {model_path}")
        return False

def simulate_wittypi_execution():
    """Simulate WittyPi execution of main.py"""
    print("\n🚀 Simulating WittyPi execution of main.py...")
    print("=" * 50)
    
    # Execute main.py as WittyPi would
    try:
        result = subprocess.run(
            [sys.executable, "main.py"],
            capture_output=True,
            text=True,
            timeout=120  # 2 minute timeout
        )
        
        print("STDOUT:")
        print(result.stdout)
        
        if result.stderr:
            print("\nSTDERR:")
            print(result.stderr)
        
        print(f"\nExit code: {result.returncode}")
        
        if result.returncode == 0:
            print("✅ Main.py executed successfully!")
            return True
        else:
            print("❌ Main.py execution failed!")
            return False
            
    except subprocess.TimeoutExpired:
        print("⏱️  Main.py execution timed out (2 minutes)")
        return False
    except Exception as e:
        print(f"❌ Execution error: {e}")
        return False

def check_output_files():
    """Check if output files were created"""
    print("\n🔍 Checking output files...")
    
    exports_dir = "data/exports"
    if not os.path.exists(exports_dir):
        print(f"❌ No exports directory found: {exports_dir}")
        return False
    
    # Find the latest session directory
    session_dirs = [d for d in os.listdir(exports_dir) if d.startswith("session_")]
    if not session_dirs:
        print(f"❌ No session directories found in {exports_dir}")
        return False
    
    latest_session = sorted(session_dirs)[-1]
    session_path = os.path.join(exports_dir, latest_session)
    
    print(f"✓ Found latest session: {latest_session}")
    
    # Check for expected files
    expected_files = [
        "fruit_analysis_log.csv",
        f"session_summary_{latest_session}.json"
    ]
    
    expected_dirs = [
        "images",
        "images/rgb_original",
        "images/thermal_raw",
        "images/thermal_viz"
    ]
    
    found_files = []
    missing_files = []
    
    for file_name in expected_files:
        file_path = os.path.join(session_path, file_name)
        if os.path.exists(file_path):
            found_files.append(file_name)
        else:
            missing_files.append(file_name)
    
    found_dirs = []
    missing_dirs = []
    
    for dir_name in expected_dirs:
        dir_path = os.path.join(session_path, dir_name)
        if os.path.exists(dir_path):
            found_dirs.append(dir_name)
        else:
            missing_dirs.append(dir_name)
    
    print(f"✓ Found files: {found_files}")
    print(f"✓ Found directories: {found_dirs}")
    
    if missing_files:
        print(f"⚠️  Missing files: {missing_files}")
    
    if missing_dirs:
        print(f"⚠️  Missing directories: {missing_dirs}")
    
    return len(found_files) > 0 and len(found_dirs) > 0

def main():
    """Main test execution"""
    print("🧪 Testing main.py for WittyPi scheduled execution")
    print("=" * 60)
    
    # Check prerequisites
    print("\n1. Checking prerequisites...")
    if not check_prerequisites():
        print("❌ Prerequisites check failed. Cannot proceed.")
        return False
    
    # Check model files
    print("\n2. Checking model files...")
    model_check = check_model_files()
    
    # Create test configuration
    print("\n3. Creating test configuration...")
    config_file = create_test_configuration()
    
    # Simulate execution (only if model exists)
    if model_check:
        print("\n4. Simulating WittyPi execution...")
        execution_success = simulate_wittypi_execution()
        
        if execution_success:
            print("\n5. Checking output files...")
            output_check = check_output_files()
            
            if output_check:
                print("\n🎉 All tests passed! Main.py is ready for WittyPi scheduling.")
                return True
            else:
                print("\n⚠️  Main.py executed but output validation failed.")
                return False
        else:
            print("\n❌ Main.py execution failed.")
            return False
    else:
        print("\n⚠️  Skipping execution test due to missing model files.")
        print("   Please ensure YOLO model files are available before running main.py")
        return False

if __name__ == "__main__":
    success = main()
    exit_code = 0 if success else 1
    print(f"\nTest completed with exit code: {exit_code}")
    sys.exit(exit_code)
