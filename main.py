
import os
import time
import json
import logging
from pathlib import Path
import cv2
import numpy as np

# Local imports
from config.settings import (
    MODEL_CANDIDATES, PROCESSING_INTERVAL, RGB_WEIGHT, THERMAL_WEIGHT, 
    STATIC_DEPTH_PLANE, CONFIDENCE_THRESHOLD, EXPORTS_DIR, LOGS_DIR,
    LOGGING_INTERVAL_SECONDS, ENABLE_AUTO_LOGGING, MAX_LOG_FILES_PER_DAY
)
from services.camera_service import CameraService
from services.inference_service import InferenceService
from services.display_service import DisplayService
from services.data_logger import DataLogger
from utils.fps_counter import FPSCounter
from utils.system_monitor import SystemMonitor

class ThermalFruitAnalysisApp:
    """Main application class for thermal fruit analysis with real UI controls"""
    
    def __init__(self):
        self.setup_logging()
        self.logger = logging.getLogger(__name__)
        
        # Services
        self.camera_service: CameraService = None
        self.inference_service: InferenceService = None
        self.display_service: DisplayService = None
        self.data_logger: DataLogger = None
        
        # Utilities
        self.fps_counter = FPSCounter()
        self.system_monitor = SystemMonitor()
        
        # Application state
        self.running = False
        self.frame_count = 0
        self.latest_results = None
        
        # Dynamic parameters
        self.rgb_weight = RGB_WEIGHT
        self.thermal_weight = THERMAL_WEIGHT
        self.static_depth_plane = STATIC_DEPTH_PLANE
        self.confidence_threshold = CONFIDENCE_THRESHOLD
        
        # Data logging parameters
        self.logging_interval = LOGGING_INTERVAL_SECONDS
        self.auto_logging_enabled = ENABLE_AUTO_LOGGING
        
    def setup_logging(self):
        """Setup logging configuration"""
        log_file = os.path.join(LOGS_DIR, f"thermal_analysis_{time.strftime('%Y%m%d_%H%M%S')}.log")
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler()
            ]
        )
    
    def initialize(self) -> bool:
        """
        Initialize all application components
        
        Returns:
            True if initialization successful, False otherwise
        """
        self.logger.info("Starting Enhanced Thermal Fruit Analysis System with Real UI...")
        
        # Find YOLO model
        model_path = self._find_model()
        if not model_path:
            return False
        
        # Check dependencies
        if not self._check_dependencies():
            return False
        
        # Initialize services
        if not self._initialize_services(model_path):
            return False
        
        # Setup parameter callbacks
        self._setup_parameter_callbacks()
        
        self.logger.info("✓ Application initialization completed")
        return True
    
    def run(self) -> None:
        """Main application loop"""
        if not self.initialize():
            self.logger.error("❌ Application initialization failed")
            return
        
        self.running = True
        self.logger.info("✓ Enhanced thermal fruit analysis with real UI started!")
        
        if self.display_service.is_available():
            self._print_controls_help()
        
        try:
            while self.running:
                self._process_frame()
                self._handle_user_input()
                self._update_status()
                
        except KeyboardInterrupt:
            self.logger.info("Application interrupted by user")
        except Exception as e:
            self.logger.error(f"Application error: {e}")
            import traceback
            traceback.print_exc()
        finally:
            self._cleanup()
    
    def _find_model(self) -> str:
        """Find YOLO model file"""
        for path in MODEL_CANDIDATES:
            if os.path.exists(path):
                self.logger.info(f"✓ Using YOLO model: {path}")
                return path
        
        self.logger.error("❌ No YOLO model found!")
        self.logger.error("Please provide: best.pt or segmentation-model.pt")
        return None
    
    def _check_dependencies(self) -> bool:
        """Check required dependencies"""
        try:
            import depthai as dai
            self.logger.info(f"DepthAI version: {dai.__version__}")
            
            from ultralytics import YOLO
            self.logger.info("✓ Ultralytics available")
            
            import tkinter as tk
            self.logger.info("✓ Tkinter available for UI controls")
            
            return True
        except ImportError as e:
            self.logger.error(f"❌ Missing dependency: {e}")
            return False
    
    def _initialize_services(self, model_path: str) -> bool:
        """Initialize all services"""
        # Camera service
        self.camera_service = CameraService(self.logger)
        if not self.camera_service.initialize():
            return False
        
        # Inference service
        self.inference_service = InferenceService(model_path, self.logger)
        if not self.inference_service.initialize():
            return False
        
        # Display service with web control panel only
        self.display_service = DisplayService(self.logger)
        if not self.display_service.initialize():
            self.logger.warning("Display not available - running in headless mode")
        else:
            if not self.display_service.create_main_window():
                return False
        
        # Data logger service
        self.data_logger = DataLogger(logger=self.logger)
        
        return True
    
    def _setup_parameter_callbacks(self) -> None:
        """Setup callbacks for parameter updates from real UI"""
        self.display_service.register_parameter_callback('rgb_weight', self._update_rgb_weight)
        self.display_service.register_parameter_callback('depth_plane', self._update_depth_plane)
        self.display_service.register_parameter_callback('confidence', self._update_confidence)
        self.display_service.register_fruit_selection_callback(self._update_selected_fruit)
    
    def _process_frame(self) -> None:
        """Process a single frame"""
        # Get frame data from camera
        frame_data = self.camera_service.get_frame_data(self.frame_count)
        if frame_data is None:
            return
        
        self.frame_count += 1
        self.fps_counter.tick()
        self.system_monitor.update()
        
        # Handle NaN values in thermal frame
        thermal_frame = frame_data.thermal_frame.copy()
        mask = np.isnan(thermal_frame)
        if np.any(mask):
            thermal_frame[mask] = np.nanmean(thermal_frame)
        
        # Submit frame for inference (every nth frame)
        if self.frame_count % PROCESSING_INTERVAL == 0 and not self.system_monitor.is_overloaded():
            self.inference_service.submit_frame(frame_data)
        
        # Get latest inference results
        results = self.inference_service.get_results()
        if results is not None:
            self.latest_results = results
            
            # Log fruit detection data if we have new detections
            if results.detections:
                self._log_detection_data(frame_data.rgb_frame, thermal_frame, results.detections)
        
        # Update display if available
        if self.display_service.is_available() and self.latest_results:
            self._update_display(frame_data.rgb_frame, thermal_frame)
    
    def _update_display(self, rgb_frame: np.ndarray, thermal_frame: np.ndarray) -> None:
        """Update display with current frame and analysis results"""
        # Create visualizations
        rgb_detected = rgb_frame.copy()
        rgb_annotated = rgb_frame.copy()
        
        # Create thermal visualization
        thermal_normalized = cv2.normalize(thermal_frame, None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
        thermal_colormap = cv2.applyColorMap(thermal_normalized, cv2.COLORMAP_MAGMA)
        thermal_aligned = cv2.addWeighted(rgb_frame, self.rgb_weight, thermal_colormap, self.thermal_weight, 0)
        
        # Process detections
        detections = self.latest_results.detections
        selected_index = self.display_service.get_selected_fruit_index()
        
        # Scale coordinates from inference size to display size
        scale_x = rgb_frame.shape[1] / 320
        scale_y = rgb_frame.shape[0] / 320
        
        # Draw detections
        self._draw_detections(rgb_detected, rgb_annotated, thermal_aligned, detections, 
                            selected_index, scale_x, scale_y)
        
        # Get fruit mask
        fruit_mask = self.latest_results.fruit_mask
        if len(fruit_mask.shape) == 2:
            fruit_mask = cv2.cvtColor(fruit_mask, cv2.COLOR_GRAY2BGR)
        fruit_mask = cv2.resize(fruit_mask, (rgb_frame.shape[1], rgb_frame.shape[0]))
        
        # Prepare system info
        system_info = self._get_system_info(thermal_frame)
        
        # Update display (this will also update the real UI control panel)
        self.display_service.update_display(
            rgb_detected, thermal_aligned, fruit_mask, rgb_annotated,
            detections, self.fps_counter.get_fps(), system_info
        )
    
    def _draw_detections(self, rgb_detected: np.ndarray, rgb_annotated: np.ndarray, 
                        thermal_aligned: np.ndarray, detections: list,
                        selected_index: int, scale_x: float, scale_y: float) -> None:
        """Draw detection boxes and annotations"""
        for idx, detection in enumerate(detections):
            x1, y1, x2, y2 = detection.bbox
            x1, y1, x2, y2 = int(x1 * scale_x), int(y1 * scale_y), int(x2 * scale_x), int(y2 * scale_y)
            
            confidence = detection.confidence
            class_name = detection.class_name
            
            # Color based on selection and type
            if idx == selected_index:
                color = (0, 255, 255)  # Yellow for selected
                thickness = 4
            else:
                color = (0, 255, 0) if "apple" in class_name.lower() else (255, 0, 255)
                thickness = 2
            
            # Draw boxes on all relevant panels
            cv2.rectangle(rgb_detected, (x1, y1), (x2, y2), color, thickness)
            cv2.rectangle(thermal_aligned, (x1, y1), (x2, y2), color, thickness)
            cv2.rectangle(rgb_annotated, (x1, y1), (x2, y2), color, thickness)
            
            # Add labels
            label = f"{idx+1}. {class_name}: {confidence:.2f}"
            cv2.putText(rgb_detected, label, (x1, y1 - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
            
            # Enhanced annotations for selected fruit with FST and color data
            if idx == selected_index:
                cv2.putText(rgb_annotated, f"Fruit: {class_name.upper()}", 
                           (x2 + 5, y1 + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
                
                # Show FST data if available
                if detection.fst_data and detection.fst_data.fst is not None:
                    cv2.putText(rgb_annotated, f"FST: {detection.fst_data.fst:.1f}C", 
                               (x2 + 5, y1 + 40), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 2)
                else:
                    cv2.putText(rgb_annotated, "FST: N/A", 
                               (x2 + 5, y1 + 40), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (128, 128, 128), 1)
                
                # Show color percentages if available
                if detection.color_data:
                    color_text = f"R:{detection.color_data.red_percent:.0f}% Y:{detection.color_data.yellow_percent:.0f}% G:{detection.color_data.green_percent:.0f}%"
                    cv2.putText(rgb_annotated, color_text, 
                               (x2 + 5, y1 + 60), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)
                else:
                    cv2.putText(rgb_annotated, "Color: N/A", 
                               (x2 + 5, y1 + 60), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (128, 128, 128), 1)
    
    def _get_system_info(self, thermal_frame: np.ndarray) -> dict:
        """Prepare system information for display"""
        valid_temps = thermal_frame[~np.isnan(thermal_frame)]
        temp_range = f"{valid_temps.min():.1f}°C - {valid_temps.max():.1f}°C" if len(valid_temps) > 0 else "No data"
        
        mask_coverage = 0
        if self.latest_results and len(self.latest_results.detections) > 0:
            mask_pixels = np.sum(self.latest_results.fruit_mask > 0)
            total_pixels = self.latest_results.fruit_mask.shape[0] * self.latest_results.fruit_mask.shape[1]
            mask_coverage = (mask_pixels / total_pixels) * 100
        
        status = self.system_monitor.status
        return {
            'temp_range': temp_range,
            'rgb_weight': self.rgb_weight,
            'mask_coverage': mask_coverage,
            'cpu_usage': status.cpu_usage,
            'system_temp': status.temperature
        }
    
    def _handle_user_input(self) -> None:
        """Handle user input events"""
        if not self.display_service.is_available():
            return
        
        action = self.display_service.handle_key_events()
        if not action:
            return
        
        if action == 'quit':
            self.running = False
        elif action == 'save':
            self._save_analysis_data()
        elif action == 'force_log':
            self._force_log_current_detections()
        elif action == 'show_log_stats':
            self._show_log_statistics()
        elif action == 'toggle_auto_log':
            self._toggle_auto_logging()
        elif action == 'change_log_interval':
            self._change_log_interval()
        elif action == 'help':
            self._print_controls_help()
        elif action == 'open_web_panel':
            self._open_web_panel()
        elif action.startswith('select_fruit_'):
            fruit_num = int(action.split('_')[-1])
            if self.latest_results and fruit_num < len(self.latest_results.detections):
                self.display_service.set_selected_fruit_index(fruit_num)
                self.logger.info(f"✓ Selected fruit {fruit_num + 1}")
    
    def _log_detection_data(self, rgb_frame: np.ndarray, thermal_frame: np.ndarray, 
                           detections: list) -> None:
        """Log fruit detection data to files and CSV"""
        try:
            # Check if auto-logging is enabled
            if not self.auto_logging_enabled:
                return
            
            # Only log if we have valid detections
            if not detections or not self.data_logger:
                return
            
            # Check if enough time has passed since last log for this type of fruit
            current_time = time.time()
            should_log = False
            
            # Throttling: only log once per fruit type every LOGGING_INTERVAL_SECONDS
            if not hasattr(self, '_last_log_time'):
                self._last_log_time = {}
            
            for detection in detections:
                # Create a spatial key to avoid logging the same fruit multiple times
                fruit_key = f"{detection.class_name}_{int(detection.bbox[0])//50}_{int(detection.bbox[1])//50}"
                last_logged = self._last_log_time.get(fruit_key, 0)
                
                if current_time - last_logged > self.logging_interval:
                    should_log = True
                    self._last_log_time[fruit_key] = current_time
                    break
            
            if should_log:
                # Log the detections
                logged_ids = self.data_logger.log_fruit_detection(
                    rgb_frame, thermal_frame, detections
                )
                
                if logged_ids:
                    self.logger.info(f"✓ Auto-logged {len(logged_ids)} fruit detections: {', '.join(logged_ids)}")
                    
        except Exception as e:
            self.logger.error(f"Failed to log detection data: {e}")
    
    def _save_analysis_data(self) -> None:
        """Save comprehensive analysis data"""
        timestamp = time.strftime('%Y%m%d_%H%M%S')
        
        if not self.latest_results:
            self.logger.warning("No analysis data to save")
            return
        
        try:
            # Prepare data for JSON export
            save_data = {
                'timestamp': timestamp,
                'frame_count': self.frame_count,
                'total_fruits': len(self.latest_results.detections),
                'apple_count': self.latest_results.apple_count,
                'grape_count': self.latest_results.grape_count,
                'selected_fruit_index': self.display_service.get_selected_fruit_index(),
                'system_parameters': {
                    'rgb_weight': self.rgb_weight,
                    'thermal_weight': self.thermal_weight,
                    'static_depth_plane': self.static_depth_plane,
                    'confidence_threshold': self.confidence_threshold
                },
                'fruits': []
            }
            
            # Add individual fruit data
            for i, detection in enumerate(self.latest_results.detections):
                fruit_data = {
                    'index': i,
                    'class_name': detection.class_name,
                    'confidence': detection.confidence,
                    'bbox': detection.bbox,
                    'thermal_stats': {
                        'min': detection.thermal_stats.min,
                        'max': detection.thermal_stats.max,
                        'mean': detection.thermal_stats.mean,
                        'std': detection.thermal_stats.std,
                        'count': detection.thermal_stats.count
                    }
                }
                
                if detection.fst_data:
                    fruit_data['fst_data'] = {
                        'fst': detection.fst_data.fst,
                        'min_temp': detection.fst_data.min_temp,
                        'max_temp': detection.fst_data.max_temp
                    }
                
                if detection.color_data:
                    fruit_data['color_data'] = {
                        'red_percent': detection.color_data.red_percent,
                        'yellow_percent': detection.color_data.yellow_percent,
                        'green_percent': detection.color_data.green_percent
                    }
                
                save_data['fruits'].append(fruit_data)
            
            # Save JSON data
            json_path = os.path.join(EXPORTS_DIR, f"analysis_data_{timestamp}.json")
            with open(json_path, 'w') as f:
                json.dump(save_data, f, indent=2)
            
            self.logger.info(f"✓ Analysis data saved: {json_path}")
            
        except Exception as e:
            self.logger.error(f"Failed to save analysis data: {e}")
    
    def _update_status(self) -> None:
        """Print periodic status updates"""
        if self.frame_count % 150 == 0:  # Every 10 seconds at 15fps
            total_fruits = len(self.latest_results.detections) if self.latest_results else 0
            selected = self.display_service.get_selected_fruit_index() + 1
            status = self.system_monitor.status
            
            self.logger.info(
                f"Status: {total_fruits} fruits, {self.fps_counter.get_fps():.1f} FPS, "
                f"CPU: {status.cpu_usage:.1f}%, Selected: {selected}"
            )
    
    def _force_log_current_detections(self) -> None:
        """Force log current detections immediately (ignoring throttling)"""
        if not self.latest_results or not self.latest_results.detections:
            self.logger.warning("No current detections to log")
            return
        
        try:
            # Get current frame data
            frame_data = self.camera_service.get_frame_data(self.frame_count)
            if frame_data is None:
                self.logger.warning("No current frame data available")
                return
            
            # Handle NaN values in thermal frame
            thermal_frame = frame_data.thermal_frame.copy()
            mask = np.isnan(thermal_frame)
            if np.any(mask):
                thermal_frame[mask] = np.nanmean(thermal_frame)
            
            # Force log without throttling
            logged_ids = self.data_logger.log_fruit_detection(
                frame_data.rgb_frame, thermal_frame, self.latest_results.detections
            )
            
            if logged_ids:
                self.logger.info(f"✓ Force logged {len(logged_ids)} detections: {', '.join(logged_ids)}")
            
        except Exception as e:
            self.logger.error(f"Failed to force log detections: {e}")
    
    def _toggle_auto_logging(self) -> None:
        """Toggle automatic logging on/off"""
        self.auto_logging_enabled = not self.auto_logging_enabled
        status = "enabled" if self.auto_logging_enabled else "disabled"
        self.logger.info(f"✓ Auto-logging {status}")
        print(f"🔄 Auto-logging {status} (interval: {self.logging_interval}s)")
    
    def _change_log_interval(self) -> None:
        """Change the logging interval"""
        try:
            print(f"\nCurrent logging interval: {self.logging_interval} seconds")
            print("Common intervals:")
            print("  1 = 1 second (frequent)")
            print("  5 = 5 seconds (default)")
            print("  10 = 10 seconds") 
            print("  30 = 30 seconds")
            print("  60 = 1 minute (sparse)")
            
            new_interval = float(input("Enter new interval in seconds: "))
            
            if new_interval < 0.1:
                print("❌ Interval too small (minimum 0.1 seconds)")
                return
            elif new_interval > 3600:
                print("❌ Interval too large (maximum 1 hour)")
                return
            
            self.logging_interval = new_interval
            self.logger.info(f"✓ Logging interval changed to {self.logging_interval} seconds")
            print(f"✅ Logging interval set to {self.logging_interval} seconds")
            
        except (ValueError, KeyboardInterrupt):
            print("❌ Invalid input or cancelled")
    
    def _show_log_statistics(self) -> None:
        """Show data logging statistics"""
        try:
            stats = self.data_logger.get_log_statistics()
            
            print("\n" + "="*50)
            print("📊 DATA LOGGING STATISTICS")
            print("="*50)
            print(f"Total Records: {stats.get('total_records', 0)}")
            print(f"CSV File Size: {stats.get('csv_file_size', 0)} bytes")
            
            # Fruit type breakdown
            fruit_types = stats.get('fruit_types', {})
            if fruit_types:
                print("\nFruit Type Breakdown:")
                for fruit_type, count in fruit_types.items():
                    print(f"  {fruit_type}: {count}")
            
            # Date range
            date_range = stats.get('date_range', {})
            if date_range.get('earliest') and date_range.get('latest'):
                print(f"\nDate Range:")
                print(f"  Earliest: {date_range['earliest'].strftime('%Y-%m-%d %H:%M:%S')}")
                print(f"  Latest: {date_range['latest'].strftime('%Y-%m-%d %H:%M:%S')}")
            
            # Temperature stats
            temp_stats = stats.get('temperature_stats', {})
            if temp_stats.get('min') is not None:
                print(f"\nTemperature Statistics:")
                print(f"  Min: {temp_stats['min']:.2f}°C")
                print(f"  Max: {temp_stats['max']:.2f}°C")
                print(f"  Avg: {temp_stats['avg']:.2f}°C")
            
            print(f"\nData Location: {self.data_logger.base_data_dir}")
            print(f"CSV File: {self.data_logger.csv_file}")
            print("")
            print("CURRENT LOGGING SETTINGS:")
            print(f"  Auto-logging: {'✅ Enabled' if self.auto_logging_enabled else '❌ Disabled'}")
            print(f"  Logging interval: {self.logging_interval} seconds")
            print(f"  Max files per day: {MAX_LOG_FILES_PER_DAY}")
            print("="*50)
            
        except Exception as e:
            self.logger.error(f"Failed to show log statistics: {e}")
    
    def _open_web_panel(self) -> None:
        """Open web control panel in browser"""
        try:
            import webbrowser
            webbrowser.open('http://localhost:5000')
            self.logger.info("✓ Opening web control panel in browser")
        except Exception as e:
            self.logger.error(f"Could not open browser: {e}")
            self.logger.info("Manually open: http://localhost:5000")
    
    def _print_controls_help(self) -> None:
        """Print help information"""
        print("\n=== Enhanced Thermal Fruit Analysis with Real UI Controls ===")
        print("Main Display:")
        print("  - 2x2 quad view showing RGB, Thermal, Mask, and Analysis")
        print("  - Yellow boxes indicate selected fruit")
        print("")
        print("Control Panel (Separate Window):")
        print("  - Real sliders for RGB Weight, Depth Plane, Confidence")
        print("  - Dropdown menu for fruit selection")
        print("  - Tabbed interface for Thermal, FST, and Color analysis")
        print("  - Export and Reset buttons")
        print("")
        print("Keyboard Shortcuts (Main Window):")
        print("  - Numbers 1-9: Quick fruit selection")
        print("  - 'c': Show/Focus control panel window")
        print("  - 'q': Quit application")
        print("  - 's': Save analysis data")
        print("  - 'h': Show this help")
        print("")
        print("Analysis Features:")
        print("  - FST: Fruit Surface Temperature displayed next to bounding boxes")
        print("  - Color Distribution: R, Y, G percentages shown for each fruit")
        print("  - Real-time thermal statistics in web panel")
        print("  - Enhanced bounding boxes with color coding")
        print("  - Clean, uncluttered analysis view")
        print("=============================================================\n")
    
    # Parameter update callbacks (called from real UI controls)
    def _update_rgb_weight(self, value: float) -> None:
        """Update RGB weight parameter from UI"""
        self.rgb_weight = value / 100.0
        self.thermal_weight = 1.0 - self.rgb_weight
        self.logger.debug(f"RGB weight updated: {self.rgb_weight:.2f}")
    
    def _update_depth_plane(self, value: int) -> None:
        """Update depth plane parameter from UI"""
        self.static_depth_plane = value
        self.camera_service.update_depth_plane(value)
        self.logger.debug(f"Depth plane updated: {value}")
    
    def _update_confidence(self, value: float) -> None:
        """Update confidence threshold parameter from UI"""
        self.confidence_threshold = value / 100.0
        self.inference_service.update_confidence_threshold(self.confidence_threshold)
        self.logger.debug(f"Confidence updated: {self.confidence_threshold:.2f}")
    
    def _update_selected_fruit(self, index: int) -> None:
        """Update selected fruit index from UI"""
        if self.latest_results and index < len(self.latest_results.detections):
            self.display_service.set_selected_fruit_index(index)
            self.logger.debug(f"Selected fruit updated: {index + 1}")
    
    def _cleanup(self) -> None:
        """Cleanup application resources"""
        self.logger.info("Cleaning up application resources...")
        
        if self.inference_service:
            self.inference_service.stop()
        
        if self.camera_service:
            self.camera_service.close()
        
        if self.display_service:
            self.display_service.close()
        
        self.logger.info("✓ Application cleanup completed")

def main():
    """Main entry point"""
    app = ThermalFruitAnalysisApp()
    app.run()

if __name__ == "__main__":
    main()