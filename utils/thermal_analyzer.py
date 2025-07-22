"""
Thermal analysis and FST estimation utilities
"""
import cv2
import numpy as np
import logging
from typing import Optional, Tuple
from models.detection_result import ThermalStats, FSTData
from config.constants import FST_HOTTEST_PIXELS_RATIO

class ThermalAnalyzer:
    """Analyze thermal data and extract temperature statistics"""
    
    @staticmethod
    def extract_fruit_temperature(thermal_frame: np.ndarray, 
                                bbox: Tuple[int, int, int, int], 
                                margin: int = 5) -> ThermalStats:
        """
        Extract temperature statistics from a bounding box region
        
        Args:
            thermal_frame: Thermal image data
            bbox: Bounding box (x1, y1, x2, y2)
            margin: Additional margin around bbox
            
        Returns:
            ThermalStats object with temperature statistics
        """
        x1, y1, x2, y2 = bbox
        
        # Add margin and clamp to frame bounds
        x1 = max(0, x1 - margin)
        y1 = max(0, y1 - margin)
        x2 = min(thermal_frame.shape[1], x2 + margin)
        y2 = min(thermal_frame.shape[0], y2 + margin)
        
        # Extract region of interest
        roi = thermal_frame[y1:y2, x1:x2]
        
        # Filter out NaN values
        valid_temps = roi[~np.isnan(roi)]
        
        if len(valid_temps) == 0:
            return ThermalStats(0, 0, 0, 0, 0)
        
        return ThermalStats(
            min=float(valid_temps.min()),
            max=float(valid_temps.max()),
            mean=float(valid_temps.mean()),
            std=float(valid_temps.std()),
            count=len(valid_temps)
        )
    
    @staticmethod
    def extract_fruit_temperature_with_mask(thermal_frame: np.ndarray,
                                          bbox: Tuple[int, int, int, int],
                                          segmentation_mask: np.ndarray,
                                          scale_x: float,
                                          scale_y: float) -> ThermalStats:
        """
        Extract temperature using segmentation mask for precise fruit regions
        
        Args:
            thermal_frame: Thermal image data
            bbox: Bounding box in thermal coordinates
            segmentation_mask: Segmentation mask from YOLO
            scale_x: X-axis scaling factor
            scale_y: Y-axis scaling factor
            
        Returns:
            ThermalStats object with precise temperature statistics
        """
        x1, y1, x2, y2 = bbox
        
        # Clamp to thermal frame bounds
        x1 = max(0, x1)
        y1 = max(0, y1)
        x2 = min(thermal_frame.shape[1], x2)
        y2 = min(thermal_frame.shape[0], y2)
        
        # Resize segmentation mask to thermal frame size
        if segmentation_mask is not None:
            thermal_mask = cv2.resize(
                segmentation_mask.astype(np.float32), 
                (thermal_frame.shape[1], thermal_frame.shape[0]), 
                interpolation=cv2.INTER_NEAREST
            )
            
            thermal_mask = (thermal_mask > 0.5).astype(np.uint8)
            masked_thermal = thermal_frame * thermal_mask
            fruit_pixels = masked_thermal[thermal_mask > 0]
            valid_temps = fruit_pixels[~np.isnan(fruit_pixels)]
            
            if len(valid_temps) > 0:
                return ThermalStats(
                    min=float(valid_temps.min()),
                    max=float(valid_temps.max()),
                    mean=float(valid_temps.mean()),
                    std=float(valid_temps.std()),
                    count=len(valid_temps)
                )
        
        # Fallback to bounding box method
        return ThermalAnalyzer.extract_fruit_temperature(thermal_frame, bbox)
    
    @staticmethod
    def create_fruit_mask(frame_shape: Tuple[int, int, int], 
                         detections: list) -> np.ndarray:
        """
        Create a precise mask using segmentation data from detections
        
        Args:
            frame_shape: Shape of the target frame
            detections: List of detection objects
            
        Returns:
            Combined binary mask of all detected fruits
        """
        mask = np.zeros(frame_shape[:2], dtype=np.uint8)
        
        for detection in detections:
            if hasattr(detection, 'segmentation_mask') and detection.segmentation_mask is not None:
                seg_mask = detection.segmentation_mask
                
                if seg_mask.shape != frame_shape[:2]:
                    seg_mask = cv2.resize(
                        seg_mask.astype(np.uint8), 
                        (frame_shape[1], frame_shape[0]), 
                        interpolation=cv2.INTER_NEAREST
                    )
                
                mask = np.maximum(mask, (seg_mask * 255).astype(np.uint8))
            else:
                # Fallback to rectangular mask
                x1, y1, x2, y2 = detection.bbox
                x1 = max(0, x1)
                y1 = max(0, y1)
                x2 = min(frame_shape[1], x2)
                y2 = min(frame_shape[0], y2)
                
                mask[y1:y2, x1:x2] = 255
        
        return mask

class FSTEstimator:
    """Fruit Surface Temperature estimation using thermal data"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
    
    @classmethod
    def align_with_thermal(cls, img_mask: np.ndarray, 
                          thermal_img_shape: Tuple[int, int]) -> np.ndarray:
        """
        Align segmentation mask with thermal image
        
        Args:
            img_mask: Input segmentation mask
            thermal_img_shape: Target thermal image shape
            
        Returns:
            Aligned mask
        """
        thermal_img_offset = np.float32([[1, 0, 0], [0, 1, 0]])
        img_translation = cv2.warpAffine(
            img_mask,
            thermal_img_offset,
            (thermal_img_shape[1], thermal_img_shape[0])
        )
        return img_translation
    
    def calculate_mean_hottest_pixels(self, image_matrix: np.ndarray) -> Optional[float]:
        """
        Calculate mean of the hottest 20% non-zero pixels
        
        Args:
            image_matrix: Thermal image data
            
        Returns:
            Mean temperature of hottest pixels, or None if no valid pixels
        """
        nonzero_pixels = image_matrix[image_matrix > 0]
        if nonzero_pixels.size == 0:
            return None
            
        hottest_count = int(FST_HOTTEST_PIXELS_RATIO * nonzero_pixels.size)
        hottest_pixels = np.sort(nonzero_pixels)[::-1][:hottest_count]
        return np.mean(hottest_pixels)
    
    def get_min_max_temperatures(self, image_matrix: np.ndarray) -> Tuple[Optional[float], Optional[float]]:
        """
        Get minimum and maximum temperatures from thermal data
        
        Args:
            image_matrix: Thermal image data
            
        Returns:
            Tuple of (min_temp, max_temp) or (None, None) if no valid pixels
        """
        nonzero_pixels = image_matrix[image_matrix > 0]
        if nonzero_pixels.size == 0:
            return None, None
        return float(np.min(nonzero_pixels)), float(np.max(nonzero_pixels))
    
    def estimate_fst(self, background_mask: np.ndarray, 
                    thermal_image: np.ndarray) -> FSTData:
        """
        Estimate FST by combining thermal data and segmentation masks
        
        Args:
            background_mask: Segmentation mask for the fruit
            thermal_image: Thermal image data
            
        Returns:
            FSTData object with FST estimation results
        """
        aligned_mask = self.align_with_thermal(background_mask, thermal_image.shape)
        segmented_thermal = np.multiply(thermal_image, aligned_mask)
        
        fst_value = self.calculate_mean_hottest_pixels(segmented_thermal)
        min_temp, max_temp = self.get_min_max_temperatures(segmented_thermal)
        
        if self.logger:
            self.logger.info(f"FST: {fst_value}, Range: {min_temp}-{max_temp}")
        
        return FSTData(
            fst=fst_value,
            min_temp=min_temp,
            max_temp=max_temp
        )