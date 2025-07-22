#!/usr/bin/env python3
"""
Color detection testing utility using exact ImageBasedFruitColorQuantifier ranges
"""
import cv2
import numpy as np
import sys
import os

# Add the project root to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_color_detection():
    """Test color detection with exact ranges"""
    
    try:
        from utils.color_quantifier import ColorQuantifier
        import logging
        
        # Setup logging
        logging.basicConfig(level=logging.INFO)
        logger = logging.getLogger(__name__)
        
        # Initialize color quantifier with debug mode
        quantifier = ColorQuantifier(logger)
        quantifier.set_debug_mode(True)
        
        print("🧪 Color Detection Testing with ImageBasedFruitColorQuantifier Ranges")
        print("=" * 70)
        
        # Validate color ranges
        if not quantifier.validate_color_ranges():
            print("❌ Color range validation failed!")
            return
        
        print("✅ Color range validation passed!")
        print("\nCurrent color ranges:")
        ranges_info = quantifier.get_color_ranges_info()
        for color, range_info in ranges_info.items():
            print(f"  {color}: {range_info}")
        
        # Test with sample colors
        quantifier.test_with_sample_colors()
        
        # Test with fruit-specific colors
        test_fruit_colors(quantifier)
        
        # Test edge cases
        test_edge_cases(quantifier)
        
        print("\n✅ All tests completed!")
        
    except ImportError as e:
        print(f"❌ Import error: {e}")
        print("Make sure you're running from the project root directory")
    except Exception as e:
        print(f"❌ Test failed: {e}")
        import traceback
        traceback.print_exc()

def test_fruit_colors(quantifier):
    """Test with realistic fruit colors"""
    print("\n🍎 Testing with realistic fruit colors:")
    print("-" * 50)
    
    fruit_colors = {
        # Red fruits
        'Red Apple': [180, 30, 30],
        'Deep Red Apple': [139, 0, 0], 
        'Cherry Red': [220, 20, 60],
        'Red Grape': [100, 20, 60],
        
        # Yellow/Orange fruits  
        'Yellow Apple': [255, 200, 50],
        'Golden Apple': [255, 215, 0],
        'Orange': [255, 165, 0],
        'Yellow Grape': [255, 255, 150],
        
        # Green fruits
        'Green Apple': [120, 180, 50],
        'Lime Green': [50, 205, 50],
        'Green Grape': [180, 220, 120],
        'Dark Green': [0, 100, 0],
        
        # Edge cases
        'Very Dark Red': [80, 0, 0],
        'Light Pink': [255, 182, 193], 
        'Brown-ish': [165, 42, 42],
        'Off White': [245, 245, 220]
    }
    
    for fruit_name, rgb in fruit_colors.items():
        test_image = np.full((50, 50, 3), rgb, dtype=np.uint8)
        mask = np.ones((50, 50), dtype=bool)
        
        fruit_type = 'apple' if 'Apple' in fruit_name else 'grape'
        result = quantifier.process_fruit_image(test_image, mask, fruit_type)
        
        total = result.red_percent + result.yellow_percent + result.green_percent
        dominant = get_dominant_color(result)
        
        print(f"{fruit_name:15} RGB{rgb}: R:{result.red_percent:5.1f}% Y:{result.yellow_percent:5.1f}% G:{result.green_percent:5.1f}% | Total:{total:5.1f}% | Dom:{dominant}")

def test_edge_cases(quantifier):
    """Test edge cases and potential problem scenarios"""
    print("\n⚠️  Testing edge cases:")
    print("-" * 30)
    
    edge_cases = {
        'Pure Black': [0, 0, 0],
        'Pure White': [255, 255, 255],
        'Gray': [128, 128, 128],
        'HSV Red Boundary 1': [255, 0, 0],      # Should be red (H=0)
        'HSV Red Boundary 2': [128, 0, 64],     # Should be red (H=165+)
        'HSV Yellow Boundary': [255, 255, 0],   # Should be yellow (H=20-34)
        'HSV Green Boundary': [0, 255, 0],      # Should be green (H=35-85)
    }
    
    for case_name, rgb in edge_cases.items():
        test_image = np.full((50, 50, 3), rgb, dtype=np.uint8)
        mask = np.ones((50, 50), dtype=bool)
        
        result = quantifier.process_fruit_image(test_image, mask)
        total = result.red_percent + result.yellow_percent + result.green_percent
        
        # Convert to HSV to show what HSV values we're testing
        hsv = cv2.cvtColor(np.array([[rgb]], dtype=np.uint8), cv2.COLOR_RGB2HSV)[0][0]
        
        print(f"{case_name:20} RGB{rgb} HSV{list(hsv)}: R:{result.red_percent:4.1f}% Y:{result.yellow_percent:4.1f}% G:{result.green_percent:4.1f}% Tot:{total:4.1f}%")

def get_dominant_color(result):
    """Get the dominant color name"""
    colors = {
        'R': result.red_percent,
        'Y': result.yellow_percent, 
        'G': result.green_percent
    }
    return max(colors, key=colors.get)

def analyze_hsv_ranges():
    """Analyze the HSV ranges being used"""
    print("\n📊 HSV Range Analysis:")
    print("-" * 30)
    
    # Expected ranges from ImageBasedFruitColorQuantifier
    ranges = {
        'RED_PRIMARY': ([0, 50, 50], [19, 255, 255]),
        'RED_SECONDARY': ([165, 50, 50], [180, 255, 255]), 
        'YELLOW': ([20, 40, 40], [34, 255, 255]),
        'GREEN': ([35, 40, 40], [85, 255, 255])
    }
    
    for range_name, (lower, upper) in ranges.items():
        print(f"{range_name:15}: H:{lower[0]:3d}-{upper[0]:3d} S:{lower[1]:3d}+ V:{lower[2]:3d}+")
    
    print("\nHSV Range Coverage:")
    print("  Red covers:    H=0-19 and H=165-180 (covers red wrap-around)")
    print("  Yellow covers: H=20-34 (narrow yellow band)")  
    print("  Green covers:  H=35-85 (wide green range)")
    print("  Gap:           H=86-164 (cyan, blue, purple - not detected)")

def test_with_real_camera_data():
    """Test with simulated camera-like data"""
    print("\n📷 Testing with camera-like conditions:")
    print("-" * 40)
    
    # Simulate different lighting conditions
    lighting_conditions = {
        'Normal Light': 1.0,
        'Bright Light': 1.3,
        'Dim Light': 0.7,
        'Very Dim': 0.4
    }
    
    base_colors = {
        'Red Apple': [180, 30, 30],
        'Green Apple': [120, 180, 50],
        'Yellow Apple': [255, 200, 50]
    }
    
    from utils.color_quantifier import ColorQuantifier
    import logging
    quantifier = ColorQuantifier(logging.getLogger(__name__))
    
    for light_name, light_factor in lighting_conditions.items():
        print(f"\n{light_name} (factor: {light_factor}):")
        
        for fruit_name, base_rgb in base_colors.items():
            # Apply lighting factor
            adjusted_rgb = [min(255, int(c * light_factor)) for c in base_rgb]
            
            test_image = np.full((50, 50, 3), adjusted_rgb, dtype=np.uint8)
            mask = np.ones((50, 50), dtype=bool)
            
            result = quantifier.process_fruit_image(test_image, mask)
            dominant = get_dominant_color(result)
            
            print(f"  {fruit_name:12} RGB{adjusted_rgb}: Dom:{dominant} R:{result.red_percent:4.1f}% Y:{result.yellow_percent:4.1f}% G:{result.green_percent:4.1f}%")

if __name__ == "__main__":
    print("🧪 Color Detection Testing Utility")
    print("=" * 50)
    
    # Run all tests
    test_color_detection()
    analyze_hsv_ranges()
    test_with_real_camera_data()
    
    print("\n✅ Color detection testing completed!")
    print("\nTo debug color issues:")
    print("1. Check if RGB colors fall within expected HSV ranges")
    print("2. Verify lighting conditions aren't too dim/bright")
    print("3. Ensure mask contains actual fruit pixels")
    print("4. Consider if colors fall in the H=86-164 gap (cyan/blue/purple)")#!/usr/bin/env python3
"""
Color detection testing utility
"""
import cv2
import numpy as np
import matplotlib.pyplot as plt
from utils.color_quantifier import ColorQuantifier
import logging

def test_color_detection():
    """Test color detection with sample images and ranges"""
    
    # Setup logging
    logging.basicConfig(level=logging.INFO)
    logger = logging.getLogger(__name__)
    
    # Initialize color quantifier with debug mode
    quantifier = ColorQuantifier(logger)
    quantifier.set_debug_mode(True)
    
    # Validate color ranges
    if not quantifier.validate_color_ranges():
        print("❌ Color range validation failed!")
        return
    
    print("✅ Color range validation passed!")
    print("Current color ranges:")
    ranges_info = quantifier.get_color_ranges_info()
    for color, range_info in ranges_info.items():
        print(f"  {color}: {range_info}")
    
    # Test with synthetic color patches
    test_synthetic_colors(quantifier)
    
    # Test HSV color space visualization
    visualize_hsv_ranges(quantifier)

def test_synthetic_colors(quantifier):
    """Test with synthetic color patches"""
    print("\n🎨 Testing with synthetic color patches...")
    
    # Create test images with known colors
    test_colors = {
        'Pure Red': [255, 0, 0],
        'Pure Green': [0, 255, 0], 
        'Pure Yellow': [255, 255, 0],
        'Apple Red': [220, 50, 50],
        'Grape Purple': [128, 0, 128],
        'Lime Green': [50, 205, 50],
        'Orange': [255, 165, 0]
    }
    
    for color_name, rgb_color in test_colors.items():
        # Create 100x100 patch
        test_image = np.full((100, 100, 3), rgb_color, dtype=np.uint8)
        mask = np.ones((100, 100), dtype=bool)
        
        # Analyze color
        result = quantifier.process_fruit_image(test_image, mask, "test")
        
        print(f"\n{color_name} RGB{rgb_color}:")
        print(f"  Red: {result.red_percent:.1f}%")
        print(f"  Yellow: {result.yellow_percent:.1f}%") 
        print(f"  Green: {result.green_percent:.1f}%")
        print(f"  Total: {result.red_percent + result.yellow_percent + result.green_percent:.1f}%")

def visualize_hsv_ranges(quantifier):
    """Visualize HSV color ranges"""
    print("\n📊 Creating HSV range visualization...")
    
    try:
        # Create HSV color wheel
        h = np.arange(0, 180, 1)
        s = np.full_like(h, 255)
        v = np.full_like(h, 255)
        
        hsv_strip = np.stack([h, s, v], axis=-1)
        hsv_strip = hsv_strip.reshape(1, -1, 3).astype(np.uint8)
        
        # Convert to RGB for display
        rgb_strip = cv2.cvtColor(hsv_strip, cv2.COLOR_HSV2RGB)
        
        # Create visualization
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 6))
        
        # Show color strip
        ax1.imshow(rgb_strip)
        ax1.set_xlim(0, 180)
        ax1.set_xlabel('Hue Value (0-179)')
        ax1.set_title('HSV Hue Range')
        ax1.set_yticks([])
        
        # Add range markers
        ranges = quantifier.color_ranges
        
        # Red ranges (primary and secondary)
        red_primary = ranges['red']['primary']
        red_secondary = ranges['red']['secondary']
        ax1.axvspan(red_primary[0][0], red_primary[1][0], alpha=0.3, color='red', label='Red Primary')
        ax1.axvspan(red_secondary[0][0], red_secondary[1][0], alpha=0.3, color='darkred', label='Red Secondary')
        
        # Yellow range
        yellow_range = ranges['yellow']['primary']
        ax1.axvspan(yellow_range[0][0], yellow_range[1][0], alpha=0.3, color='yellow', label='Yellow')
        
        # Green range
        green_range = ranges['green']['primary']
        ax1.axvspan(green_range[0][0], green_range[1][0], alpha=0.3, color='green', label='Green')
        
        ax1.legend()
        
        # Show saturation/value requirements
        ax2.bar(['Red S/V', 'Yellow S/V', 'Green S/V'], 
               [red_primary[0][1], yellow_range[0][1], green_range[0][1]], 
               color=['red', 'yellow', 'green'], alpha=0.7)
        ax2.set_ylabel('Minimum S/V Value')
        ax2.set_title('Saturation/Value Thresholds')
        ax2.set_ylim(0, 255)
        
        plt.tight_layout()
        plt.savefig('hsv_color_ranges.png', dpi=150, bbox_inches='tight')
        print("✅ HSV visualization saved as 'hsv_color_ranges.png'")
        
    except Exception as e:
        print(f"❌ Could not create visualization: {e}")

def test_real_fruit_colors():
    """Test with typical fruit color values"""
    print("\n🍎 Testing with typical fruit colors...")
    
    quantifier = ColorQuantifier()
    quantifier.set_debug_mode(True)
    
    # Typical fruit colors in RGB
    fruit_colors = {
        'Red Apple': [180, 30, 30],
        'Green Apple': [120, 180, 50],
        'Yellow Apple': [255, 200, 50],
        'Red Grape': [100, 20, 60],
        'Green Grape': [180, 220, 120],
        'Purple Grape': [80, 40, 100]
    }
    
    for fruit_name, rgb in fruit_colors.items():
        test_image = np.full((50, 50, 3), rgb, dtype=np.uint8)
        mask = np.ones((50, 50), dtype=bool)
        
        fruit_type = 'apple' if 'Apple' in fruit_name else 'grape'
        result = quantifier.process_fruit_image(test_image, mask, fruit_type)
        
        print(f"\n{fruit_name} RGB{rgb}:")
        print(f"  R:{result.red_percent:.1f}% Y:{result.yellow_percent:.1f}% G:{result.green_percent:.1f}%")

def check_color_constants():
    """Check if color constants are properly defined"""
    print("\n🔧 Checking color constants...")
    
    try:
        from config.constants import COLOR_RANGES, COLOR_RED, COLOR_YELLOW, COLOR_GREEN
        
        print(f"✅ Color constants imported successfully")
        print(f"  COLOR_RED: {COLOR_RED}")
        print(f"  COLOR_YELLOW: {COLOR_YELLOW}")  
        print(f"  COLOR_GREEN: {COLOR_GREEN}")
        
        if COLOR_RANGES:
            print(f"✅ COLOR_RANGES defined with {len(COLOR_RANGES)} colors")
            for color, ranges in COLOR_RANGES.items():
                print(f"  {color}: {len(ranges) if isinstance(ranges, (list, tuple)) else 'single range'}")
        else:
            print("❌ COLOR_RANGES is empty or undefined")
            
    except ImportError as e:
        print(f"❌ Could not import color constants: {e}")
        print("Make sure config/constants.py defines COLOR_RANGES, COLOR_RED, COLOR_YELLOW, COLOR_GREEN")

if __name__ == "__main__":
    print("🧪 Color Detection Testing Utility")
    print("=" * 50)
    
    # Run all tests
    check_color_constants()
    test_color_detection()
    test_real_fruit_colors()
    
    print("\n✅ Color detection testing completed!")
    print("Check the terminal output and 'hsv_color_ranges.png' for results.")