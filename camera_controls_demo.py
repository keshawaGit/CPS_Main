#!/usr/bin/env python3
"""
Camera Controls Integration Demo
Demonstrates how the new camera controls work with DepthAI RGB camera parameters
"""

import logging
from services.camera_service import CameraService
from services.enhanced_web_panel import EnhancedWebControlPanel

def main():
    """Demonstrate camera controls integration"""
    
    # Setup logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    logger.info("🎥 Camera Controls Integration Demo")
    logger.info("=" * 50)
    
    # Initialize camera service
    logger.info("1. Initializing Camera Service...")
    camera_service = CameraService(logger)
    
    # In a real scenario, you would initialize the camera
    # if not camera_service.initialize():
    #     logger.error("❌ Camera initialization failed")
    #     return
    
    # Initialize web panel
    logger.info("2. Initializing Web Panel...")
    web_panel = EnhancedWebControlPanel(port=8080, logger=logger)
    
    if not web_panel.initialize():
        logger.error("❌ Web panel initialization failed")
        return
    
    # Register camera service with web panel
    logger.info("3. Connecting Camera Service to Web Panel...")
    web_panel.register_camera_service(camera_service)
    
    logger.info("✅ Integration Complete!")
    logger.info("")
    logger.info("📋 Available Camera Controls:")
    logger.info("  - Auto/Manual Exposure Control")
    logger.info("  - Exposure Time: 1000-30000 µs")
    logger.info("  - ISO Sensitivity: 100-1600")
    logger.info("  - Auto/Manual Focus Control") 
    logger.info("  - Focus Position: 0-255")
    logger.info("  - Auto/Manual White Balance")
    logger.info("  - White Balance Temperature: 1000-12000K")
    logger.info("  - Brightness: -10 to +10")
    logger.info("  - Contrast: -10 to +10")
    logger.info("  - Saturation: -10 to +10")
    logger.info("  - Sharpness: 0-4")
    logger.info("  - Anti-banding: Off/50Hz/60Hz")
    logger.info("")
    logger.info("🎛️ Camera Presets:")
    logger.info("  - Outdoor: High sharpness, daylight WB, low ISO")
    logger.info("  - Indoor: Tungsten WB, medium exposure")
    logger.info("  - Low Light: High ISO, long exposure, enhanced brightness")
    logger.info("")
    logger.info("🌐 Web Interface Available at: http://localhost:8080")
    logger.info("   Navigate to Camera Settings section to access controls")
    
    # Demo some camera parameter updates
    logger.info("")
    logger.info("🔧 Demo Camera Parameter Updates:")
    
    # Demo exposure control
    logger.info("  Setting manual exposure...")
    result = camera_service.update_camera_parameter('auto_exposure', False)
    logger.info(f"    Auto exposure off: {'✅' if result else '❌'}")
    
    result = camera_service.update_camera_parameter('exposure_time', 10000)
    logger.info(f"    Exposure time 10000µs: {'✅' if result else '❌'}")
    
    # Demo ISO setting
    result = camera_service.update_camera_parameter('iso_sensitivity', 400)
    logger.info(f"    ISO 400: {'✅' if result else '❌'}")
    
    # Demo focus control
    result = camera_service.update_camera_parameter('auto_focus', False)
    logger.info(f"    Manual focus mode: {'✅' if result else '❌'}")
    
    result = camera_service.update_camera_parameter('focus_position', 130)
    logger.info(f"    Focus position 130: {'✅' if result else '❌'}")
    
    # Demo white balance
    result = camera_service.update_camera_parameter('white_balance_temperature', 4000)
    logger.info(f"    White balance 4000K: {'✅' if result else '❌'}")
    
    # Demo image quality settings
    result = camera_service.update_camera_parameter('brightness', 5)
    logger.info(f"    Brightness +5: {'✅' if result else '❌'}")
    
    result = camera_service.update_camera_parameter('contrast', 3)
    logger.info(f"    Contrast +3: {'✅' if result else '❌'}")
    
    result = camera_service.update_camera_parameter('sharpness', 2)
    logger.info(f"    Sharpness +2: {'✅' if result else '❌'}")
    
    logger.info("")
    logger.info("✨ Demo completed! Camera controls are ready for use.")
    logger.info("   Start the main analysis system to use with live camera feed.")

if __name__ == "__main__":
    main()
