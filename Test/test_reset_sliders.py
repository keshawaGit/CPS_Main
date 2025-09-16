#!/usr/bin/env python3
"""
Camera Controls Validation Test
Tests reset function and individual parameter updates
"""

import logging
import time
from services.camera_service import CameraService

def test_reset_and_sliders():
    """Test reset functionality and individual slider controls"""
    
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    logger.info("🔧 Camera Reset and Slider Test")
    logger.info("=" * 50)
    
    camera_service = CameraService(logger)
    
    try:
        if not camera_service.initialize():
            logger.error("❌ Camera initialization failed")
            return
        
        logger.info("✅ Camera initialized")
        time.sleep(2)
        
        # Show initial state
        logger.info("\n📋 Initial camera state:")
        initial_state = camera_service.get_camera_state()
        for param, value in initial_state.items():
            logger.info(f"  {param}: {value}")
        
        input("\nPress Enter to test individual parameter changes...")
        
        # Test 1: Individual parameter changes
        logger.info("\n1️⃣ Testing individual parameter changes...")
        
        logger.info("  Testing brightness adjustment...")
        camera_service.update_camera_parameter('brightness', -5)
        time.sleep(1)
        
        logger.info("  Testing contrast adjustment...")
        camera_service.update_camera_parameter('contrast', 8)
        time.sleep(1)
        
        logger.info("  Testing saturation adjustment...")
        camera_service.update_camera_parameter('saturation', 5)
        time.sleep(1)
        
        logger.info("  Testing exposure time adjustment...")
        camera_service.update_camera_parameter('exposure_time', 5000)
        time.sleep(1)
        
        logger.info("  Testing white balance adjustment...")
        camera_service.update_camera_parameter('white_balance_temperature', 5500)
        time.sleep(1)
        
        # Show modified state
        logger.info("\n📋 Modified camera state:")
        modified_state = camera_service.get_camera_state()
        for param, value in modified_state.items():
            if value != initial_state[param]:
                logger.info(f"  {param}: {initial_state[param]} → {value} ✓")
        
        input("\nYou should see changes in the camera feed. Press Enter to test reset...")
        
        # Test 2: Reset to hardware defaults
        logger.info("\n2️⃣ Testing reset to hardware defaults...")
        success = camera_service.reset_to_hardware_defaults()
        
        if success:
            logger.info("✅ Reset command sent successfully")
            time.sleep(2)
            
            # Show reset state
            logger.info("\n📋 Reset camera state:")
            reset_state = camera_service.get_camera_state()
            for param, value in reset_state.items():
                logger.info(f"  {param}: {value}")
                
            logger.info("\n🔍 Checking if reset worked:")
            reset_worked = True
            for param in ['brightness', 'contrast', 'saturation']:
                if reset_state[param] != 0:
                    logger.warning(f"  {param} not reset: {reset_state[param]} (should be 0)")
                    reset_worked = False
                else:
                    logger.info(f"  {param}: ✅ Reset to 0")
            
            if reset_state['auto_exposure'] and reset_state['auto_white_balance']:
                logger.info("  Auto modes: ✅ Enabled")
            else:
                logger.warning(f"  Auto modes not enabled: exposure={reset_state['auto_exposure']}, wb={reset_state['auto_white_balance']}")
                reset_worked = False
                
            if reset_worked:
                logger.info("✅ Reset successful - camera should look like original startup")
            else:
                logger.warning("⚠️ Reset may not have worked completely")
        else:
            logger.error("❌ Reset failed")
        
        logger.info("\n🎯 Expected Results:")
        logger.info("  - After parameter changes: Visible differences in feed")
        logger.info("  - After reset: Feed should look like original startup")
        logger.info("  - Green apples should stay green after reset")
        logger.info("  - No whitish/washed out appearance after reset")
        
    except Exception as e:
        logger.error(f"❌ Test failed: {e}")
    finally:
        camera_service.close()

if __name__ == "__main__":
    test_reset_and_sliders()
