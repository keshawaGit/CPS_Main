"""
Data structures for detection results and analysis data
"""
from dataclasses import dataclass
from typing import Optional, Dict, Any, List, Tuple
import numpy as np

@dataclass
class ThermalStats:
    """Thermal analysis statistics for a fruit region"""
    min: float
    max: float
    mean: float
    std: float
    count: int

@dataclass
class FSTData:
    """Fruit Surface Temperature analysis data"""
    fst: Optional[float]
    min_temp: Optional[float]
    max_temp: Optional[float]

@dataclass
class ColorData:
    """Color quantification results"""
    red_percent: float
    yellow_percent: float
    green_percent: float

@dataclass
class FruitDetection:
    """Individual fruit detection with all analysis data"""
    bbox: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    thermal_bbox: Tuple[int, int, int, int]
    confidence: float
    class_id: int
    class_name: str
    thermal_stats: ThermalStats
    segmentation_mask: Optional[np.ndarray]
    fst_data: Optional[FSTData]
    color_data: Optional[ColorData]

@dataclass
class AnalysisResults:
    """Complete analysis results for a frame"""
    frame_id: int
    detections: List[FruitDetection]
    apple_count: int
    grape_count: int
    inference_time: float
    total_raw_detections: int
    fruit_mask: np.ndarray
    cpu_usage: float
    memory_usage: float
    temperature: float

@dataclass
class SystemStatus:
    """System performance monitoring data"""
    cpu_usage: float
    memory_usage: float
    temperature: float
    
    def is_overloaded(self, cpu_threshold: float = 85, 
                     memory_threshold: float = 85, 
                     temp_threshold: float = 70) -> bool:
        """Check if system is overloaded"""
        return (self.cpu_usage > cpu_threshold or 
                self.memory_usage > memory_threshold or 
                self.temperature > temp_threshold)

@dataclass
class FrameData:
    """Data container for processing frames"""
    rgb_frame: np.ndarray
    thermal_frame: np.ndarray
    frame_id: int