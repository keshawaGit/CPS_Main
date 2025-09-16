#!/usr/bin/env python3
"""
Quick Camera Settings Test
Test different camera settings to find optimal values for field conditions
"""

import logging
import time
from services.camera_service import CameraService

def test_progressive_settings():
    """Test progressively adjusted settings for field conditions"""
    
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    logger.info("🎥 Progressive Camera Settings Test")
    logger.info("=" * 50)
    
    camera_service = CameraService(logger)
    
    try:
        if not camera_service.initialize():
            logger.error("❌ Camera initialization failed")
            return
        
        logger.info("✅ Camera initialized. Testing progressive settings...")
        time.sleep(2)
        
        # Test 1: Balanced defaults (should work for most conditions)
        logger.info("\n1️⃣ Testing BALANCED defaults...")
        camera_service.update_camera_parameter('auto_exposure', False)
        camera_service.update_camera_parameter('exposure_time', 6000)
        camera_service.update_camera_parameter('iso_sensitivity', 300)
        camera_service.update_camera_parameter('auto_white_balance', False)
        camera_service.update_camera_parameter('white_balance_temperature', 4500)
        camera_service.update_camera_parameter('brightness', 0)
        camera_service.update_camera_parameter('contrast', 0)
        camera_service.update_camera_parameter('saturation', 0)
        logger.info("Applied: 6000µs exposure, ISO 300, 4500K WB, neutral image quality")
        
        input("Press Enter to continue to next test...")
        
        # Test 2: Moderate sunlight adjustment
        logger.info("\n2️⃣ Testing MODERATE sunlight adjustment...")
        camera_service.update_camera_parameter('exposure_time', 4000)  # Reduce exposure
        camera_service.update_camera_parameter('iso_sensitivity', 200)  # Lower ISO
        camera_service.update_camera_parameter('white_balance_temperature', 5200)  # Daylight
        camera_service.update_camera_parameter('brightness', -3)  # Slight reduction
        camera_service.update_camera_parameter('contrast', 5)    # Improve details
        logger.info("Applied: 4000µs exposure, ISO 200, 5200K WB, slight adjustments")
        
        input("Press Enter to continue to next test...")
        
        # Test 3: Stronger sunlight adjustment
        logger.info("\n3️⃣ Testing STRONGER sunlight adjustment...")
        camera_service.update_camera_parameter('exposure_time', 3000)  # Shorter exposure
        camera_service.update_camera_parameter('iso_sensitivity', 150)  # Lower ISO
        camera_service.update_camera_parameter('white_balance_temperature', 5800)  # More daylight
        camera_service.update_camera_parameter('brightness', -5)  # More reduction
        camera_service.update_camera_parameter('contrast', 8)    # Better details
        camera_service.update_camera_parameter('saturation', 3)  # Slight color boost
        logger.info("Applied: 3000µs exposure, ISO 150, 5800K WB, stronger adjustments")
        
        input("Press Enter to test auto modes...")
        
        # Test 4: Auto modes (for comparison)
        logger.info("\n4️⃣ Testing AUTO modes...")
        camera_service.update_camera_parameter('auto_exposure', True)
        camera_service.update_camera_parameter('auto_white_balance', True)
        camera_service.update_camera_parameter('brightness', 0)
        camera_service.update_camera_parameter('contrast', 0)
        camera_service.update_camera_parameter('saturation', 0)
        logger.info("Applied: Auto exposure, auto white balance, neutral image quality")
        
        logger.info("\n✅ Test completed!")
        logger.info("\n📋 Recommendations based on image quality:")
        logger.info("  - If image is too bright/washed out: Use test 2 or 3")
        logger.info("  - If image has color tint: Adjust white balance (4500-5800K)")
        logger.info("  - If apples hard to see: Increase contrast (5-10)")
        logger.info("  - If colors look flat: Increase saturation (2-5)")
        logger.info("  - If auto modes work well: Keep them enabled")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
    finally:
        camera_service.close()

if __name__ == "__main__":
    test_progressive_settings()
