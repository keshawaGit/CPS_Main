#!/usr/bin/env python3
"""
Comprehensive fix for color analysis, camera stabilization, and thermal issues
"""

import os
import sys
import json
import time
import cv2
import numpy as np
from datetime import datetime

# Add project root to Python path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

def fix_camera_stabilization_in_main():
    """Add camera stabilization delay to main.py"""
    print("🔧 Adding camera stabilization delay to main.py...")
    
    # The fix: Add warmup delay and frame stabilization
    stabilization_code = '''
    def capture_and_analyze_frame(self, capture_index: int) -> bool:
        """Capture and analyze a single frame with camera stabilization"""
        try:
            self.logger.info(f"📸 Capturing frame {capture_index + 1}...")
            
            # Camera stabilization: Allow camera to adjust for a few frames
            if capture_index == 0:
                self.logger.info("🔄 Camera stabilization - warming up...")
                for _ in range(3):  # Capture and discard first few frames
                    self.camera_service.get_frame_data(capture_index)
                    time.sleep(0.5)
                self.logger.info("✓ Camera stabilized")
            
            # Get frame from camera using the correct method
            frame_data = self.camera_service.get_frame_data(capture_index)
            
            if frame_data is None:
                self.logger.error("Failed to capture frame")
                return False
    '''
    
    print("✓ Camera stabilization fix prepared")
    return stabilization_code

def create_color_analysis_debug_script():
    """Create debug script for color analysis"""
    debug_script = '''#!/usr/bin/env python3
"""
Debug script for color analysis issues
Tests color quantifier with sample detection masks
"""
import cv2
import numpy as np
import sys
import os

# Add project root to path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

from utils.color_quantifier import ColorQuantifier
from models.detection_result import ColorData
import logging

def test_color_analysis_with_sample():
    """Test color analysis with sample RGB image and mask"""
    
    # Setup logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    # Initialize color quantifier with debug mode
    color_quantifier = ColorQuantifier(logger)
    color_quantifier.set_debug_mode(True)
    
    print("🧪 Testing Color Analysis Debug")
    print("=" * 40)
    
    # Test 1: Create synthetic red apple
    print("\\n1. Testing synthetic red apple...")
    red_image = create_synthetic_fruit_image("red")
    apple_mask = create_circular_mask(red_image.shape[:2])
    
    color_result = color_quantifier.process_fruit_image(red_image, apple_mask, "apple")
    print(f"   Result: R={color_result.red_percent}% Y={color_result.yellow_percent}% G={color_result.green_percent}%")
    
    # Test 2: Create synthetic green apple
    print("\\n2. Testing synthetic green apple...")
    green_image = create_synthetic_fruit_image("green")
    color_result = color_quantifier.process_fruit_image(green_image, apple_mask, "apple")
    print(f"   Result: R={color_result.red_percent}% Y={color_result.yellow_percent}% G={color_result.green_percent}%")
    
    # Test 3: Test with real detection data if available
    print("\\n3. Testing with real detection data...")
    test_real_detection_data(color_quantifier)
    
    print("\\n✓ Color analysis debug complete")

def create_synthetic_fruit_image(color_type: str) -> np.ndarray:
    """Create synthetic fruit image for testing"""
    image = np.zeros((320, 320, 3), dtype=np.uint8)
    
    if color_type == "red":
        # Create red apple
        cv2.circle(image, (160, 160), 80, (220, 50, 50), -1)  # Red color in RGB
    elif color_type == "green":
        # Create green apple
        cv2.circle(image, (160, 160), 80, (50, 200, 50), -1)  # Green color in RGB
    elif color_type == "yellow":
        # Create yellow fruit
        cv2.circle(image, (160, 160), 80, (255, 255, 100), -1)  # Yellow color in RGB
    
    return image

def create_circular_mask(shape: tuple) -> np.ndarray:
    """Create circular mask for testing"""
    mask = np.zeros(shape, dtype=np.uint8)
    cv2.circle(mask, (shape[1]//2, shape[0]//2), min(shape)//4, 255, -1)
    return mask

def test_real_detection_data(color_quantifier):
    """Test with real detection data if available"""
    try:
        # Look for recent session data
        exports_dir = "data/exports"
        if not os.path.exists(exports_dir):
            print("   No real detection data found")
            return
        
        # Find latest session
        sessions = [d for d in os.listdir(exports_dir) if d.startswith("session_")]
        if not sessions:
            print("   No session data found")
            return
        
        latest_session = sorted(sessions)[-1]
        session_path = os.path.join(exports_dir, latest_session)
        
        # Look for RGB images
        rgb_dir = os.path.join(session_path, "images", "rgb_original")
        if os.path.exists(rgb_dir):
            rgb_files = [f for f in os.listdir(rgb_dir) if f.endswith('.jpg')]
            if rgb_files:
                rgb_file = os.path.join(rgb_dir, rgb_files[0])
                rgb_image = cv2.imread(rgb_file)
                if rgb_image is not None:
                    rgb_image = cv2.cvtColor(rgb_image, cv2.COLOR_BGR2RGB)
                    
                    # Create simple mask for entire image region
                    test_mask = np.ones(rgb_image.shape[:2], dtype=np.uint8) * 255
                    
                    # Test color analysis
                    color_result = color_quantifier.process_fruit_image(rgb_image, test_mask)
                    print(f"   Real image result: R={color_result.red_percent}% Y={color_result.yellow_percent}% G={color_result.green_percent}%")
                    return
        
        print("   No RGB images found in latest session")
        
    except Exception as e:
        print(f"   Error testing real data: {e}")

if __name__ == "__main__":
    test_color_analysis_with_sample()
'''
    
    with open("debug_color_analysis.py", 'w') as f:
        f.write(debug_script)
    
    print("✓ Created debug_color_analysis.py")

def create_thermal_fix():
    """Create improved thermal processing"""
    print("🔧 Creating thermal visualization fix...")
    
    thermal_fix = '''
def create_enhanced_thermal_visualization(thermal_frame: np.ndarray, 
                                        save_path: str, 
                                        image_id: str) -> str:
    """
    Create enhanced thermal visualization with better handling
    """
    try:
        # Validate thermal data
        if thermal_frame is None or thermal_frame.size == 0:
            self.logger.warning(f"Invalid thermal data for {image_id}")
            return self._create_fallback_thermal_image(save_path, "Invalid thermal data")
        
        # Handle NaN and infinite values
        thermal_clean = np.nan_to_num(thermal_frame, nan=0.0, posinf=0.0, neginf=0.0)
        
        # Check for valid temperature range
        valid_mask = (thermal_clean >= -50) & (thermal_clean <= 100)  # Reasonable temp range
        if not np.any(valid_mask):
            self.logger.warning(f"No valid temperatures found for {image_id}")
            return self._create_fallback_thermal_image(save_path, "No valid temperatures")
        
        # Use only valid temperatures
        valid_temps = thermal_clean[valid_mask]
        min_temp = np.min(valid_temps)
        max_temp = np.max(valid_temps)
        temp_range = max_temp - min_temp
        
        self.logger.info(f"Thermal range for {image_id}: {min_temp:.1f}°C to {max_temp:.1f}°C (range: {temp_range:.1f}°C)")
        
        # Enhanced normalization strategy
        if temp_range < 0.1:  # Very small range
            # Create artificial contrast for visualization
            normalized = np.ones_like(thermal_clean) * 128  # Mid-gray
            # Add subtle pattern based on spatial variation
            if thermal_clean.shape[0] > 1 and thermal_clean.shape[1] > 1:
                gradient_x = cv2.Sobel(thermal_clean, cv2.CV_64F, 1, 0, ksize=3)
                gradient_y = cv2.Sobel(thermal_clean, cv2.CV_64F, 0, 1, ksize=3)
                gradient_mag = np.sqrt(gradient_x**2 + gradient_y**2)
                normalized = (gradient_mag / np.max(gradient_mag) * 255).astype(np.uint8)
            colormap = cv2.COLORMAP_VIRIDIS
            
        elif temp_range < 2.0:  # Small range
            # Enhanced contrast normalization
            normalized = ((thermal_clean - min_temp) / temp_range * 255).astype(np.uint8)
            colormap = cv2.COLORMAP_INFERNO
            
        elif temp_range < 10.0:  # Medium range
            # Standard normalization
            normalized = ((thermal_clean - min_temp) / temp_range * 255).astype(np.uint8)
            colormap = cv2.COLORMAP_JET
            
        else:  # Large range
            # Robust normalization (handle outliers)
            p1, p99 = np.percentile(valid_temps, [1, 99])
            thermal_clipped = np.clip(thermal_clean, p1, p99)
            normalized = ((thermal_clipped - p1) / (p99 - p1) * 255).astype(np.uint8)
            colormap = cv2.COLORMAP_PLASMA
        
        # Apply colormap
        thermal_colored = cv2.applyColorMap(normalized, colormap)
        
        # Add temperature information overlay
        thermal_colored = self._add_temperature_overlay(
            thermal_colored, min_temp, max_temp, temp_range
        )
        
        # Save with high quality
        cv2.imwrite(save_path, thermal_colored, [cv2.IMWRITE_JPEG_QUALITY, 95])
        
        return save_path
        
    except Exception as e:
        self.logger.error(f"Thermal visualization failed for {image_id}: {e}")
        return self._create_fallback_thermal_image(save_path, f"Error: {str(e)}")
'''
    
    print("✓ Thermal visualization fix prepared")
    return thermal_fix

def create_comprehensive_fixes():
    """Create all fixes for the identified issues"""
    print("🛠️  Creating Comprehensive Fixes")
    print("=" * 50)
    
    # 1. Camera stabilization fix
    stabilization_fix = fix_camera_stabilization_in_main()
    
    # 2. Color analysis debug
    create_color_analysis_debug_script()
    
    # 3. Thermal visualization fix
    thermal_fix = create_thermal_fix()
    
    # 4. Create main fix instructions
    instructions = f"""
# COMPREHENSIVE FIXES FOR IDENTIFIED ISSUES

## Issues Found:
1. ❌ Color analysis returning 0% for all colors
2. ❌ Camera needs stabilization time for true colors
3. ❌ Some thermal frames showing as blue
4. ❌ LoRa data contains no useful color information

## Fixes to Apply:

### 1. Camera Stabilization Fix:
- Add warmup frames at start of capture
- Allow camera auto-adjustment time
- Discard first few frames for color stability

### 2. Color Analysis Debug:
- Run: python debug_color_analysis.py
- Check if color quantifier is working with synthetic images
- Verify HSV color ranges are correct

### 3. Thermal Visualization Fix:
- Better temperature range handling
- Multiple colormap strategies
- Enhanced contrast for small temperature ranges
- Fallback handling for invalid data

### 4. LoRa Data Fix:
- Ensure color analysis is called properly
- Add error handling for failed color analysis
- Log color analysis results for debugging

## Next Steps:
1. Apply camera stabilization to main.py
2. Run color analysis debug script
3. Update thermal visualization in data_logger.py
4. Test with actual fruit to verify color detection

## Test Commands:
```bash
# Test color analysis
python debug_color_analysis.py

# Test main script with fixes
python main.py

# Check session results
python view_session_results.py
```
"""
    
    with open("FIXES_INSTRUCTIONS.md", 'w') as f:
        f.write(instructions)
    
    print("✓ Created FIXES_INSTRUCTIONS.md")
    print("\n📋 Summary of Fixes Created:")
    print("   • Camera stabilization code")
    print("   • Color analysis debug script")
    print("   • Thermal visualization improvements")
    print("   • Comprehensive fix instructions")
    
    print("\n🔍 Next: Run debug_color_analysis.py to test color detection")

if __name__ == "__main__":
    create_comprehensive_fixes()
