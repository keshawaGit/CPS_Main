#!/usr/bin/env python3
"""
Scheduled Fruit Analysis System with Web Control Panel
Captures images at predefined intervals and performs FST and coloration analysis
Includes web-based configuration and monitoring interface with enhanced image saving
"""

import os
import time
import json
import logging
import argparse
import threading
from datetime import datetime
from pathlib import Path
import cv2
import numpy as np

# Import existing modules
from services.camera_service import CameraService
from services.inference_service import InferenceService
from services.data_logger import EnhancedDataLogger
from services.enhanced_web_panel import EnhancedWebControlPanel
from utils.system_monitor import SystemMonitor
from config.settings import (
    MODEL_CANDIDATES, EXPORTS_DIR, LOGS_DIR, 
    CONFIDENCE_THRESHOLD, STATIC_DEPTH_PLANE
)

class ScheduledFruitAnalyzer:
    """Main class for scheduled fruit analysis with web control panel"""
    
    def __init__(self, config_file: str = None):
        self.setup_logging()
        self.logger = logging.getLogger(__name__)
        
        # Load configuration from config folder
        self.config = self.load_config(config_file)
        
        # Services
        self.camera_service: CameraService = None
        self.inference_service: InferenceService = None
        self.data_logger: EnhancedDataLogger = None
        self.web_panel: EnhancedWebControlPanel = None
        
        # Utilities
        self.system_monitor = SystemMonitor()
        
        # Session data
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.capture_count = 0
        self.results_summary = []
        
        # State management
        self.is_running = False
        self.is_paused = False
        self.current_frame_data = None
        self.current_results = None
        self.web_monitoring_enabled = False
        
        # Threading
        self.analysis_thread = None
        self.monitoring_thread = None
        self.stop_event = threading.Event()
        
    def setup_logging(self):
        """Setup logging configuration"""
        log_dir = Path(LOGS_DIR)
        log_dir.mkdir(parents=True, exist_ok=True)
        
        log_file = log_dir / f"scheduled_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler()
            ]
        )
        
    def load_config(self, config_file: str = None) -> dict:
        """Load configuration from config folder"""
        # Default config file in config folder
        if config_file is None:
            config_file = os.path.join("config", "scheduled_analysis.json")
        
        default_config = {
            "capture_settings": {
                "total_captures": 5,
                "interval_seconds": 60,
                "warmup_time": 10,
                "capture_timeout": 30
            },
            "camera_settings": {
                "confidence_threshold": CONFIDENCE_THRESHOLD,
                "depth_plane": STATIC_DEPTH_PLANE,
                "rgb_weight": 0.4,
                "thermal_weight": 0.6,
                "fps": 15.0,
                "resolution": "1080p"
            },
            "analysis_settings": {
                "save_images": True,
                "save_thermal_data": True,
                "create_annotated_images": True,
                "enable_fst_analysis": True,
                "enable_color_analysis": True
            },
            "output_settings": {
                "create_summary_report": True,
                "export_json": True,
                "export_csv": True,
                "cleanup_temp_files": False
            },
            "system_settings": {
                "max_processing_time": 180,
                "cpu_threshold": 85,
                "memory_threshold": 85,
                "enable_system_monitoring": True
            },
            "web_panel_settings": {
                "port": 5000,
                "enable_live_feed": True,
                "feed_fps": 10,
                "enable_remote_control": True,
                "auto_refresh_interval": 2000
            }
        }
        
        if os.path.exists(config_file):
            try:
                with open(config_file, 'r') as f:
                    user_config = json.load(f)
                # Deep merge with defaults
                self._deep_update(default_config, user_config)
                self.logger.info(f"✓ Loaded configuration from {config_file}")
            except Exception as e:
                self.logger.warning(f"Failed to load config file: {e}, using defaults")
        else:
            # Create default config file
            os.makedirs("config", exist_ok=True)
            with open(config_file, 'w') as f:
                json.dump(default_config, f, indent=2)
            self.logger.info(f"✓ Created default configuration: {config_file}")
        
        return default_config
    
    def _deep_update(self, base_dict, update_dict):
        """Deep update dictionary"""
        for key, value in update_dict.items():
            if isinstance(value, dict) and key in base_dict:
                self._deep_update(base_dict[key], value)
            else:
                base_dict[key] = value
    
    def initialize(self) -> bool:
        """Initialize all components including web panel"""
        self.logger.info("="*60)
        self.logger.info("🍎 SCHEDULED FRUIT ANALYSIS WITH WEB CONTROL")
        self.logger.info("="*60)
        self.logger.info(f"Session ID: {self.session_id}")
        
        # Find YOLO model
        model_path = self._find_model()
        if not model_path:
            return False
        
        # Initialize camera service
        self.camera_service = CameraService(self.logger)
        if not self.camera_service.initialize():
            self.logger.error("❌ Camera initialization failed")
            return False
        
        # Initialize inference service
        self.inference_service = InferenceService(model_path, self.logger)
        if not self.inference_service.initialize():
            self.logger.error("❌ Inference service initialization failed")
            return False
        
        # Update inference parameters
        conf_thresh = self.config["camera_settings"]["confidence_threshold"]
        self.inference_service.update_confidence_threshold(conf_thresh)
        
        # Initialize enhanced data logger
        session_data_dir = os.path.join(EXPORTS_DIR, f"session_{self.session_id}")
        self.data_logger = EnhancedDataLogger(base_data_dir=session_data_dir, logger=self.logger)
        
        # Update camera settings
        depth_plane = self.config["camera_settings"]["depth_plane"]
        self.camera_service.update_depth_plane(depth_plane)
        
        # Initialize web control panel
        self.web_panel = EnhancedWebControlPanel(
            port=self.config["web_panel_settings"]["port"],
            logger=self.logger
        )
        
        if not self.web_panel.initialize():
            self.logger.error("❌ Web control panel initialization failed")
            return False
        
        # Connect inference service to web panel for auto LoRa functionality
        self.web_panel.set_inference_service(self.inference_service)
        
        # Setup web panel callbacks
        self._setup_web_callbacks()
        
        # Start web panel
        self.web_panel.start()
        
        self.logger.info("✓ All components initialized successfully")
        self.logger.info(f"✓ Web Control Panel: http://localhost:{self.config['web_panel_settings']['port']}")
        
        return True
    
    def _setup_web_callbacks(self):
        """Setup callbacks for web panel controls"""
        # Register camera service for camera parameter updates
        self.web_panel.register_camera_service(self.camera_service)
        
        # Camera parameter callbacks
        self.web_panel.register_parameter_callback('rgb_weight', self._update_rgb_weight)
        self.web_panel.register_parameter_callback('depth_plane', self._update_depth_plane)
        self.web_panel.register_parameter_callback('confidence', self._update_confidence)
        self.web_panel.register_parameter_callback('fps', self._update_fps)
        
        # Control callbacks
        self.web_panel.register_control_callback('start_analysis', self._start_analysis_web)
        self.web_panel.register_control_callback('stop_analysis', self._stop_analysis_web)
        self.web_panel.register_control_callback('pause_analysis', self._pause_analysis_web)
        self.web_panel.register_control_callback('resume_analysis', self._resume_analysis_web)
        self.web_panel.register_control_callback('toggle_live_feed', self._toggle_live_feed)
        self.web_panel.register_control_callback('capture_single', self._capture_single_web)
        
        # Configuration callbacks
        self.web_panel.register_config_callback('save_config', self._save_config_web)
        self.web_panel.register_config_callback('load_config', self._load_config_web)
        self.web_panel.register_config_callback('reset_config', self._reset_config_web)
    
    def _find_model(self) -> str:
        """Find YOLO model file"""
        for path in MODEL_CANDIDATES:
            if os.path.exists(path):
                self.logger.info(f"✓ Using YOLO model: {path}")
                return path
        
        self.logger.error("❌ No YOLO model found!")
        self.logger.error("Please provide: best.pt or segmentation-model.pt")
        return None
    
    def run_scheduled_analysis(self) -> bool:
        """Run the main scheduled analysis in a separate thread"""
        if not self.initialize():
            self.logger.error("❌ Initialization failed")
            return False
        
        # Start monitoring thread for web panel
        self._start_monitoring_thread()
        
        # Check if we should run immediately or wait for web control
        if self.config.get("auto_start", False):
            self._start_analysis()
        else:
            self.logger.info("🌐 System ready - use web control panel to start analysis")
            self.logger.info(f"   Web Panel: http://localhost:{self.config['web_panel_settings']['port']}")
        
        # Keep main thread alive
        try:
            while not self.stop_event.is_set():
                time.sleep(1)
        except KeyboardInterrupt:
            self.logger.info("Received interrupt signal")
        
        self._cleanup()
        return len(self.results_summary) > 0
    
    def _start_monitoring_thread(self):
        """Start monitoring thread for live feed and data updates"""
        if self.config["web_panel_settings"]["enable_live_feed"]:
            self.monitoring_thread = threading.Thread(target=self._monitoring_loop, daemon=True)
            self.monitoring_thread.start()
            self.logger.info("✓ Live monitoring thread started")
    
    def _monitoring_loop(self):
        """Continuous monitoring loop for web panel updates"""
        feed_interval = 1.0 / self.config["web_panel_settings"]["feed_fps"]
        
        while not self.stop_event.is_set():
            try:
                if self.web_monitoring_enabled:
                    # Get current frame data
                    frame_data = self.camera_service.get_frame_data(0)
                    if frame_data is not None:
                        self.current_frame_data = frame_data
                        
                        # Submit for inference if not running scheduled analysis
                        if not self.is_running:
                            self.inference_service.submit_frame(frame_data)
                            results = self.inference_service.get_results()
                            if results is not None:
                                self.current_results = results
                        
                        # Update web panel with current data
                        self._update_web_panel()
                
                time.sleep(feed_interval)
                
            except Exception as e:
                self.logger.error(f"Monitoring loop error: {e}")
                time.sleep(1)
    
    def _update_web_panel(self):
        """Update web panel with current frame and analysis data"""
        if self.web_panel and self.current_frame_data:
            # Create visualization frames
            rgb_frame = self.current_frame_data.rgb_frame
            thermal_frame = self.current_frame_data.thermal_frame
            
            # Handle NaN values
            thermal_frame_clean = thermal_frame.copy()
            nan_mask = np.isnan(thermal_frame_clean)
            if np.any(nan_mask):
                thermal_frame_clean[nan_mask] = np.nanmean(thermal_frame_clean)
            
            # Create thermal visualization
            thermal_normalized = cv2.normalize(thermal_frame_clean, None, 0, 255, cv2.NORM_MINMAX, cv2.CV_8U)
            thermal_colormap = cv2.applyColorMap(thermal_normalized, cv2.COLORMAP_MAGMA)
            
            # Create blended view
            rgb_weight = self.config["camera_settings"]["rgb_weight"]
            thermal_weight = self.config["camera_settings"]["thermal_weight"]
            blended_frame = cv2.addWeighted(rgb_frame, rgb_weight, thermal_colormap, thermal_weight, 0)
            
            # Add detections if available
            if self.current_results and self.current_results.detections:
                annotated_rgb = self._annotate_frame(rgb_frame.copy(), self.current_results.detections)
                annotated_blended = self._annotate_frame(blended_frame.copy(), self.current_results.detections)
                mask_frame = self._create_mask_visualization(rgb_frame.shape, self.current_results.detections)
            else:
                annotated_rgb = rgb_frame
                annotated_blended = blended_frame
                mask_frame = np.zeros_like(rgb_frame)
            
            # Update web panel
            self.web_panel.update_live_feed({
                'rgb_frame': annotated_rgb,
                'thermal_frame': thermal_colormap,
                'blended_frame': annotated_blended,
                'mask_frame': mask_frame,
                'detections': self.current_results.detections if self.current_results else [],
                'system_stats': self._get_current_system_stats(),
                'session_info': self._get_session_info()
            })
    
    def _annotate_frame(self, frame: np.ndarray, detections: list) -> np.ndarray:
        """Annotate frame with detection boxes and information"""
        for i, detection in enumerate(detections):
            x1, y1, x2, y2 = detection.bbox
            
            # Scale to frame size
            scale_x = frame.shape[1] / 320
            scale_y = frame.shape[0] / 320
            x1, y1, x2, y2 = int(x1 * scale_x), int(y1 * scale_y), int(x2 * scale_x), int(y2 * scale_y)
            
            # Draw bounding box
            color = (0, 255, 0) if "apple" in detection.class_name.lower() else (255, 0, 255)
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
            
            # Add label
            label = f"{detection.class_name}: {detection.confidence:.2f}"
            cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
            
            # Add FST if available
            if detection.fst_data and detection.fst_data.fst is not None:
                fst_text = f"FST: {detection.fst_data.fst:.1f}°C"
                cv2.putText(frame, fst_text, (x1, y2 + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
            
            # Add color data if available
            if detection.color_data:
                color_text = f"R:{detection.color_data.red_percent:.0f}% G:{detection.color_data.green_percent:.0f}%"
                cv2.putText(frame, color_text, (x1, y2 + 40), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)
        
        return frame
    
    def _create_mask_visualization(self, frame_shape: tuple, detections: list) -> np.ndarray:
        """Create mask visualization"""
        mask = np.zeros(frame_shape, dtype=np.uint8)
        
        for detection in detections:
            if hasattr(detection, 'segmentation_mask') and detection.segmentation_mask is not None:
                seg_mask = detection.segmentation_mask
                if seg_mask.shape != frame_shape[:2]:
                    seg_mask = cv2.resize(seg_mask.astype(np.uint8), (frame_shape[1], frame_shape[0]))
                
                # Convert to color
                seg_mask_color = cv2.cvtColor((seg_mask * 255).astype(np.uint8), cv2.COLOR_GRAY2BGR)
                mask = cv2.add(mask, seg_mask_color)
        
        return mask
    
    def _get_current_system_stats(self) -> dict:
        """Get current system statistics"""
        status = self.system_monitor.update()
        
        thermal_stats = {}
        if self.current_frame_data:
            thermal_frame = self.current_frame_data.thermal_frame
            valid_temps = thermal_frame[~np.isnan(thermal_frame)]
            if len(valid_temps) > 0:
                thermal_stats = {
                    'min': float(valid_temps.min()),
                    'max': float(valid_temps.max()),
                    'mean': float(valid_temps.mean()),
                    'std': float(valid_temps.std())
                }
        
        return {
            'cpu_usage': status.cpu_usage,
            'memory_usage': status.memory_usage,
            'system_temperature': status.temperature,
            'thermal_stats': thermal_stats,
            'camera_connected': self.camera_service is not None,
            'model_loaded': self.inference_service is not None
        }
    
    def _get_session_info(self) -> dict:
        """Get current session information"""
        return {
            'session_id': self.session_id,
            'is_running': self.is_running,
            'is_paused': self.is_paused,
            'capture_count': self.capture_count,
            'total_captures_planned': self.config["capture_settings"]["total_captures"],
            'successful_captures': len(self.results_summary),
            'monitoring_enabled': self.web_monitoring_enabled
        }
    
    def _start_analysis(self):
        """Start the scheduled analysis"""
        if self.is_running:
            return
        
        self.is_running = True
        self.is_paused = False
        self.stop_event.clear()
        
        self.analysis_thread = threading.Thread(target=self._analysis_loop, daemon=True)
        self.analysis_thread.start()
        
        self.logger.info("✓ Scheduled analysis started")
    
    def _analysis_loop(self):
        """Main analysis loop"""
        capture_settings = self.config["capture_settings"]
        total_captures = capture_settings["total_captures"]
        interval_seconds = capture_settings["interval_seconds"]
        warmup_time = capture_settings["warmup_time"]
        
        self.logger.info(f"📸 Starting scheduled analysis:")
        self.logger.info(f"   Total captures: {total_captures}")
        self.logger.info(f"   Interval: {interval_seconds} seconds")
        
        # Warmup period
        if warmup_time > 0:
            self.logger.info(f"⏳ Warming up for {warmup_time} seconds...")
            time.sleep(warmup_time)
        
        # Main capture loop
        start_time = time.time()
        successful_captures = 0
        
        for capture_num in range(1, total_captures + 1):
            if self.stop_event.is_set():
                break
            
            # Handle pause
            while self.is_paused and not self.stop_event.is_set():
                time.sleep(0.5)
            
            if self.stop_event.is_set():
                break
            
            capture_start = time.time()
            self.logger.info(f"\n📸 === CAPTURE {capture_num}/{total_captures} ===")
            
            # Perform capture and analysis
            success = self._perform_single_capture(capture_num)
            
            if success:
                successful_captures += 1
                capture_time = time.time() - capture_start
                self.logger.info(f"✓ Capture {capture_num} completed in {capture_time:.1f}s")
            else:
                self.logger.error(f"❌ Capture {capture_num} failed")
            
            # Wait for next capture (except for the last one)
            if capture_num < total_captures and not self.stop_event.is_set():
                self.logger.info(f"⏳ Waiting {interval_seconds}s for next capture...")
                
                # Interruptible sleep
                for _ in range(interval_seconds):
                    if self.stop_event.is_set():
                        break
                    time.sleep(1)
        
        # Generate final report
        total_time = time.time() - start_time
        self._generate_session_report(successful_captures, total_captures, total_time)
        
        self.is_running = False
        self.logger.info(f"\n🎉 SESSION COMPLETE: {successful_captures}/{total_captures} successful captures")
    
    def _perform_single_capture(self, capture_num: int) -> bool:
        """Perform a single capture and analysis"""
        try:
            self.capture_count = capture_num
            timestamp = datetime.now()
            capture_timeout = self.config["capture_settings"]["capture_timeout"]
            
            # Get frame data from camera with timeout
            frame_start = time.time()
            frame_data = None
            
            while (time.time() - frame_start) < capture_timeout:
                frame_data = self.camera_service.get_frame_data(capture_num)
                if frame_data is not None:
                    break
                time.sleep(0.1)
            
            if frame_data is None:
                self.logger.error("Failed to get frame data from camera within timeout")
                return False
            
            # Handle NaN values in thermal frame
            thermal_frame = frame_data.thermal_frame.copy()
            nan_mask = np.isnan(thermal_frame)
            if np.any(nan_mask):
                thermal_frame[nan_mask] = np.nanmean(thermal_frame)
                self.logger.info(f"Handled {np.sum(nan_mask)} NaN values in thermal data")
            
            # Submit for inference
            if not self.inference_service.submit_frame(frame_data):
                self.logger.error("Failed to submit frame for inference")
                return False
            
            # Wait for results with timeout
            max_wait_time = self.config["system_settings"]["max_processing_time"]
            wait_start = time.time()
            results = None
            
            while (time.time() - wait_start) < max_wait_time:
                results = self.inference_service.get_results()
                if results is not None:
                    break
                time.sleep(0.1)
            
            if results is None:
                self.logger.error("Inference timeout - no results received")
                return False
            
            # Store results for web panel
            self.current_results = results
            
            # Create capture info
            capture_info = self._create_capture_info(capture_num, timestamp, results)
            
            self.logger.info(f"   Detected: {results.apple_count} apples, {results.grape_count} grapes")
            self.logger.info(f"   Inference time: {results.inference_time:.1f}ms")
            
            # Save images and data if enabled with enhanced verification
            if self.config["analysis_settings"]["save_images"] and results.detections:
                logged_ids = self.data_logger.log_fruit_detection(
                    frame_data.rgb_frame, thermal_frame, results.detections, timestamp
                )
                capture_info['logged_image_ids'] = logged_ids
                self.logger.info(f"   Saved {len(logged_ids)} fruit images")
                
                # Verify images were actually saved
                verification = self.data_logger.verify_saved_images(logged_ids)
                for image_id, file_status in verification.items():
                    missing_files = [file_type for file_type, saved in file_status.items() if not saved]
                    if missing_files:
                        self.logger.warning(f"   Missing files for {image_id}: {missing_files}")
                    else:
                        self.logger.debug(f"   ✓ All files saved for {image_id}")
                
                capture_info['image_verification'] = verification
            
            # Add to session summary
            self.results_summary.append(capture_info)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error during capture {capture_num}: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _create_capture_info(self, capture_num: int, timestamp: datetime, results) -> dict:
        """Create capture information dictionary"""
        capture_info = {
            'capture_number': capture_num,
            'timestamp': timestamp,
            'total_detections': len(results.detections),
            'apple_count': results.apple_count,
            'grape_count': results.grape_count,
            'inference_time_ms': results.inference_time,
            'system_stats': {
                'cpu_usage': results.cpu_usage,
                'memory_usage': results.memory_usage,
                'temperature': results.temperature
            },
            'detections': []
        }
        
        # Add detailed detection info
        for i, detection in enumerate(results.detections):
            det_info = {
                'index': i,
                'class_name': detection.class_name,
                'confidence': float(detection.confidence),
                'bbox': list(detection.bbox),
                'thermal_stats': {
                    'min': float(detection.thermal_stats.min),
                    'max': float(detection.thermal_stats.max),
                    'mean': float(detection.thermal_stats.mean),
                    'std': float(detection.thermal_stats.std),
                    'count': int(detection.thermal_stats.count)
                }
            }
            
            # Add FST data if available
            if detection.fst_data:
                det_info['fst_data'] = {
                    'fst': float(detection.fst_data.fst) if detection.fst_data.fst is not None else None,
                    'min_temp': float(detection.fst_data.min_temp) if detection.fst_data.min_temp is not None else None,
                    'max_temp': float(detection.fst_data.max_temp) if detection.fst_data.max_temp is not None else None
                }
            
            # Add color data if available
            if detection.color_data:
                det_info['color_data'] = {
                    'red_percent': float(detection.color_data.red_percent),
                    'yellow_percent': float(detection.color_data.yellow_percent),
                    'green_percent': float(detection.color_data.green_percent)
                }
            
            capture_info['detections'].append(det_info)
        
        return capture_info
    
    # Web panel callback methods
    def _update_rgb_weight(self, value: float):
        """Update RGB weight from web panel"""
        self.config["camera_settings"]["rgb_weight"] = value / 100.0
        self.config["camera_settings"]["thermal_weight"] = 1.0 - (value / 100.0)
        self.logger.debug(f"RGB weight updated: {value}%")
    
    def _update_depth_plane(self, value: int):
        """Update depth plane from web panel"""
        self.config["camera_settings"]["depth_plane"] = value
        if self.camera_service:
            self.camera_service.update_depth_plane(value)
        self.logger.debug(f"Depth plane updated: {value}mm")
    
    def _update_confidence(self, value: float):
        """Update confidence threshold from web panel"""
        self.config["camera_settings"]["confidence_threshold"] = value / 100.0
        if self.inference_service:
            self.inference_service.update_confidence_threshold(value / 100.0)
        self.logger.debug(f"Confidence updated: {value}%")
    
    def _update_fps(self, value: float):
        """Update FPS from web panel"""
        self.config["camera_settings"]["fps"] = value
        self.logger.debug(f"FPS updated: {value}")
    
    def _start_analysis_web(self, params: dict):
        """Start analysis from web panel"""
        # Update config with web parameters
        if 'total_captures' in params:
            self.config["capture_settings"]["total_captures"] = params['total_captures']
        if 'interval_seconds' in params:
            self.config["capture_settings"]["interval_seconds"] = params['interval_seconds']
        
        self._start_analysis()
        return {"success": True, "message": "Analysis started"}
    
    def _stop_analysis_web(self, params: dict):
        """Stop analysis from web panel"""
        self.stop_event.set()
        self.is_running = False
        self.is_paused = False
        return {"success": True, "message": "Analysis stopped"}
    
    def _pause_analysis_web(self, params: dict):
        """Pause analysis from web panel"""
        self.is_paused = True
        return {"success": True, "message": "Analysis paused"}
    
    def _resume_analysis_web(self, params: dict):
        """Resume analysis from web panel"""
        self.is_paused = False
        return {"success": True, "message": "Analysis resumed"}
    
    def _toggle_live_feed(self, params: dict):
        """Toggle live feed from web panel"""
        self.web_monitoring_enabled = params.get('enabled', False)
        return {"success": True, "enabled": self.web_monitoring_enabled}
    
    def _capture_single_web(self, params: dict):
        """Capture single image from web panel"""
        if not self.is_running:
            success = self._perform_single_capture(self.capture_count + 1)
            return {"success": success, "message": "Single capture completed" if success else "Capture failed"}
        else:
            return {"success": False, "message": "Cannot capture while analysis is running"}
    
    def _save_config_web(self, params: dict):
        """Save configuration from web panel"""
        try:
            config_file = os.path.join("config", "scheduled_analysis.json")
            with open(config_file, 'w') as f:
                json.dump(self.config, f, indent=2)
            return {"success": True, "message": "Configuration saved"}
        except Exception as e:
            return {"success": False, "message": f"Failed to save config: {e}"}
    
    def _load_config_web(self, params: dict):
        """Load configuration from web panel"""
        try:
            config_file = params.get('config_file', os.path.join("config", "scheduled_analysis.json"))
            self.config = self.load_config(config_file)
            # Apply loaded settings to services
            if self.camera_service:
                self.camera_service.update_depth_plane(self.config["camera_settings"]["depth_plane"])
            if self.inference_service:
                self.inference_service.update_confidence_threshold(self.config["camera_settings"]["confidence_threshold"])
            return {"success": True, "message": "Configuration loaded"}
        except Exception as e:
            return {"success": False, "message": f"Failed to load config: {e}"}
    
    def _reset_config_web(self, params: dict):
        """Reset configuration to defaults from web panel"""
        try:
            # Load default configuration
            self.config = self.load_config(None)  # This will create defaults
            return {"success": True, "message": "Configuration reset to defaults"}
        except Exception as e:
            return {"success": False, "message": f"Failed to reset config: {e}"}
    
    def _generate_session_report(self, successful_captures: int, total_captures: int, total_time: float):
        """Generate comprehensive session report"""
        try:
            report_data = {
                'session_info': {
                    'session_id': self.session_id,
                    'start_time': self.results_summary[0]['timestamp'].isoformat() if self.results_summary else None,
                    'end_time': datetime.now().isoformat(),
                    'total_time_seconds': total_time,
                    'successful_captures': successful_captures,
                    'total_planned_captures': total_captures,
                    'success_rate': (successful_captures / total_captures) * 100 if total_captures > 0 else 0
                },
                'configuration': self.config,
                'summary_statistics': self._calculate_summary_stats(),
                'captures': self.results_summary
            }
            
            # Save JSON report
            if self.config["output_settings"]["export_json"]:
                json_file = os.path.join(self.data_logger.base_data_dir, f"session_report_{self.session_id}.json")
                with open(json_file, 'w') as f:
                    json.dump(report_data, f, indent=2, default=str)
                self.logger.info(f"✓ Session report saved: {json_file}")
            
            # Create text summary
            if self.config["output_settings"]["create_summary_report"]:
                self._create_text_summary(report_data)
            
        except Exception as e:
            self.logger.error(f"Failed to generate session report: {e}")
    
    def _calculate_summary_stats(self) -> dict:
        """Calculate summary statistics from all captures"""
        if not self.results_summary:
            return {}
        
        try:
            total_apples = sum(c['apple_count'] for c in self.results_summary)
            total_grapes = sum(c['grape_count'] for c in self.results_summary)
            total_detections = sum(c['total_detections'] for c in self.results_summary)
            
            # Inference time stats
            inference_times = [c['inference_time_ms'] for c in self.results_summary]
            
            # Temperature stats from all detections
            all_fst_values = []
            all_thermal_means = []
            color_stats = {'red': [], 'yellow': [], 'green': []}
            
            for capture in self.results_summary:
                for detection in capture.get('detections', []):
                    if detection.get('fst_data', {}).get('fst') is not None:
                        all_fst_values.append(detection['fst_data']['fst'])
                    
                    if detection.get('thermal_stats', {}).get('mean') is not None:
                        all_thermal_means.append(detection['thermal_stats']['mean'])
                    
                    if detection.get('color_data'):
                        color_stats['red'].append(detection['color_data']['red_percent'])
                        color_stats['yellow'].append(detection['color_data']['yellow_percent'])
                        color_stats['green'].append(detection['color_data']['green_percent'])
            
            stats = {
                'fruit_counts': {
                    'total_apples': total_apples,
                    'total_grapes': total_grapes,
                    'total_detections': total_detections,
                    'avg_per_capture': total_detections / len(self.results_summary) if self.results_summary else 0
                },
                'performance': {
                    'avg_inference_time_ms': np.mean(inference_times) if inference_times else 0,
                    'min_inference_time_ms': np.min(inference_times) if inference_times else 0,
                    'max_inference_time_ms': np.max(inference_times) if inference_times else 0
                }
            }
            
            if all_fst_values:
                stats['fst_statistics'] = {
                    'count': len(all_fst_values),
                    'mean': np.mean(all_fst_values),
                    'std': np.std(all_fst_values),
                    'min': np.min(all_fst_values),
                    'max': np.max(all_fst_values)
                }
            
            if all_thermal_means:
                stats['thermal_statistics'] = {
                    'count': len(all_thermal_means),
                    'mean': np.mean(all_thermal_means),
                    'std': np.std(all_thermal_means),
                    'min': np.min(all_thermal_means),
                    'max': np.max(all_thermal_means)
                }
            
            if any(color_stats.values()):
                stats['color_statistics'] = {}
                for color, values in color_stats.items():
                    if values:
                        stats['color_statistics'][color] = {
                            'mean': np.mean(values),
                            'std': np.std(values),
                            'min': np.min(values),
                            'max': np.max(values)
                        }
            
            return stats
            
        except Exception as e:
            self.logger.error(f"Error calculating summary stats: {e}")
            return {}
    
    def _create_text_summary(self, report_data: dict):
        """Create human-readable text summary"""
        try:
            summary_file = os.path.join(self.data_logger.base_data_dir, f"summary_{self.session_id}.txt")
            
            with open(summary_file, 'w') as f:
                f.write("="*60 + "\n")
                f.write("SCHEDULED FRUIT ANALYSIS SESSION REPORT\n")
                f.write("="*60 + "\n")
                f.write(f"Session ID: {self.session_id}\n")
                f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
                
                # Session info
                session_info = report_data['session_info']
                f.write("SESSION SUMMARY\n")
                f.write("-"*30 + "\n")
                f.write(f"Total captures planned: {session_info['total_planned_captures']}\n")
                f.write(f"Successful captures: {session_info['successful_captures']}\n")
                f.write(f"Success rate: {session_info['success_rate']:.1f}%\n")
                f.write(f"Total session time: {session_info['total_time_seconds']:.1f} seconds\n\n")
                
                # Summary statistics
                if 'summary_statistics' in report_data:
                    stats = report_data['summary_statistics']
                    
                    if 'fruit_counts' in stats:
                        fruit_counts = stats['fruit_counts']
                        f.write("DETECTION SUMMARY\n")
                        f.write("-"*30 + "\n")
                        f.write(f"Total fruits detected: {fruit_counts['total_detections']}\n")
                        f.write(f"Apples: {fruit_counts['total_apples']}\n")
                        f.write(f"Grapes: {fruit_counts['total_grapes']}\n")
                        f.write(f"Average per capture: {fruit_counts['avg_per_capture']:.1f}\n\n")
                    
                    if 'fst_statistics' in stats:
                        fst_stats = stats['fst_statistics']
                        f.write("FST ANALYSIS\n")
                        f.write("-"*30 + "\n")
                        f.write(f"FST measurements: {fst_stats['count']}\n")
                        f.write(f"Average FST: {fst_stats['mean']:.2f}°C\n")
                        f.write(f"FST range: {fst_stats['min']:.2f}°C - {fst_stats['max']:.2f}°C\n")
                        f.write(f"Standard deviation: {fst_stats['std']:.2f}°C\n\n")
                    
                    if 'color_statistics' in stats:
                        color_stats = stats['color_statistics']
                        f.write("COLOR ANALYSIS\n")
                        f.write("-"*30 + "\n")
                        for color, data in color_stats.items():
                            f.write(f"{color.title()}: {data['mean']:.1f}% ± {data['std']:.1f}%\n")
                        f.write("\n")
                
                # Detailed capture info
                f.write("CAPTURE DETAILS\n")
                f.write("-"*30 + "\n")
                for capture in report_data['captures']:
                    f.write(f"Capture {capture['capture_number']}: {capture['timestamp']}\n")
                    f.write(f"  Detections: {capture['total_detections']} ({capture['apple_count']} apples, {capture['grape_count']} grapes)\n")
                    f.write(f"  Inference: {capture['inference_time_ms']:.1f}ms\n")
                    if capture.get('logged_image_ids'):
                        f.write(f"  Images saved: {len(capture['logged_image_ids'])}\n")
                    f.write("\n")
                
                f.write("="*60 + "\n")
            
            self.logger.info(f"✓ Text summary saved: {summary_file}")
            
        except Exception as e:
            self.logger.error(f"Failed to create text summary: {e}")
    
    def _cleanup(self):
        """Cleanup resources"""
        try:
            self.stop_event.set()
            
            if self.web_panel:
                self.web_panel.stop()
            
            if self.inference_service:
                self.inference_service.stop()
            
            if self.camera_service:
                self.camera_service.close()
            
            self.logger.info("✓ Cleanup completed")
            
        except Exception as e:
            self.logger.error(f"Error during cleanup: {e}")

def create_sample_config():
    """Create a sample configuration file in config folder"""
    config_dir = "config"
    os.makedirs(config_dir, exist_ok=True)
    
    config = {
        "capture_settings": {
            "total_captures": 5,
            "interval_seconds": 60,
            "warmup_time": 10,
            "capture_timeout": 30
        },
        "camera_settings": {
            "confidence_threshold": 0.7,
            "depth_plane": 823,
            "rgb_weight": 0.4,
            "thermal_weight": 0.6,
            "fps": 15.0,
            "resolution": "1080p"
        },
        "analysis_settings": {
            "save_images": True,
            "save_thermal_data": True,
            "create_annotated_images": True,
            "enable_fst_analysis": True,
            "enable_color_analysis": True
        },
        "output_settings": {
            "create_summary_report": True,
            "export_json": True,
            "export_csv": True,
            "cleanup_temp_files": False
        },
        "system_settings": {
            "max_processing_time": 180,
            "cpu_threshold": 85,
            "memory_threshold": 85,
            "enable_system_monitoring": True
        },
        "web_panel_settings": {
            "port": 5000,
            "enable_live_feed": True,
            "feed_fps": 10,
            "enable_remote_control": True,
            "auto_refresh_interval": 2000
        }
    }
    
    config_file = os.path.join(config_dir, "scheduled_analysis.json")
    with open(config_file, 'w') as f:
        json.dump(config, f, indent=2)
    
    print(f"✓ Sample configuration created: {config_file}")
    return config_file

def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Scheduled Fruit Analysis System with Web Control Panel")
    parser.add_argument("--config", "-c", type=str, help="Configuration file path (default: config/scheduled_analysis.json)")
    parser.add_argument("--create-config", action="store_true", help="Create sample configuration file")
    parser.add_argument("--captures", "-n", type=int, help="Number of captures (overrides config)")
    parser.add_argument("--interval", "-i", type=int, help="Interval in seconds (overrides config)")
    parser.add_argument("--port", "-p", type=int, help="Web panel port (overrides config)")
    parser.add_argument("--no-web", action="store_true", help="Disable web panel")
    parser.add_argument("--auto-start", action="store_true", help="Start analysis automatically")
    
    args = parser.parse_args()
    
    if args.create_config:
        create_sample_config()
        return
    
    # Initialize analyzer
    analyzer = ScheduledFruitAnalyzer(args.config)
    
    # Override config with command line arguments
    if args.captures:
        analyzer.config["capture_settings"]["total_captures"] = args.captures
    if args.interval:
        analyzer.config["capture_settings"]["interval_seconds"] = args.interval
    if args.port:
        analyzer.config["web_panel_settings"]["port"] = args.port
    if args.no_web:
        analyzer.config["web_panel_settings"]["enable_live_feed"] = False
        analyzer.config["web_panel_settings"]["enable_remote_control"] = False
    if args.auto_start:
        analyzer.config["auto_start"] = True
    
    # Run the analysis
    success = analyzer.run_scheduled_analysis()
    
    if success:
        print("\n🎉 Scheduled analysis completed successfully!")
        exit(0)
    else:
        print("\n❌ Scheduled analysis failed!")
        exit(1)

if __name__ == "__main__":
    main()