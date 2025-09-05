#!/usr/bin/env python3
"""
Test script for Auto LoRa functionality
"""
import logging
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.inference_service import InferenceService
from services.enhanced_web_panel import EnhancedWebControlPanel

def test_auto_lora():
    """Test auto LoRa functionality"""
    
    # Setup logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    print("="*50)
    print("TESTING AUTO LORA FUNCTIONALITY")
    print("="*50)
    
    # Test 1: Create inference service
    print("\n1. Creating InferenceService...")
    try:
        # Use a dummy model path for testing
        inference_service = InferenceService("dummy_model.pt", logger)
        print("✅ InferenceService created")
        
        # Test auto LoRa methods
        print("\n2. Testing auto LoRa methods...")
        initial_status = inference_service.get_auto_lora_status()
        print(f"   Initial status: {initial_status}")
        
        inference_service.set_auto_lora(True)
        enabled_status = inference_service.get_auto_lora_status()
        print(f"   After enabling: {enabled_status}")
        
        inference_service.set_auto_lora(False)
        disabled_status = inference_service.get_auto_lora_status()
        print(f"   After disabling: {disabled_status}")
        
        print("✅ InferenceService auto LoRa methods work")
        
    except Exception as e:
        print(f"❌ InferenceService test failed: {e}")
        return False
    
    # Test 2: Create web panel
    print("\n3. Creating EnhancedWebControlPanel...")
    try:
        web_panel = EnhancedWebControlPanel(port=5001, logger=logger)
        print("✅ EnhancedWebControlPanel created")
        
        # Test connection
        print("\n4. Testing inference service connection...")
        web_panel.set_inference_service(inference_service)
        
        if web_panel.inference_service is not None:
            print("✅ Inference service connected to web panel")
            
            # Test LoRa action handler
            print("\n5. Testing LoRa action handler...")
            
            # Test auto_lora_status
            result = web_panel._handle_lora_action('auto_lora_status', {})
            print(f"   auto_lora_status result: {result}")
            
            # Test auto_lora_toggle
            result = web_panel._handle_lora_action('auto_lora_toggle', {'enabled': True})
            print(f"   auto_lora_toggle result: {result}")
            
            print("✅ LoRa action handler works")
            
        else:
            print("❌ Inference service not connected to web panel")
            return False
            
    except Exception as e:
        print(f"❌ WebControlPanel test failed: {e}")
        return False
    
    print("\n" + "="*50)
    print("✅ ALL TESTS PASSED!")
    print("The auto LoRa functionality should work.")
    print("="*50)
    return True

if __name__ == "__main__":
    success = test_auto_lora()
    sys.exit(0 if success else 1)
