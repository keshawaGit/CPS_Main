#!/usr/bin/env python3
"""
Quick script to fix camera overexposure
Run this before starting the main application
"""

import depthai as dai
import time
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def fix_camera_exposure():
    """Quick fix for overexposed camera"""
    try:
        # Connect to device
        poe_device = dai.DeviceInfo("192.168.30.20")  # Your POE IP
        device = dai.Device(poe_device)
        logger.info("✓ Connected to camera")
        
        # Create simple pipeline
        pipeline = dai.Pipeline()
        
        # RGB Camera
        cam_rgb = pipeline.create(dai.node.ColorCamera)
        cam_rgb.setBoardSocket(dai.CameraBoardSocket.CAM_A)  # Adjust if needed
        cam_rgb.setResolution(dai.ColorCameraProperties.SensorResolution.THE_1080_P)
        cam_rgb.setFps(15)
        
        # Apply low exposure settings immediately
        cam_rgb.initialControl.setManualExposure(3000, 100)  # Very low exposure & ISO
        cam_rgb.initialControl.setBrightness(-5)             # Very dark
        cam_rgb.initialControl.setContrast(-2)               # Lower contrast
        
        # Control input
        control_in = pipeline.create(dai.node.XLinkIn)
        control_in.setStreamName("control")
        control_in.out.link(cam_rgb.inputControl)
        
        # Output (not needed but pipeline requires it)
        out = pipeline.create(dai.node.XLinkOut)
        out.setStreamName("out")
        cam_rgb.isp.link(out.input)
        
        # Start pipeline
        device.startPipeline(pipeline)
        control_queue = device.getInputQueue("control")
        
        logger.info("✓ Pipeline started, applying exposure fixes...")
        
        # Send additional control commands
        time.sleep(1)  # Let pipeline start
        
        # Send multiple exposure commands to ensure they stick
        for i in range(3):
            ctrl = dai.CameraControl()
            ctrl.setManualExposure(2000, 100)  # Even lower
            ctrl.setBrightness(-5)
            control_queue.send(ctrl)
            time.sleep(0.5)
            logger.info(f"✓ Sent exposure fix command {i+1}/3")
        
        logger.info("✓ Camera exposure fixed! You can now start the main application.")
        
        # Keep connection for a bit to ensure settings stick
        time.sleep(2)
        device.close()
        
    except Exception as e:
        logger.error(f"Failed to fix camera exposure: {e}")
        return False
    
    return True

if __name__ == "__main__":
    print("🔧 Fixing camera overexposure...")
    if fix_camera_exposure():
        print("✅ Camera fixed! Now run: python main.py")
    else:
        print("❌ Fix failed. Check camera connection.")