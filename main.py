#!/usr/bin/env python3
"""
Main script for scheduled fruit analysis with LoRa transmission
Designed to work with WittyPi scheduler - no scheduling logic included
Captures configured number of photos, applies inference, and sends data via LoRa
"""

import os
import sys
import json
import time
import logging
import traceback
import cv2
import numpy as np
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

# Add project root to Python path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

from config.settings import MODEL_CANDIDATES, LOGGING_INTERVAL_SECONDS
from services.camera_service import CameraService
from services.inference_service import InferenceService
from services.data_logger import EnhancedDataLogger
from services.lora_send_from_detection import send_detection_over_lora
from models.detection_result import FrameData
from utils.system_monitor import SystemMonitor

class ScheduledAnalysisRunner:
    """Main runner for scheduled fruit analysis with LoRa transmission"""
    
    def __init__(self):
        self.session_id = datetime.now().strftime("session_%Y%m%d_%H%M%S")
        self.setup_logging()
        
        # Create lock file to prevent LoRa conflicts
        self.lock_file = 'data/.main_py_running.lock'
        self.create_lock_file()
        
        # Configuration
        self.config = self.load_configuration()
        self.validate_configuration()
        
        # Services
        self.camera_service: Optional[CameraService] = None
        self.inference_service: Optional[InferenceService] = None
        self.data_logger: Optional[EnhancedDataLogger] = None
        self.system_monitor = SystemMonitor()
        
        # State tracking
        self.captures_completed = 0
        self.successful_transmissions = 0
        self.failed_transmissions = 0
        self.start_time = time.time()
        
    def setup_logging(self):
        """Setup logging for the session"""
        log_dir = os.path.join("data", "logs")
        os.makedirs(log_dir, exist_ok=True)
        
        log_file = os.path.join(log_dir, f"{self.session_id}.log")
        
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file),
                logging.StreamHandler(sys.stdout)
            ]
        )
        
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"=== Starting Scheduled Analysis Session: {self.session_id} ===")
        
    def create_lock_file(self):
        """Create lock file to prevent LoRa conflicts"""
        try:
            os.makedirs('data', exist_ok=True)
            with open(self.lock_file, 'w') as f:
                f.write(f"{self.session_id}\n{datetime.now().isoformat()}")
        except Exception as e:
            print(f"Warning: Could not create lock file: {e}")
    
    def remove_lock_file(self):
        """Remove lock file when session completes"""
        try:
            if os.path.exists(self.lock_file):
                os.remove(self.lock_file)
        except Exception as e:
            print(f"Warning: Could not remove lock file: {e}")
        
    def load_configuration(self) -> Dict[str, Any]:
        """Load configuration from scheduled_analysis.json"""
        config_file = os.path.join("config", "scheduled_analysis.json")
        
        try:
            with open(config_file, 'r') as f:
                config = json.load(f)
            self.logger.info(f"✓ Configuration loaded from {config_file}")
            return config
        except Exception as e:
            self.logger.error(f"❌ Failed to load configuration: {e}")
            # Fallback to default configuration
            return self.get_default_configuration()
    
    def get_default_configuration(self) -> Dict[str, Any]:
        """Get default configuration if config file is missing"""
        self.logger.warning("Using default configuration")
        return {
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
                "thermal_weight": 0.6
            },
            "analysis_settings": {
                "save_images": True,
                "save_thermal_data": True,
                "create_annotated_images": True,
                "enable_fst_analysis": True,
                "enable_color_analysis": True
            },
            "lora_settings": {
                "enable_transmission": True,
                "transmission_port": 1,
                "retry_failed": True,
                "max_retries": 3
            }
        }
    
    def validate_configuration(self):
        """Validate configuration values"""
        capture_settings = self.config.get("capture_settings", {})
        total_captures = capture_settings.get("total_captures", 5)
        
        if total_captures <= 0 or total_captures > 100:
            self.logger.warning(f"Invalid total_captures: {total_captures}, using default: 5")
            capture_settings["total_captures"] = 5
            
        self.logger.info(f"Configuration validated - will capture {capture_settings['total_captures']} images")
    
    def find_model_file(self) -> str:
        """Find available YOLO model file"""
        for model_path in MODEL_CANDIDATES:
            full_path = os.path.join(project_root, model_path)
            if os.path.exists(full_path):
                self.logger.info(f"✓ Found model: {full_path}")
                return full_path
        
        raise FileNotFoundError(f"No YOLO model found. Searched: {MODEL_CANDIDATES}")
    
    def initialize_services(self) -> bool:
        """Initialize all required services"""
        try:
            # Initialize camera service
            self.logger.info("Initializing camera service...")
            self.camera_service = CameraService(self.logger)
            if not self.camera_service.initialize():
                self.logger.error("❌ Camera service initialization failed")
                return False
            
            # Apply saved camera settings from configuration
            self.apply_camera_settings()
            
            # Initialize inference service
            self.logger.info("Initializing inference service...")
            model_path = self.find_model_file()
            self.inference_service = InferenceService(model_path, self.logger)
            if not self.inference_service.initialize():
                self.logger.error("❌ Inference service initialization failed")
                return False
            
            # Apply inference settings from configuration
            self.apply_inference_settings()
            
            # Initialize data logger
            self.logger.info("Initializing data logger...")
            session_data_dir = os.path.join("data", "exports", self.session_id)
            self.data_logger = EnhancedDataLogger(session_data_dir, self.logger)
            
            self.logger.info("✓ All services initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Service initialization failed: {e}")
            self.logger.error(traceback.format_exc())
            return False
    
    def apply_camera_settings(self):
        """Apply camera settings from configuration"""
        camera_settings = self.config.get("camera_settings", {})
        
        # Apply camera control settings if they exist in config
        if "camera_controls" in self.config:
            controls = self.config["camera_controls"]
            self.logger.info("Applying saved camera control settings...")
            
            # Apply each camera parameter
            for param, value in controls.items():
                if hasattr(self.camera_service, 'update_camera_parameter'):
                    try:
                        self.camera_service.update_camera_parameter(param, value)
                        self.logger.info(f"  {param}: {value}")
                    except Exception as e:
                        self.logger.warning(f"Failed to apply {param}: {e}")
        else:
            self.logger.info("No saved camera control settings found, using defaults")
        
        # Apply thermal alignment settings
        if "depth_plane" in camera_settings:
            self.camera_service.static_depth_plane = camera_settings["depth_plane"]
            self.logger.info(f"Depth plane set to: {camera_settings['depth_plane']}")
    
    def apply_inference_settings(self):
        """Apply inference settings from configuration"""
        camera_settings = self.config.get("camera_settings", {})
        
        if "confidence_threshold" in camera_settings:
            self.inference_service.confidence_threshold = camera_settings["confidence_threshold"]
            self.logger.info(f"Confidence threshold set to: {camera_settings['confidence_threshold']}")
    
    def capture_and_analyze_frame(self, capture_index: int) -> bool:
        """Capture and analyze a single frame with camera stabilization"""
        try:
            self.logger.info(f"📸 Capturing frame {capture_index + 1}...")
            
            # Camera stabilization: Allow camera to adjust for first capture
            if capture_index == 0:
                self.logger.info("🔄 Camera stabilization - allowing auto-adjustment...")
                # Capture and discard a few frames to let auto-exposure/white balance stabilize
                for i in range(3):
                    stabilization_frame = self.camera_service.get_frame_data(999)  # Use dummy ID
                    if stabilization_frame is not None:
                        self.logger.debug(f"  Stabilization frame {i+1}/3 captured")
                    time.sleep(0.3)  # Short delay between frames
                self.logger.info("✓ Camera stabilized for optimal color accuracy")
            
            # Get frame from camera using the correct method
            frame_data = self.camera_service.get_frame_data(capture_index)
            
            if frame_data is None:
                self.logger.error("Failed to capture frame")
                return False
            
            # Set unique frame ID
            frame_data.frame_id = f"{self.session_id}_frame_{capture_index:03d}"
            
            # Submit for inference
            if not self.inference_service.submit_frame(frame_data):
                self.logger.error("Failed to submit frame for inference")
                return False
            
            # Wait for inference results
            self.logger.info("🔍 Running inference...")
            max_wait_time = self.config.get("capture_settings", {}).get("capture_timeout", 30)
            start_wait = time.time()
            
            while time.time() - start_wait < max_wait_time:
                results = self.inference_service.get_results()
                if results:
                    self.logger.info(f"✓ Inference completed - found {len(results.detections)} detections")
                    return self.process_results(frame_data, results, capture_index)
                time.sleep(0.1)
            
            self.logger.warning("Inference timeout - saving frame without detections")
            return self.save_frame_without_detections(frame_data, capture_index)
            
        except Exception as e:
            self.logger.error(f"Frame capture/analysis failed: {e}")
            self.logger.error(traceback.format_exc())
            return False
    
    def process_results(self, frame_data: FrameData, results, capture_index: int) -> bool:
        """Process inference results and save data"""
        try:
            analysis_settings = self.config.get("analysis_settings", {})
            
            # DEBUG: Log detailed color information from detections
            self.logger.info("=== DETECTION COLOR DATA DEBUG ===")
            self.logger.info(f"Total detections: {len(results.detections)}")
            
            for i, detection in enumerate(results.detections):
                self.logger.info(f"Detection {i+1}:")
                self.logger.info(f"  Class: {detection.class_name}")
                self.logger.info(f"  Confidence: {detection.confidence:.3f}")
                self.logger.info(f"  Bbox: {detection.bbox}")
                
                # Check if detection has color data
                if hasattr(detection, 'color_data') and detection.color_data:
                    color_data = detection.color_data
                    self.logger.info(f"  Color Data Available: YES")
                    self.logger.info(f"    Red: {color_data.red_percent:.2f}%")
                    self.logger.info(f"    Green: {color_data.green_percent:.2f}%")
                    self.logger.info(f"    Yellow: {color_data.yellow_percent:.2f}%")
                    total_coverage = color_data.red_percent + color_data.green_percent + color_data.yellow_percent
                    self.logger.info(f"    Total Coverage: {total_coverage:.2f}%")
                    # Determine dominant color
                    colors = [
                        ('Red', color_data.red_percent),
                        ('Green', color_data.green_percent),
                        ('Yellow', color_data.yellow_percent)
                    ]
                    dominant_color = max(colors, key=lambda x: x[1])[0]
                    self.logger.info(f"    Dominant Color: {dominant_color}")
                else:
                    self.logger.warning(f"  Color Data Available: NO")
                    if hasattr(detection, 'color_data'):
                        self.logger.warning(f"  color_data attribute exists but is: {detection.color_data}")
                    else:
                        self.logger.warning(f"  No color_data attribute found")
                
                # Check if detection has thermal data
                if hasattr(detection, 'thermal_data') and detection.thermal_data:
                    thermal_data = detection.thermal_data
                    self.logger.info(f"  Thermal Data Available: YES")
                    self.logger.info(f"    Avg Temp: {thermal_data.get('avg_temp', 'N/A')}°C")
                    self.logger.info(f"    Max Temp: {thermal_data.get('max_temp', 'N/A')}°C")
                    self.logger.info(f"    Min Temp: {thermal_data.get('min_temp', 'N/A')}°C")
                else:
                    self.logger.warning(f"  Thermal Data Available: NO")
            
            self.logger.info("=== END DETECTION COLOR DATA DEBUG ===")
            
            # Save images if enabled
            if analysis_settings.get("save_images", True):
                # Make sure to pass the ORIGINAL RGB frame, not any processed version
                original_rgb = frame_data.rgb_frame.copy()  # Ensure we have the original
                original_thermal = frame_data.thermal_frame.copy()  # Ensure we have the original
                
                image_ids = self.data_logger.log_fruit_detection(
                    rgb_frame=original_rgb,
                    thermal_frame=original_thermal,
                    detections=results.detections
                )
                
                if not image_ids and results.detections:
                    self.logger.error("Failed to save detection data")
                    return False
                elif image_ids:
                    self.logger.info(f"✓ Saved {len(image_ids)} detection records")
            
            # Send detections via LoRa
            lora_settings = self.config.get("lora_settings", {"enable_transmission": True})
            if lora_settings.get("enable_transmission", True) and results.detections:
                self.send_detections_via_lora(results.detections, frame_data.frame_id, lora_settings)
            elif not results.detections:
                self.logger.info("No detections found - skipping LoRa transmission")
                # Save frame without detections for record keeping
                self.save_frame_without_detections(frame_data, capture_index)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Results processing failed: {e}")
            self.logger.error(traceback.format_exc())
            return False
    
    def save_frame_without_detections(self, frame_data: FrameData, capture_index: int) -> bool:
        """Save frame data when no detections are found"""
        try:
            analysis_settings = self.config.get("analysis_settings", {})
            
            if analysis_settings.get("save_images", True):
                # Create a simple filename for frames without detections
                timestamp = datetime.now()
                image_id = f"{self.session_id}_frame_{capture_index:03d}_{timestamp.strftime('%H%M%S')}"
                
                # Save just the RGB and thermal images without detections
                try:
                    # Create full path for images
                    rgb_path = os.path.join(self.data_logger.rgb_dir, f"{image_id}_rgb.jpg")
                    thermal_raw_path = os.path.join(self.data_logger.thermal_dir, f"{image_id}_thermal_raw.npy")
                    thermal_viz_path = os.path.join(self.data_logger.thermal_viz_dir, f"{image_id}_thermal_viz.jpg")
                    
                    # Save RGB image
                    cv2.imwrite(rgb_path, frame_data.rgb_frame)
                    
                    # Save thermal raw data
                    np.save(thermal_raw_path, frame_data.thermal_frame)
                    
                    # Create thermal visualization
                    thermal_normalized = cv2.normalize(frame_data.thermal_frame, None, 0, 255, cv2.NORM_MINMAX)
                    thermal_colored = cv2.applyColorMap(thermal_normalized.astype(np.uint8), cv2.COLORMAP_JET)
                    cv2.imwrite(thermal_viz_path, thermal_colored)
                    
                    self.logger.info(f"✓ Saved frame without detections: {image_id}")
                    self.logger.info(f"  RGB: {rgb_path}")
                    self.logger.info(f"  Thermal Raw: {thermal_raw_path}")
                    self.logger.info(f"  Thermal Viz: {thermal_viz_path}")
                    
                    return True
                except Exception as e:
                    self.logger.error(f"Failed to save frame without detections: {e}")
                    return False
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to save frame without detections: {e}")
            return False
    
    def send_detections_via_lora(self, detections: List, frame_id: str, lora_settings: Dict):
        """Send detection results via LoRa"""
        transmission_port = lora_settings.get("transmission_port", 1)
        max_retries = lora_settings.get("max_retries", 3)
        retry_failed = lora_settings.get("retry_failed", True)
        
        for i, detection in enumerate(detections):
            detection_id = f"{frame_id}_det_{i}"
            
            self.logger.info(f"📡 Sending detection {i+1}/{len(detections)} via LoRa...")
            
            # Try transmission with retries
            success = False
            for attempt in range(max_retries if retry_failed else 1):
                try:
                    if attempt > 0:
                        self.logger.info(f"  Retry attempt {attempt}/{max_retries-1}")
                        time.sleep(2)  # Wait before retry
                    
                    success = send_detection_over_lora(detection, detection_id, transmission_port)
                    if success:
                        self.successful_transmissions += 1
                        self.logger.info(f"✓ LoRa transmission successful")
                        break
                    
                except Exception as e:
                    self.logger.error(f"LoRa transmission error: {e}")
            
            if not success:
                self.failed_transmissions += 1
                self.logger.error(f"❌ LoRa transmission failed after {max_retries} attempts")
            
            # Small delay between transmissions
            time.sleep(1)
    
    def run_capture_session(self) -> bool:
        """Run the complete capture session"""
        capture_settings = self.config.get("capture_settings", {})
        total_captures = capture_settings.get("total_captures", 5)
        interval_seconds = capture_settings.get("interval_seconds", 60)
        warmup_time = capture_settings.get("warmup_time", 10)
        
        self.logger.info(f"🚀 Starting capture session: {total_captures} captures, {interval_seconds}s intervals")
        
        # Warmup period
        if warmup_time > 0:
            self.logger.info(f"⏱️  Warmup period: {warmup_time} seconds...")
            time.sleep(warmup_time)
        
        # Capture loop
        for i in range(total_captures):
            self.logger.info(f"\n--- Capture {i+1}/{total_captures} ---")
            
            # System health check
            if self.config.get("system_settings", {}).get("enable_system_monitoring", True):
                self.check_system_health()
            
            # Capture and analyze
            success = self.capture_and_analyze_frame(i)
            if success:
                self.captures_completed += 1
                self.logger.info(f"✓ Capture {i+1} completed successfully")
            else:
                self.logger.error(f"❌ Capture {i+1} failed")
            
            # Wait for next capture (except for last one)
            if i < total_captures - 1:
                self.logger.info(f"⏱️  Waiting {interval_seconds} seconds until next capture...")
                time.sleep(interval_seconds)
        
        return self.captures_completed > 0
    
    def check_system_health(self):
        """Check system health and log warnings if needed"""
        try:
            system_settings = self.config.get("system_settings", {})
            cpu_threshold = system_settings.get("cpu_threshold", 85)
            memory_threshold = system_settings.get("memory_threshold", 85)
            
            # Update system status and get current stats
            status = self.system_monitor.update()
            
            if status.cpu_usage > cpu_threshold:
                self.logger.warning(f"High CPU usage: {status.cpu_usage:.1f}%")
            
            if status.memory_usage > memory_threshold:
                self.logger.warning(f"High memory usage: {status.memory_usage:.1f}%")
                
        except Exception as e:
            self.logger.error(f"System health check failed: {e}")
    
    def cleanup_services(self):
        """Cleanup all services"""
        self.logger.info("🧹 Cleaning up services...")
        
        try:
            if self.inference_service:
                self.inference_service.stop()
            if self.camera_service:
                self.camera_service.close()
            # Remove lock file to allow web panel LoRa access
            self.remove_lock_file()
        except Exception as e:
            self.logger.error(f"Cleanup error: {e}")
    
    def generate_session_summary(self):
        """Generate and save session summary"""
        try:
            session_duration = time.time() - self.start_time
            
            summary = {
                "session_id": self.session_id,
                "start_time": datetime.fromtimestamp(self.start_time).isoformat(),
                "end_time": datetime.now().isoformat(),
                "duration_seconds": round(session_duration, 2),
                "captures_completed": self.captures_completed,
                "successful_transmissions": self.successful_transmissions,
                "failed_transmissions": self.failed_transmissions,
                "configuration_used": self.config
            }
            
            # Save summary
            summary_file = os.path.join("data", "exports", self.session_id, f"session_summary_{self.session_id}.json")
            os.makedirs(os.path.dirname(summary_file), exist_ok=True)
            
            with open(summary_file, 'w') as f:
                json.dump(summary, f, indent=2)
            
            self.logger.info(f"📊 Session Summary:")
            self.logger.info(f"   Duration: {session_duration:.1f}s")
            self.logger.info(f"   Captures: {self.captures_completed}")
            self.logger.info(f"   LoRa Success: {self.successful_transmissions}")
            self.logger.info(f"   LoRa Failed: {self.failed_transmissions}")
            self.logger.info(f"   Summary saved: {summary_file}")
            
        except Exception as e:
            self.logger.error(f"Failed to generate session summary: {e}")
    
    def run(self) -> bool:
        """Main execution method"""
        try:
            self.logger.info("🔧 Initializing services...")
            if not self.initialize_services():
                return False
            
            self.logger.info("📸 Running capture session...")
            success = self.run_capture_session()
            
            return success
            
        except Exception as e:
            self.logger.error(f"❌ Session failed: {e}")
            self.logger.error(traceback.format_exc())
            return False
        finally:
            self.cleanup_services()
            self.generate_session_summary()
            self.logger.info(f"=== Session Complete: {self.session_id} ===")


def main():
    """Main entry point for WittyPi scheduled execution"""
    # Ensure we're in the correct directory
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    # Run the analysis session
    runner = ScheduledAnalysisRunner()
    success = runner.run()
    
    # Exit with appropriate code for WittyPi
    exit_code = 0 if success else 1
    print(f"\nSession completed with exit code: {exit_code}")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
