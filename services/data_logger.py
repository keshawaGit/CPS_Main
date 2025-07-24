"""
Data logging service for fruit detection analysis
Saves images and CSV data for each detected fruit
"""
import os
import csv
import cv2
import numpy as np
from datetime import datetime
from typing import List, Optional, Dict, Any
import logging
from pathlib import Path

from models.detection_result import FruitDetection
from config.settings import EXPORTS_DIR
from services.lora_queue_worker import enqueue_detection


class DataLogger:
    """Log fruit detection data including images and analysis results"""
    
    def __init__(self, base_data_dir: str = None, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        
        # Setup data directories
        self.base_data_dir = base_data_dir or os.path.join(EXPORTS_DIR, "fruit_data")
        self.images_dir = os.path.join(self.base_data_dir, "images")
        self.csv_file = os.path.join(self.base_data_dir, "fruit_analysis_log.csv")
        
        # Create directories
        self._setup_directories()
        
        # Initialize CSV file with headers
        self._initialize_csv()
        
        # Image counter for unique IDs
        self.image_counter = self._get_next_image_counter()
        
        self.logger.info(f"✓ DataLogger initialized - saving to: {self.base_data_dir}")
    
    def _setup_directories(self) -> None:
        """Create necessary directories"""
        try:
            os.makedirs(self.images_dir, exist_ok=True)
            os.makedirs(os.path.dirname(self.csv_file), exist_ok=True)
            self.logger.info(f"✓ Data directories created: {self.base_data_dir}")
        except Exception as e:
            self.logger.error(f"Failed to create data directories: {e}")
            raise
    
    def _initialize_csv(self) -> None:
        """Initialize CSV file with headers if it doesn't exist"""
        if not os.path.exists(self.csv_file):
            try:
                with open(self.csv_file, 'w', newline='', encoding='utf-8') as file:
                    writer = csv.writer(file)
                    headers = [
                        'DateTime',
                        'ImageID',
                        'FruitType',
                        'Confidence',
                        'ThermalMin_C',
                        'ThermalAvg_C', 
                        'ThermalMax_C',
                        'ThermalStd_C',
                        'FST_C',
                        'RedPercent',
                        'YellowPercent',
                        'GreenPercent',
                        'DominantColor',
                        'BoundingBox_X1',
                        'BoundingBox_Y1',
                        'BoundingBox_X2',
                        'BoundingBox_Y2',
                        'RGB_OriginalPath',
                        'Thermal_RawPath',
                        'Thermal_VizPath',
                        'FrameSize_WxH',
                        'Notes'
                    ]
                    writer.writerow(headers)
                self.logger.info(f"✓ CSV file initialized: {self.csv_file}")
            except Exception as e:
                self.logger.error(f"Failed to initialize CSV file: {e}")
                raise
    
    def _get_next_image_counter(self) -> int:
        """Get the next image counter by checking existing files"""
        try:
            if not os.path.exists(self.images_dir):
                return 1
            
            # Find highest existing image number
            max_num = 0
            for filename in os.listdir(self.images_dir):
                if filename.startswith('IMG_') and '_' in filename:
                    try:
                        num_part = filename.split('_')[1]
                        if num_part.isdigit():
                            max_num = max(max_num, int(num_part))
                    except (IndexError, ValueError):
                        continue
            
            return max_num + 1
        except Exception as e:
            self.logger.warning(f"Could not determine next image counter: {e}")
            return 1
    
    def log_fruit_detection(self, 
                           rgb_frame: np.ndarray,
                           thermal_frame: np.ndarray,
                           detections: List[FruitDetection],
                           timestamp: datetime = None) -> List[str]:
        """
        Log fruit detection data including images and CSV entry
        
        Args:
            rgb_frame: Original RGB frame
            thermal_frame: Thermal frame data
            detections: List of fruit detections
            timestamp: Detection timestamp (uses current time if None)
            
        Returns:
            List of image IDs that were saved
        """
        if not detections:
            return []
        
        saved_image_ids = []
        timestamp = timestamp or datetime.now()
        
        try:
            # Add frame size information
            frame_height, frame_width = rgb_frame.shape[:2]
            
            for detection in detections:
                image_id = self._generate_image_id(timestamp)
                
                # Save images
                image_paths = self._save_detection_images(
                    rgb_frame, thermal_frame, detection, image_id, timestamp
                )
                
                # Add frame size to image_paths for CSV logging
                image_paths['frame_width'] = frame_width
                image_paths['frame_height'] = frame_height
                
                # Log to CSV
                self._log_to_csv(detection, image_id, timestamp, image_paths)
                
                saved_image_ids.append(image_id)
                enqueue_detection(detection, image_id)

            self.logger.info(f"✓ Logged {len(detections)} fruit detections")
            return saved_image_ids
            
        except Exception as e:
            self.logger.error(f"Failed to log fruit detection: {e}")
            return saved_image_ids
    
    def _generate_image_id(self, timestamp: datetime) -> str:
        """Generate unique image ID"""
        date_str = timestamp.strftime("%Y%m%d")
        time_str = timestamp.strftime("%H%M%S")
        image_id = f"IMG_{self.image_counter:06d}_{date_str}_{time_str}"
        self.image_counter += 1
        return image_id
    
    def _save_detection_images(self, 
                              rgb_frame: np.ndarray,
                              thermal_frame: np.ndarray, 
                              detection: FruitDetection,
                              image_id: str,
                              timestamp: datetime) -> Dict[str, str]:
        """Save original full frames without cropping or processing"""
        image_paths = {}
        
        try:
            # Save ORIGINAL RGB frame (full frame, no cropping, no processing)
            rgb_filename = f"{image_id}_rgb_original.jpg"
            rgb_path = os.path.join(self.images_dir, rgb_filename)
            # Convert RGB to BGR for OpenCV saving
            cv2.imwrite(rgb_path, cv2.cvtColor(rgb_frame, cv2.COLOR_RGB2BGR))
            image_paths['rgb_original'] = rgb_path
            
            # Save ORIGINAL thermal data as numpy array (raw data)
            thermal_raw_filename = f"{image_id}_thermal_original.npy"
            thermal_raw_path = os.path.join(self.images_dir, thermal_raw_filename)
            np.save(thermal_raw_path, thermal_frame)
            image_paths['thermal_raw'] = thermal_raw_path
            
            # Save thermal as image for quick viewing (full frame, original colors)
            thermal_viz_filename = f"{image_id}_thermal_viz.jpg"
            thermal_viz_path = os.path.join(self.images_dir, thermal_viz_filename)
            thermal_viz = self._create_thermal_visualization(thermal_frame)
            cv2.imwrite(thermal_viz_path, thermal_viz)
            image_paths['thermal_viz'] = thermal_viz_path
            
            self.logger.debug(f"✓ Saved original frames for {image_id}")
            return image_paths
            
        except Exception as e:
            self.logger.error(f"Failed to save detection images: {e}")
            return image_paths
    
    def _create_thermal_visualization(self, thermal_frame: np.ndarray) -> np.ndarray:
        """Create thermal visualization from full thermal frame"""
        try:
            # Handle NaN values
            thermal_clean = thermal_frame.copy()
            mask = np.isnan(thermal_clean)
            if np.any(mask):
                thermal_clean[mask] = np.nanmean(thermal_clean)
            
            # Normalize for visualization (full frame)
            thermal_norm = cv2.normalize(thermal_clean, None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
            
            # Apply colormap for better visualization
            thermal_colored = cv2.applyColorMap(thermal_norm, cv2.COLORMAP_MAGMA)
            
            return thermal_colored
            
        except Exception as e:
            self.logger.error(f"Failed to create thermal visualization: {e}")
            # Return a black image as fallback
            return np.zeros((thermal_frame.shape[0], thermal_frame.shape[1], 3), dtype=np.uint8)
    
    def _create_annotated_rgb(self, rgb_region: np.ndarray, detection: FruitDetection) -> np.ndarray:
        """Create annotated RGB image with analysis data"""
        try:
            annotated = rgb_region.copy()
            font = cv2.FONT_HERSHEY_SIMPLEX
            
            # Add fruit type and confidence
            text_y = 25
            cv2.putText(annotated, f"{detection.class_name.upper()}", 
                       (10, text_y), font, 0.7, (255, 255, 255), 2)
            
            text_y += 25
            cv2.putText(annotated, f"Conf: {detection.confidence:.3f}", 
                       (10, text_y), font, 0.5, (255, 255, 255), 1)
            
            # Add thermal stats
            if detection.thermal_stats:
                text_y += 20
                cv2.putText(annotated, f"Thermal: {detection.thermal_stats.min:.1f}-{detection.thermal_stats.max:.1f}°C", 
                           (10, text_y), font, 0.4, (0, 255, 255), 1)
            
            # Add FST
            if detection.fst_data and detection.fst_data.fst is not None:
                text_y += 15
                cv2.putText(annotated, f"FST: {detection.fst_data.fst:.1f}°C", 
                           (10, text_y), font, 0.4, (0, 255, 255), 1)
            
            # Add color data
            if detection.color_data:
                text_y += 15
                color_text = f"R:{detection.color_data.red_percent:.0f}% Y:{detection.color_data.yellow_percent:.0f}% G:{detection.color_data.green_percent:.0f}%"
                cv2.putText(annotated, color_text, (10, text_y), font, 0.4, (200, 200, 200), 1)
            
            return annotated
            
        except Exception as e:
            self.logger.error(f"Failed to create annotated image: {e}")
            return rgb_region
    
    def _log_to_csv(self, 
                    detection: FruitDetection,
                    image_id: str,
                    timestamp: datetime,
                    image_paths: Dict[str, str]) -> None:
        """Log detection data to CSV file"""
        try:
            # Prepare data row
            row_data = [
                timestamp.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],  # DateTime with milliseconds
                image_id,
                detection.class_name,
                f"{detection.confidence:.6f}",
                f"{detection.thermal_stats.min:.3f}" if detection.thermal_stats else "",
                f"{detection.thermal_stats.mean:.3f}" if detection.thermal_stats else "",
                f"{detection.thermal_stats.max:.3f}" if detection.thermal_stats else "",
                f"{detection.thermal_stats.std:.3f}" if detection.thermal_stats else "",
                f"{detection.fst_data.fst:.3f}" if detection.fst_data and detection.fst_data.fst is not None else "",
                f"{detection.color_data.red_percent:.2f}" if detection.color_data else "",
                f"{detection.color_data.yellow_percent:.2f}" if detection.color_data else "",
                f"{detection.color_data.green_percent:.2f}" if detection.color_data else "",
                self._get_dominant_color(detection.color_data) if detection.color_data else "",
                f"{detection.bbox[0]:.2f}",
                f"{detection.bbox[1]:.2f}",
                f"{detection.bbox[2]:.2f}",
                f"{detection.bbox[3]:.2f}",
                image_paths.get('rgb_original', ''),
                image_paths.get('thermal_raw', ''),
                image_paths.get('thermal_viz', ''),
                f"{image_paths.get('frame_width', 'Unknown')}x{image_paths.get('frame_height', 'Unknown')}",
                f"Original full frames saved - no cropping applied"
            ]
            
            # Write to CSV
            with open(self.csv_file, 'a', newline='', encoding='utf-8') as file:
                writer = csv.writer(file)
                writer.writerow(row_data)
                
        except Exception as e:
            self.logger.error(f"Failed to log to CSV: {e}")
    
    def _get_dominant_color(self, color_data) -> str:
        """Get dominant color name"""
        if not color_data:
            return ""
        
        colors = {
            'Red': color_data.red_percent,
            'Yellow': color_data.yellow_percent,
            'Green': color_data.green_percent
        }
        return max(colors, key=colors.get)
    
    def get_log_statistics(self) -> Dict[str, Any]:
        """Get statistics about logged data"""
        try:
            if not os.path.exists(self.csv_file):
                return {"total_records": 0, "fruit_types": {}, "date_range": None}
            
            stats = {
                "total_records": 0,
                "fruit_types": {},
                "date_range": {"earliest": None, "latest": None},
                "temperature_stats": {"min": None, "max": None, "avg": None},
                "csv_file_size": os.path.getsize(self.csv_file)
            }
            
            temperatures = []
            
            with open(self.csv_file, 'r', encoding='utf-8') as file:
                reader = csv.DictReader(file)
                
                for row in reader:
                    stats["total_records"] += 1
                    
                    # Count fruit types
                    fruit_type = row.get('FruitType', 'Unknown')
                    stats["fruit_types"][fruit_type] = stats["fruit_types"].get(fruit_type, 0) + 1
                    
                    # Track date range
                    datetime_str = row.get('DateTime', '')
                    if datetime_str:
                        try:
                            dt = datetime.strptime(datetime_str, "%Y-%m-%d %H:%M:%S.%f")
                            if stats["date_range"]["earliest"] is None or dt < stats["date_range"]["earliest"]:
                                stats["date_range"]["earliest"] = dt
                            if stats["date_range"]["latest"] is None or dt > stats["date_range"]["latest"]:
                                stats["date_range"]["latest"] = dt
                        except ValueError:
                            pass
                    
                    # Collect temperature data
                    try:
                        temp_avg = float(row.get('ThermalAvg_C', ''))
                        if temp_avg:
                            temperatures.append(temp_avg)
                    except (ValueError, TypeError):
                        pass
            
            # Calculate temperature statistics
            if temperatures:
                stats["temperature_stats"] = {
                    "min": min(temperatures),
                    "max": max(temperatures),
                    "avg": sum(temperatures) / len(temperatures)
                }
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Failed to get log statistics: {e}")
            return {"error": str(e)}
    
    def cleanup_old_data(self, days_to_keep: int = 30) -> Dict[str, int]:
        """Clean up old data files"""
        try:
            from datetime import timedelta
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)
            
            cleaned_files = {"images": 0, "csv_rows": 0}
            
            # Clean old images
            if os.path.exists(self.images_dir):
                for filename in os.listdir(self.images_dir):
                    filepath = os.path.join(self.images_dir, filename)
                    if os.path.isfile(filepath):
                        file_time = datetime.fromtimestamp(os.path.getctime(filepath))
                        if file_time < cutoff_date:
                            os.remove(filepath)
                            cleaned_files["images"] += 1
            
            self.logger.info(f"✓ Cleaned {cleaned_files['images']} old files")
            return cleaned_files
            
        except Exception as e:
            self.logger.error(f"Failed to cleanup old data: {e}")
            return {"error": str(e)}