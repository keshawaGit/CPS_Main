#!/usr/bin/env python3
"""
Camera Controls Test Script
Tests the camera control functionality with detailed logging
"""

import logging
import time
from services.camera_service import CameraService

def setup_logging():
    """Setup detailed logging"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    return logging.getLogger(__name__)

def test_camera_controls():
    """Test camera controls with actual hardware"""
    logger = setup_logging()
    
    logger.info("🎥 Camera Controls Test Starting...")
    logger.info("=" * 60)
    
    # Initialize camera service
    camera_service = CameraService(logger)
    
    try:
        # Initialize camera
        logger.info("1. Initializing camera...")
        if not camera_service.initialize():
            logger.error("❌ Camera initialization failed")
            return False
        
        logger.info("✅ Camera initialized successfully")
        
        # Wait for camera to stabilize
        logger.info("2. Waiting for camera to stabilize...")
        time.sleep(3)
        
        # Test 1: Sunlight preset for bright conditions
        logger.info("3. Testing SUNLIGHT preset (for bright outdoor conditions)...")
        success = camera_service.apply_camera_preset('sunlight')
        if success:
            logger.info("✅ Sunlight preset applied - should reduce overexposure")
        else:
            logger.error("❌ Sunlight preset failed")
        
        time.sleep(5)  # Allow time to see changes
        
        # Test 2: Manual exposure control
        logger.info("4. Testing manual exposure control...")
        
        # Set very short exposure for bright conditions
        camera_service.update_camera_parameter('auto_exposure', False)
        camera_service.update_camera_parameter('exposure_time', 1500)  # Very short
        camera_service.update_camera_parameter('iso_sensitivity', 100)   # Low ISO
        
        time.sleep(3)
        
        # Test 3: White balance for daylight
        logger.info("5. Testing white balance for daylight...")
        camera_service.update_camera_parameter('auto_white_balance', False)
        camera_service.update_camera_parameter('white_balance_temperature', 6500)  # Daylight
        
        time.sleep(3)
        
        # Test 4: Image quality adjustments
        logger.info("6. Testing image quality adjustments...")
        camera_service.update_camera_parameter('brightness', -15)  # Reduce brightness significantly
        camera_service.update_camera_parameter('contrast', 25)     # Increase contrast
        camera_service.update_camera_parameter('saturation', 15)   # Boost saturation
        camera_service.update_camera_parameter('sharpness', 4)     # Maximum sharpness
        
        time.sleep(3)
        
        # Test 5: Focus to infinity for outdoor
        logger.info("7. Testing focus control...")
        camera_service.update_camera_parameter('auto_focus', False)
        camera_service.update_camera_parameter('focus_position', 255)  # Infinity
        
        logger.info("✅ All camera control tests completed!")
        logger.info("")
        logger.info("🔍 Expected Results:")
        logger.info("  - Much darker image (reduced exposure)")
        logger.info("  - Better color balance (daylight WB)")
        logger.info("  - Higher contrast and saturation")
        logger.info("  - Sharp focus at distance")
        logger.info("  - Less washed-out whites in sunlight")
        logger.info("")
        logger.info("⚠️ If no changes are visible, check:")
        logger.info("  - DepthAI camera control queue connection")
        logger.info("  - Camera firmware version")
        logger.info("  - Hardware camera control support")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
        return False
    
    finally:
        # Cleanup
        camera_service.close()
        logger.info("🔧 Camera service closed")

def main():
    """Main test function"""
    success = test_camera_controls()
    
    if success:
        print("\n✅ Camera controls test completed successfully!")
        print("Check the camera feed to see if the image quality changed.")
        print("For bright sunlight conditions, you should see:")
        print("  - Darker overall exposure")
        print("  - Better apple color detection")
        print("  - Less overexposed/whitish areas")
    else:
        print("\n❌ Camera controls test failed!")
        print("Check the logs above for error details.")

if __name__ == "__main__":
    main()
