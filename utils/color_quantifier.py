"""
Improved color quantification utilities for fruit analysis
Uses exact color ranges from ImageBasedFruitColorQuantifier
"""
import cv2
import numpy as np
import logging
from typing import Optional, Tuple, Dict
from models.detection_result import ColorData
from config.constants import COLOR_RED, COLOR_YELLOW, COLOR_GREEN

class ColorQuantifier:
    """Quantify color distribution in fruit regions with improved accuracy"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        
        # Use EXACT color ranges from ImageBasedFruitColorQuantifier
        self.color_ranges = {
            COLOR_RED: [
                np.array([0, 50, 50]), np.array([19, 255, 255]),      # Lower red range
                np.array([165, 50, 50]), np.array([180, 255, 255])    # Upper red range (wrap-around)
            ],
            COLOR_YELLOW: [
                np.array([20, 40, 40]), np.array([34, 255, 255])      # Yellow range
            ],
            COLOR_GREEN: [
                np.array([35, 40, 40]), np.array([85, 255, 255])      # Green range
            ]
        }
        
        # Debug mode for testing
        self.debug_mode = False
    
    def set_debug_mode(self, enabled: bool) -> None:
        """Enable/disable debug mode for color analysis"""
        self.debug_mode = enabled
    
    def process_fruit_image(self, rgb_image: np.ndarray, 
                           mask: np.ndarray, fruit_type: str = None) -> Optional[ColorData]:
        """
        Process fruit image to quantify color distribution
        
        Args:
            rgb_image: RGB image data
            mask: Binary mask for the fruit region
            fruit_type: Type of fruit ('apple' or 'grape') for adaptive thresholds
            
        Returns:
            ColorData object with color percentages, or None if processing fails
        """
        try:
            # Validate inputs
            if rgb_image is None or mask is None:
                if self.logger:
                    self.logger.warning("Invalid input: rgb_image or mask is None")
                return ColorData(0, 0, 0)
            
            if rgb_image.size == 0 or mask.size == 0:
                if self.logger:
                    self.logger.warning("Empty input arrays")
                return ColorData(0, 0, 0)
            
            # Resize mask if needed (same logic as original)
            binary_mask = self._resize_mask_if_needed(mask, rgb_image.shape[:2])
            
            # Check if we have any fruit pixels
            total_fruit_pixels = np.sum(binary_mask)
            if total_fruit_pixels == 0:
                if self.logger:
                    self.logger.warning("No fruit pixels found in mask")
                return ColorData(0, 0, 0)
            
            # Quantify colors using EXACT original logic
            color_distribution = self._quantify_colors_original_logic(rgb_image, binary_mask, fruit_type)
            
            if self.debug_mode and self.logger:
                self._log_color_analysis(color_distribution, total_fruit_pixels, fruit_type)
            
            return color_distribution
            
        except Exception as e:
            if self.logger:
                self.logger.error(f"Failed to process fruit colors: {e}")
            return ColorData(0, 0, 0)
    
    def _resize_mask_if_needed(self, mask: np.ndarray, 
                              target_shape: Tuple[int, int]) -> np.ndarray:
        """
        Resize mask to match target shape if needed
        EXACT same logic as original ImageBasedFruitColorQuantifier
        """
        binary_mask = mask.astype(bool)
        
        if binary_mask.shape != target_shape:
            resized_mask = cv2.resize(
                binary_mask.astype(np.uint8), 
                (target_shape[1], target_shape[0]),  
                interpolation=cv2.INTER_NEAREST
            ).astype(bool)
            return resized_mask
        
        return binary_mask
    
    def _quantify_colors_original_logic(self, rgb_image: np.ndarray, 
                                       binary_mask: np.ndarray, 
                                       fruit_type: str = None) -> ColorData:
        """
        Use EXACT same color quantification logic as ImageBasedFruitColorQuantifier
        """
        # Count total pixels in the fruit
        total_fruit_pixels = np.sum(binary_mask)
        
        # Convert to HSV (same as original)
        hsv_image = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2HSV)
        
        color_pixels = {COLOR_RED: 0, COLOR_YELLOW: 0, COLOR_GREEN: 0}
        
        # Handle RED color with wrap-around (EXACT same logic)
        lower_red_range = self.color_ranges[COLOR_RED][0]
        upper_red_range = self.color_ranges[COLOR_RED][1]
        lower_red_wrap = self.color_ranges[COLOR_RED][2] 
        upper_red_wrap = self.color_ranges[COLOR_RED][3]

        mask_red_primary = cv2.inRange(hsv_image, lower_red_range, upper_red_range)
        mask_red_secondary = cv2.inRange(hsv_image, lower_red_wrap, upper_red_wrap)
        mask_red_combined = cv2.bitwise_or(mask_red_primary, mask_red_secondary)
        mask_red_combined = cv2.bitwise_and(mask_red_combined, binary_mask.astype(np.uint8) * 255)
        color_pixels[COLOR_RED] = np.sum(mask_red_combined > 0)
        
        # Handle YELLOW and GREEN colors (EXACT same logic)
        for color in [COLOR_YELLOW, COLOR_GREEN]:
            lower = self.color_ranges[color][0]
            upper = self.color_ranges[color][1]
            color_mask = cv2.inRange(hsv_image, lower, upper)
            
            # Apply fruit mask to color mask
            color_mask = cv2.bitwise_and(color_mask, binary_mask.astype(np.uint8) * 255)
            color_pixels[color] = np.sum(color_mask > 0)
        
        # Calculate percentages (EXACT same logic)
        red_percent = (color_pixels[COLOR_RED] / total_fruit_pixels) * 100
        yellow_percent = (color_pixels[COLOR_YELLOW] / total_fruit_pixels) * 100
        green_percent = (color_pixels[COLOR_GREEN] / total_fruit_pixels) * 100
        
        # Optional: Log results like original (only if logger available)
        if self.logger:
            self.logger.info(
                f"Color distribution - Red: {red_percent:.2f}%, Yellow: {yellow_percent:.2f}%, Green: {green_percent:.2f}%"
            )
        
        # Return as ColorData (same rounding as original)
        return ColorData(
            red_percent=round(red_percent, 2),
            yellow_percent=round(yellow_percent, 2),
            green_percent=round(green_percent, 2)
        )
    
    def _log_color_analysis(self, color_data: ColorData, total_pixels: int, fruit_type: str = None):
        """Log detailed color analysis for debugging"""
        self.logger.info(f"=== Color Analysis Debug ===")
        self.logger.info(f"  Fruit Type: {fruit_type or 'Unknown'}")
        self.logger.info(f"  Total Pixels: {total_pixels}")
        self.logger.info(f"  Red: {color_data.red_percent:.2f}%")
        self.logger.info(f"  Yellow: {color_data.yellow_percent:.2f}%")
        self.logger.info(f"  Green: {color_data.green_percent:.2f}%")
        
        total_coverage = color_data.red_percent + color_data.yellow_percent + color_data.green_percent
        self.logger.info(f"  Total Coverage: {total_coverage:.2f}%")
        
        # Check for potential issues
        if total_coverage > 100:
            self.logger.warning(f"⚠️  Total coverage exceeds 100% - possible color overlap!")
        elif total_coverage < 50:
            self.logger.warning(f"⚠️  Low total coverage - check HSV thresholds or lighting!")
        
        # Determine dominant color
        colors = {'Red': color_data.red_percent, 'Yellow': color_data.yellow_percent, 'Green': color_data.green_percent}
        dominant = max(colors, key=colors.get)
        self.logger.info(f"  Dominant Color: {dominant} ({colors[dominant]:.1f}%)")
    
    def validate_color_ranges(self) -> bool:
        """Validate that color ranges match expected format"""
        try:
            # Check RED (should have 4 arrays)
            if len(self.color_ranges[COLOR_RED]) != 4:
                self.logger.error(f"RED color should have 4 range arrays, got {len(self.color_ranges[COLOR_RED])}")
                return False
            
            # Check YELLOW and GREEN (should have 2 arrays each)
            for color in [COLOR_YELLOW, COLOR_GREEN]:
                if len(self.color_ranges[color]) != 2:
                    self.logger.error(f"{color} should have 2 range arrays, got {len(self.color_ranges[color])}")
                    return False
            
            # Validate array contents
            for color_name, ranges in self.color_ranges.items():
                for i, range_array in enumerate(ranges):
                    if not isinstance(range_array, np.ndarray):
                        self.logger.error(f"{color_name}[{i}] is not a numpy array")
                        return False
                    if len(range_array) != 3:
                        self.logger.error(f"{color_name}[{i}] should have 3 values (H,S,V), got {len(range_array)}")
                        return False
            
            self.logger.info("✅ Color range validation passed")
            return True
            
        except Exception as e:
            self.logger.error(f"Color range validation failed: {e}")
            return False
    
    def get_color_ranges_info(self) -> Dict:
        """Get information about current color ranges for debugging"""
        info = {}
        
        # RED ranges
        info['red_primary'] = f"H: {self.color_ranges[COLOR_RED][0][0]}-{self.color_ranges[COLOR_RED][1][0]}, S: {self.color_ranges[COLOR_RED][0][1]}+, V: {self.color_ranges[COLOR_RED][0][2]}+"
        info['red_secondary'] = f"H: {self.color_ranges[COLOR_RED][2][0]}-{self.color_ranges[COLOR_RED][3][0]}, S: {self.color_ranges[COLOR_RED][2][1]}+, V: {self.color_ranges[COLOR_RED][2][2]}+"
        
        # YELLOW range
        info['yellow'] = f"H: {self.color_ranges[COLOR_YELLOW][0][0]}-{self.color_ranges[COLOR_YELLOW][1][0]}, S: {self.color_ranges[COLOR_YELLOW][0][1]}+, V: {self.color_ranges[COLOR_YELLOW][0][2]}+"
        
        # GREEN range
        info['green'] = f"H: {self.color_ranges[COLOR_GREEN][0][0]}-{self.color_ranges[COLOR_GREEN][1][0]}, S: {self.color_ranges[COLOR_GREEN][0][1]}+, V: {self.color_ranges[COLOR_GREEN][0][2]}+"
        
        return info
    
    def test_with_sample_colors(self):
        """Test color detection with known RGB values"""
        test_colors = {
            'Pure Red': [255, 0, 0],
            'Pure Green': [0, 255, 0], 
            'Pure Yellow': [255, 255, 0],
            'Apple Red': [220, 50, 50],
            'Dark Red': [139, 0, 0],
            'Lime Green': [50, 205, 50],
            'Orange': [255, 165, 0],
            'Dark Green': [0, 100, 0]
        }
        
        print("\n🧪 Testing with sample colors:")
        print("=" * 50)
        
        for color_name, rgb_color in test_colors.items():
            # Create test image
            test_image = np.full((50, 50, 3), rgb_color, dtype=np.uint8)
            mask = np.ones((50, 50), dtype=bool)
            
            # Analyze
            result = self.process_fruit_image(test_image, mask)
            
            print(f"{color_name:12} RGB{rgb_color}: R:{result.red_percent:5.1f}% Y:{result.yellow_percent:5.1f}% G:{result.green_percent:5.1f}%")
        
        print("=" * 50)