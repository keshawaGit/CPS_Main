"""
Color quantification utilities for fruit analysis
"""
import cv2
import numpy as np
import logging
from typing import Optional, Tuple
from models.detection_result import ColorData
from config.constants import COLOR_RANGES, COLOR_RED, COLOR_YELLOW, COLOR_GREEN

class ColorQuantifier:
    """Quantify color distribution in fruit regions"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        self.color_ranges = COLOR_RANGES
    
    def process_fruit_image(self, rgb_image: np.ndarray, 
                           mask: np.ndarray) -> Optional[ColorData]:
        """
        Process fruit image to quantify color distribution
        
        Args:
            rgb_image: RGB image data
            mask: Binary mask for the fruit region
            
        Returns:
            ColorData object with color percentages, or None if processing fails
        """
        try:
            binary_mask = self._resize_mask_if_needed(mask, rgb_image.shape[:2])
            color_distribution = self._quantify_colors(rgb_image, binary_mask)
            return color_distribution
        except Exception as e:
            if self.logger:
                self.logger.error(f"Failed to process fruit colors: {e}")
            return None
    
    def _resize_mask_if_needed(self, mask: np.ndarray, 
                              target_shape: Tuple[int, int]) -> np.ndarray:
        """
        Resize mask to match target shape if needed
        
        Args:
            mask: Input binary mask
            target_shape: Target shape (height, width)
            
        Returns:
            Resized binary mask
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
    
    def _quantify_colors(self, rgb_image: np.ndarray, 
                        binary_mask: np.ndarray) -> ColorData:
        """
        Quantify color distribution within the masked region
        
        Args:
            rgb_image: RGB image data
            binary_mask: Binary mask for the region of interest
            
        Returns:
            ColorData object with color percentages
        """
        total_fruit_pixels = np.sum(binary_mask)
        if total_fruit_pixels == 0:
            return ColorData(0, 0, 0)
        
        # Convert to HSV for better color separation
        hsv_image = cv2.cvtColor(rgb_image, cv2.COLOR_RGB2HSV)
        color_pixels = {COLOR_RED: 0, COLOR_YELLOW: 0, COLOR_GREEN: 0}
        
        # Handle red color (wraps around HSV hue circle)
        red_ranges = self.color_ranges[COLOR_RED]
        lower_red_range = red_ranges[0]
        upper_red_range = red_ranges[1]
        lower_red_wrap = red_ranges[2] 
        upper_red_wrap = red_ranges[3]

        mask_red_primary = cv2.inRange(hsv_image, lower_red_range, upper_red_range)
        mask_red_secondary = cv2.inRange(hsv_image, lower_red_wrap, upper_red_wrap)
        mask_red_combined = cv2.bitwise_or(mask_red_primary, mask_red_secondary)
        mask_red_combined = cv2.bitwise_and(
            mask_red_combined, 
            binary_mask.astype(np.uint8) * 255
        )
        color_pixels[COLOR_RED] = np.sum(mask_red_combined > 0)
        
        # Handle yellow and green colors
        for color in [COLOR_YELLOW, COLOR_GREEN]:
            lower = self.color_ranges[color][0]
            upper = self.color_ranges[color][1]
            color_mask = cv2.inRange(hsv_image, lower, upper)
            color_mask = cv2.bitwise_and(
                color_mask, 
                binary_mask.astype(np.uint8) * 255
            )
            color_pixels[color] = np.sum(color_mask > 0)
        
        # Calculate percentages
        red_percent = (color_pixels[COLOR_RED] / total_fruit_pixels) * 100
        yellow_percent = (color_pixels[COLOR_YELLOW] / total_fruit_pixels) * 100
        green_percent = (color_pixels[COLOR_GREEN] / total_fruit_pixels) * 100
        
        return ColorData(
            red_percent=round(red_percent, 2),
            yellow_percent=round(yellow_percent, 2),
            green_percent=round(green_percent, 2)
        )