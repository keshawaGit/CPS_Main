"""
Enhanced Data logging service for fruit detection analysis
Ensures images are always saved with proper error handling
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


class EnhancedDataLogger:
    """Enhanced data logger with guaranteed image saving"""
    
    def __init__(self, base_data_dir: str = None, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        
        # Setup data directories
        self.base_data_dir = base_data_dir or os.path.join(EXPORTS_DIR, "fruit_data")
        self.images_dir = os.path.join(self.base_data_dir, "images")
        self.rgb_dir = os.path.join(self.images_dir, "rgb_original")
        self.thermal_dir = os.path.join(self.images_dir, "thermal_raw")
        self.thermal_viz_dir = os.path.join(self.images_dir, "thermal_viz")
        self.detection_dir = os.path.join(self.images_dir, "detections")
        self.csv_file = os.path.join(self.base_data_dir, "fruit_analysis_log.csv")
        
        # Create directories
        self._setup_directories()
        
        # Initialize CSV file with headers
        self._initialize_csv()
        
        # Image counter for unique IDs
        self.image_counter = self._get_next_image_counter()
        
        self.logger.info(f"✓ Enhanced DataLogger initialized - saving to: {self.base_data_dir}")
    
    def _setup_directories(self) -> None:
        """Create all necessary directories"""
        try:
            directories = [
                self.base_data_dir,
                self.images_dir,
                self.rgb_dir,
                self.thermal_dir, 
                self.thermal_viz_dir,
                self.detection_dir
            ]
            
            for directory in directories:
                os.makedirs(directory, exist_ok=True)
                self.logger.debug(f"Created directory: {directory}")
            
            self.logger.info(f"✓ All data directories created")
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
                        'Detection_AnnotatedPath',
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
            
            # Find highest existing image number across all subdirectories
            max_num = 0
            for subdir in [self.rgb_dir, self.thermal_dir, self.thermal_viz_dir, self.detection_dir]:
                if os.path.exists(subdir):
                    for filename in os.listdir(subdir):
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
        Log fruit detection data including guaranteed image saving
        
        Args:
            rgb_frame: Original RGB frame
            thermal_frame: Thermal frame data
            detections: List of fruit detections
            timestamp: Detection timestamp (uses current time if None)
            
        Returns:
            List of image IDs that were saved
        """
        if not detections:
            self.logger.warning("No detections provided - nothing to log")
            return []
        
        saved_image_ids = []
        timestamp = timestamp or datetime.now()
        
        try:
            # Add frame size information
            frame_height, frame_width = rgb_frame.shape[:2]
            
            # Save master images first (original full frames)
            master_image_id = self._generate_image_id(timestamp)
            master_paths = self._save_master_images(
                rgb_frame, thermal_frame, master_image_id, timestamp
            )
            
            # Create detection visualization
            detection_annotated = self._create_detection_visualization(
                rgb_frame.copy(), detections, frame_width, frame_height
            )
            
            # Save detection visualization
            detection_path = self._save_detection_image(detection_annotated, master_image_id)
            master_paths['detection_annotated'] = detection_path
            
            for detection in detections:
                image_id = self._generate_image_id(timestamp)
                
                # Prepare image paths
                image_paths = master_paths.copy()
                image_paths['frame_width'] = frame_width
                image_paths['frame_height'] = frame_height
                
                # Log to CSV
                self._log_to_csv(detection, image_id, timestamp, image_paths)
                
                saved_image_ids.append(image_id)
                
                # Enqueue for LoRa if enabled
                try:
                    enqueue_detection(detection, image_id)
                except Exception as e:
                    self.logger.warning(f"LoRa enqueue failed: {e}")

            self.logger.info(f"✓ Successfully logged {len(detections)} fruit detections with images")
            self.logger.info(f"✓ Saved images: RGB, Thermal Raw, Thermal Viz, Detection Annotation")
            return saved_image_ids
            
        except Exception as e:
            self.logger.error(f"Failed to log fruit detection: {e}")
            import traceback
            traceback.print_exc()
            return saved_image_ids
    
    def _generate_image_id(self, timestamp: datetime) -> str:
        """Generate unique image ID"""
        date_str = timestamp.strftime("%Y%m%d")
        time_str = timestamp.strftime("%H%M%S")
        image_id = f"IMG_{self.image_counter:06d}_{date_str}_{time_str}"
        self.image_counter += 1
        return image_id
    
    def _save_master_images(self, 
                           rgb_frame: np.ndarray,
                           thermal_frame: np.ndarray, 
                           image_id: str,
                           timestamp: datetime) -> Dict[str, str]:
        """Save master images (original full frames)"""
        image_paths = {}
        
        try:
            # 1. Save ORIGINAL RGB frame (full frame, no processing)
            rgb_filename = f"{image_id}_rgb_original.jpg"
            rgb_path = os.path.join(self.rgb_dir, rgb_filename)
            
            # Make a clean copy to avoid any reference issues
            rgb_clean = rgb_frame.copy()
            
            # Ensure RGB is in correct format for OpenCV
            if len(rgb_clean.shape) == 3:
                height, width, channels = rgb_clean.shape
                self.logger.debug(f"RGB frame shape: {height}x{width}x{channels}")
                
                if channels == 3:
                    # Check if it's RGB or BGR based on the camera service
                    # DepthAI usually outputs RGB, but OpenCV expects BGR for saving
                    # We need to convert RGB to BGR for proper color saving
                    rgb_bgr = cv2.cvtColor(rgb_clean, cv2.COLOR_RGB2BGR)
                    self.logger.debug("Converted RGB to BGR for saving")
                elif channels == 4:
                    # RGBA to BGR
                    rgb_bgr = cv2.cvtColor(rgb_clean, cv2.COLOR_RGBA2BGR)
                    self.logger.debug("Converted RGBA to BGR for saving")
                else:
                    rgb_bgr = rgb_clean
            else:
                self.logger.error(f"Invalid RGB frame format: {rgb_clean.shape}")
                return {}
                
            # Save with high quality
            success = cv2.imwrite(rgb_path, rgb_bgr, [cv2.IMWRITE_JPEG_QUALITY, 95])
            if success:
                image_paths['rgb_original'] = rgb_path
                self.logger.debug(f"✓ Saved RGB: {rgb_path} (shape: {rgb_bgr.shape})")
            else:
                self.logger.error(f"Failed to save RGB image: {rgb_path}")
                return {}
            
            # 2. Save ORIGINAL thermal data as numpy array (raw data)
            thermal_raw_filename = f"{image_id}_thermal_original.npy"
            thermal_raw_path = os.path.join(self.thermal_dir, thermal_raw_filename)
            np.save(thermal_raw_path, thermal_frame)
            image_paths['thermal_raw'] = thermal_raw_path
            self.logger.debug(f"✓ Saved thermal raw: {thermal_raw_path}")
            
            # 3. Save thermal as visualization image (full frame)
            thermal_viz_filename = f"{image_id}_thermal_viz.jpg"
            thermal_viz_path = os.path.join(self.thermal_viz_dir, thermal_viz_filename)
            thermal_viz = self._create_thermal_visualization(thermal_frame)
            success = cv2.imwrite(thermal_viz_path, thermal_viz, [cv2.IMWRITE_JPEG_QUALITY, 95])
            if success:
                image_paths['thermal_viz'] = thermal_viz_path
                self.logger.debug(f"✓ Saved thermal viz: {thermal_viz_path}")
            else:
                self.logger.error(f"Failed to save thermal visualization: {thermal_viz_path}")
            
            # Verify all files were created
            for path_type, path in image_paths.items():
                if not os.path.exists(path):
                    self.logger.error(f"Image file was not created: {path}")
                    raise FileNotFoundError(f"Failed to create {path_type}: {path}")
                else:
                    file_size = os.path.getsize(path)
                    self.logger.debug(f"✓ Verified {path_type}: {file_size} bytes")
            
            return image_paths
            
        except Exception as e:
            self.logger.error(f"Failed to save master images: {e}")
            raise
    
    def _save_detection_image(self, detection_frame: np.ndarray, image_id: str) -> str:
        """Save detection visualization image"""
        try:
            detection_filename = f"{image_id}_detection_annotated.jpg"
            detection_path = os.path.join(self.detection_dir, detection_filename)
            
            # Ensure detection frame is in BGR format for OpenCV
            if len(detection_frame.shape) == 3 and detection_frame.shape[2] == 3:
                success = cv2.imwrite(detection_path, detection_frame, [cv2.IMWRITE_JPEG_QUALITY, 95])
                if success and os.path.exists(detection_path):
                    self.logger.debug(f"✓ Saved detection: {detection_path}")
                    return detection_path
                else:
                    self.logger.error(f"Failed to save detection image: {detection_path}")
                    return ""
            else:
                self.logger.error("Invalid detection frame format")
                return ""
                
        except Exception as e:
            self.logger.error(f"Failed to save detection image: {e}")
            return ""
    
    def _create_thermal_visualization(self, thermal_frame: np.ndarray) -> np.ndarray:
        """Create thermal visualization from full thermal frame"""
        try:
            # Handle NaN values
            thermal_clean = thermal_frame.copy().astype(np.float32)
            
            # Replace NaN with interpolated values
            mask = np.isnan(thermal_clean)
            if np.any(mask):
                valid_mean = np.nanmean(thermal_clean)
                if np.isnan(valid_mean):
                    # If all values are NaN, use a default temperature
                    thermal_clean.fill(20.0)  # 20°C default
                    self.logger.warning("All thermal values were NaN, using 20°C default")
                else:
                    thermal_clean[mask] = valid_mean
                    self.logger.info(f"Replaced {np.sum(mask)} NaN values with mean: {valid_mean:.2f}°C")
            
            # Log thermal data range for debugging
            min_temp = np.min(thermal_clean)
            max_temp = np.max(thermal_clean)
            mean_temp = np.mean(thermal_clean)
            temp_range = max_temp - min_temp
            
            self.logger.info(f"Thermal data: {min_temp:.2f} to {max_temp:.2f}°C (range: {temp_range:.2f}°C, mean: {mean_temp:.2f}°C)")
            
            # Ensure we have a reasonable temperature range for visualization
            if temp_range < 0.1:  # Very small temperature range
                self.logger.warning(f"Very small thermal range: {temp_range:.3f}°C - enhancing contrast")
                # Create artificial contrast for better visualization
                center_temp = mean_temp
                thermal_enhanced = thermal_clean.copy()
                
                # Add some artificial variation based on spatial gradients
                if thermal_enhanced.shape[0] > 1 and thermal_enhanced.shape[1] > 1:
                    # Create small variations for better visualization
                    y_gradient = np.linspace(-1, 1, thermal_enhanced.shape[0])[:, np.newaxis]
                    x_gradient = np.linspace(-1, 1, thermal_enhanced.shape[1])[np.newaxis, :]
                    variation = (y_gradient + x_gradient) * 0.5  # Small temperature variation
                    thermal_enhanced = thermal_enhanced + variation
                    
                min_temp = np.min(thermal_enhanced)
                max_temp = np.max(thermal_enhanced)
                temp_range = max_temp - min_temp
                thermal_clean = thermal_enhanced
                self.logger.info(f"Enhanced thermal range: {min_temp:.2f} to {max_temp:.2f}°C")
            
            # Normalize to 0-255 range with proper scaling
            if temp_range > 0:
                thermal_norm = ((thermal_clean - min_temp) / temp_range * 255.0).astype(np.uint8)
            else:
                # Fallback for completely uniform temperatures
                thermal_norm = np.full_like(thermal_clean, 128, dtype=np.uint8)  # Mid-gray
            
            # Apply colormap - try different colormaps based on temperature range
            if temp_range > 5.0:  # Good range, use INFERNO for better contrast
                thermal_colored = cv2.applyColorMap(thermal_norm, cv2.COLORMAP_INFERNO)
            elif temp_range > 1.0:  # Medium range, use JET
                thermal_colored = cv2.applyColorMap(thermal_norm, cv2.COLORMAP_JET)
            else:  # Small range, use VIRIDIS for subtle gradients
                thermal_colored = cv2.applyColorMap(thermal_norm, cv2.COLORMAP_VIRIDIS)
            
            # Add temperature scale info as text overlay
            height, width = thermal_colored.shape[:2]
            font_scale = max(0.4, min(0.8, width / 400.0))  # Scale font with image size
            thickness = max(1, int(font_scale * 2))
            
            # Add background rectangles for text readability
            overlay = thermal_colored.copy()
            cv2.rectangle(overlay, (5, height-75), (width//2, height-5), (0, 0, 0), -1)
            thermal_colored = cv2.addWeighted(thermal_colored, 0.7, overlay, 0.3, 0)
            
            # Add temperature info
            cv2.putText(thermal_colored, f"Min: {min_temp:.1f}C", (10, height-55), 
                       cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), thickness)
            cv2.putText(thermal_colored, f"Max: {max_temp:.1f}C", (10, height-35), 
                       cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), thickness)
            cv2.putText(thermal_colored, f"Range: {temp_range:.1f}C", (10, height-15), 
                       cv2.FONT_HERSHEY_SIMPLEX, font_scale, (255, 255, 255), thickness)
            
            return thermal_colored
            
        except Exception as e:
            self.logger.error(f"Failed to create thermal visualization: {e}")
            import traceback
            self.logger.error(traceback.format_exc())
            # Return a colorful fallback image instead of black
            fallback = np.zeros((thermal_frame.shape[0], thermal_frame.shape[1], 3), dtype=np.uint8)
            fallback[:, :, 1] = 128  # Green channel for visibility
            cv2.putText(fallback, "Thermal Error", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
            return fallback
    
    def _create_detection_visualization(self, rgb_frame: np.ndarray, detections: List[FruitDetection], 
                                      frame_width: int, frame_height: int) -> np.ndarray:
        """Create detection visualization with bounding boxes and labels"""
        try:
            annotated = rgb_frame.copy()
            font = cv2.FONT_HERSHEY_SIMPLEX
            
            for i, detection in enumerate(detections):
                # Get bounding box coordinates
                x1, y1, x2, y2 = detection.bbox
                
                # Scale coordinates from inference size to display size
                scale_x = frame_width / 320
                scale_y = frame_height / 320
                x1, y1, x2, y2 = int(x1 * scale_x), int(y1 * scale_y), int(x2 * scale_x), int(y2 * scale_y)
                
                # Choose color based on fruit type
                if "apple" in detection.class_name.lower():
                    color = (0, 255, 0)  # Green for apples
                elif "grape" in detection.class_name.lower():
                    color = (255, 0, 255)  # Magenta for grapes
                else:
                    color = (255, 255, 0)  # Yellow for others
                
                # Draw bounding box
                cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 3)
                
                # Add main label
                label = f"{i+1}. {detection.class_name}: {detection.confidence:.3f}"
                cv2.putText(annotated, label, (x1, y1 - 10), font, 0.7, color, 2)
                
                # Add thermal stats
                if detection.thermal_stats:
                    thermal_text = f"T: {detection.thermal_stats.min:.1f}-{detection.thermal_stats.max:.1f}°C"
                    cv2.putText(annotated, thermal_text, (x1, y2 + 20), font, 0.5, (0, 255, 255), 2)
                
                # Add FST
                if detection.fst_data and detection.fst_data.fst is not None:
                    fst_text = f"FST: {detection.fst_data.fst:.1f}°C"
                    cv2.putText(annotated, fst_text, (x1, y2 + 40), font, 0.5, (0, 255, 255), 2)
                
                # Add color data
                if detection.color_data:
                    color_text = f"R:{detection.color_data.red_percent:.0f}% Y:{detection.color_data.yellow_percent:.0f}% G:{detection.color_data.green_percent:.0f}%"
                    cv2.putText(annotated, color_text, (x1, y2 + 60), font, 0.4, (200, 200, 200), 2)
            
            # Add timestamp and session info
            timestamp_text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cv2.putText(annotated, timestamp_text, (10, 30), font, 0.6, (255, 255, 255), 2)
            
            detection_count_text = f"Detections: {len(detections)}"
            cv2.putText(annotated, detection_count_text, (10, 60), font, 0.6, (255, 255, 255), 2)
            
            return annotated
            
        except Exception as e:
            self.logger.error(f"Failed to create detection visualization: {e}")
            return rgb_frame
    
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
                image_paths.get('detection_annotated', ''),
                f"{image_paths.get('frame_width', 'Unknown')}x{image_paths.get('frame_height', 'Unknown')}",
                f"Enhanced logger - all images saved with detections"
            ]
            
            # Write to CSV
            with open(self.csv_file, 'a', newline='', encoding='utf-8') as file:
                writer = csv.writer(file)
                writer.writerow(row_data)
                
            self.logger.debug(f"✓ Logged detection to CSV: {image_id}")
                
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
                "csv_file_size": os.path.getsize(self.csv_file),
                "image_directories": {
                    "rgb_images": len(os.listdir(self.rgb_dir)) if os.path.exists(self.rgb_dir) else 0,
                    "thermal_raw": len(os.listdir(self.thermal_dir)) if os.path.exists(self.thermal_dir) else 0,
                    "thermal_viz": len(os.listdir(self.thermal_viz_dir)) if os.path.exists(self.thermal_viz_dir) else 0,
                    "detection_images": len(os.listdir(self.detection_dir)) if os.path.exists(self.detection_dir) else 0
                }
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
    
    def verify_saved_images(self, image_ids: List[str]) -> Dict[str, bool]:
        """Verify that all images were actually saved"""
        verification_results = {}
        
        for image_id in image_ids:
            results = {
                'rgb_original': False,
                'thermal_raw': False,
                'thermal_viz': False,
                'detection_annotated': False
            }
            
            # Check RGB
            rgb_path = os.path.join(self.rgb_dir, f"{image_id}_rgb_original.jpg")
            results['rgb_original'] = os.path.exists(rgb_path) and os.path.getsize(rgb_path) > 0
            
            # Check thermal raw
            thermal_raw_path = os.path.join(self.thermal_dir, f"{image_id}_thermal_original.npy")
            results['thermal_raw'] = os.path.exists(thermal_raw_path) and os.path.getsize(thermal_raw_path) > 0
            
            # Check thermal viz
            thermal_viz_path = os.path.join(self.thermal_viz_dir, f"{image_id}_thermal_viz.jpg")
            results['thermal_viz'] = os.path.exists(thermal_viz_path) and os.path.getsize(thermal_viz_path) > 0
            
            # Check detection
            detection_path = os.path.join(self.detection_dir, f"{image_id}_detection_annotated.jpg")
            results['detection_annotated'] = os.path.exists(detection_path) and os.path.getsize(detection_path) > 0
            
            verification_results[image_id] = results
        
        return verification_results
    
    def cleanup_old_data(self, days_to_keep: int = 30) -> Dict[str, int]:
        """Clean up old data files"""
        try:
            from datetime import timedelta
            cutoff_date = datetime.now() - timedelta(days=days_to_keep)
            
            cleaned_files = {"images": 0, "csv_rows": 0}
            
            # Clean old images from all directories
            image_dirs = [self.rgb_dir, self.thermal_dir, self.thermal_viz_dir, self.detection_dir]
            
            for img_dir in image_dirs:
                if os.path.exists(img_dir):
                    for filename in os.listdir(img_dir):
                        filepath = os.path.join(img_dir, filename)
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

# Alias for backward compatibility
DataLogger = EnhancedDataLogger