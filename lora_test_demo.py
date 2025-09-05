"""
LoRa Testing Demo Script
Shows how to use the enhanced web panel with LoRa testing functionality
"""
import logging
import time
from services.enhanced_web_panel import EnhancedWebControlPanel

def setup_logging():
    """Setup basic logging"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    return logging.getLogger(__name__)

def main():
    """Run the enhanced web panel with LoRa testing"""
    logger = setup_logging()
    
    logger.info("Starting Enhanced Web Panel with LoRa Testing...")
    
    # Create web panel
    web_panel = EnhancedWebControlPanel(port=5000, logger=logger)
    
    # Initialize web panel
    if not web_panel.initialize():
        logger.error("Failed to initialize web panel")
        return
    
    # Start the web server
    web_panel.start()
    
    logger.info("🌐 Web Panel started at http://localhost:5000")
    logger.info("📡 LoRa Testing controls are available in the web interface")
    logger.info("")
    logger.info("LoRa Testing Features:")
    logger.info("  ✅ Serial Connection Test")
    logger.info("  ✅ LoRa Initialization Test")
    logger.info("  ✅ Network Join Test")
    logger.info("  ✅ Dummy Data Transmission")
    logger.info("  ✅ Manual Detection Data")
    logger.info("  ✅ Custom Payload Testing")
    logger.info("")
    logger.info("Steps to test LoRa:")
    logger.info("  1. Open http://localhost:5000 in your browser")
    logger.info("  2. Scroll down to the 'LoRa Testing' section")
    logger.info("  3. Start with 'Serial Test' to check connection")
    logger.info("  4. Then try 'Init Test' to configure the LoRa module")
    logger.info("  5. Use 'Join Test' to connect to LoRaWAN network")
    logger.info("  6. Send dummy data with different test buttons")
    logger.info("  7. Try manual detection data with FST and color values")
    logger.info("")
    logger.info("Note: Make sure your LoRa module is connected to the correct COM port")
    logger.info("      You can check/modify the port in services/lora_test_service.py")
    logger.info("")
    logger.info("Press Ctrl+C to stop the server")
    
    try:
        # Keep the server running
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        web_panel.stop()

if __name__ == "__main__":
    main()
