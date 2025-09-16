"""
Enhanced Web Control Panel with Live Video Feed and Feed Control
Provides comprehensive camera configuration and real-time monitoring
"""
from flask import Flask, render_template, request, jsonify, Response
import threading
import json
import os
import cv2
import numpy as np
import base64
from typing import Optional, Callable, List, Dict
import logging
from datetime import datetime
import time

from models.detection_result import FruitDetection
from config.config_manager import config_manager

class EnhancedWebControlPanel:
    """Enhanced web control panel with live video feed and comprehensive controls"""
    
    def __init__(self, port: int = 5000, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        self.port = port
        self.app = Flask(__name__, template_folder='web_templates')
        self.running = False
        
        # Live feed data
        self.current_feed_data = {
            'rgb_frame': None,
            'thermal_frame': None,
            'blended_frame': None,
            'mask_frame': None,
            'detections': [],
            'system_stats': {},
            'session_info': {}
        }
        
        # Configuration and parameters
        self.camera_parameters = {
            'rgb_weight': 40.0,
            'depth_plane': 823,
            'confidence': 70.0,
            'fps': 15.0,
            # Camera Controls - match camera service defaults
            'auto_exposure': True,        # Auto exposure enabled by default
            'exposure_time': 8000,        # microseconds (8ms default)
            'iso_sensitivity': 400,       # ISO 400 default
            'auto_focus': True,           # Auto focus enabled by default
            'focus_position': 130,        # 0-255, 130 is middle range
            'auto_white_balance': True,   # Auto white balance enabled by default
            'white_balance_temperature': 4000,  # Kelvin, 4000K default
            'brightness': 0,              # -10 to 10, neutral
            'contrast': 0,                # -10 to 10, neutral
            'saturation': 0,              # -10 to 10, neutral
            'sharpness': 0,               # 0 to 4, neutral
            'anti_banding_mode': '60Hz'   # '60Hz', '50Hz', 'Off'
        }
        
        # View settings
        self.view_settings = {
            'current_view': 'blended',  # 'rgb', 'thermal', 'blended', 'mask'
            'show_detections': True,
            'show_thermal_overlay': True,
            'show_fst_data': True,
            'show_color_data': True,
            'feed_enabled': False
        }
        
        # Callback functions
        self.parameter_callbacks: Dict[str, Callable] = {}
        self.control_callbacks: Dict[str, Callable] = {}
        self.config_callbacks: Dict[str, Callable] = {}
        
        # LoRa test service
        self.lora_test_service = None
        
        # Inference service (for auto LoRa)
        self.inference_service = None
        
        # Setup Flask routes
        self._setup_routes()
    
    def initialize(self) -> bool:
        """Initialize the web control panel"""
        try:
            # Create templates directory if it doesn't exist
            templates_dir = os.path.join(os.path.dirname(__file__), 'web_templates')
            os.makedirs(templates_dir, exist_ok=True)
            
            # Create the enhanced HTML template
            self._create_enhanced_html_template(templates_dir)
            
            self.logger.info("✓ Enhanced web control panel initialized")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize enhanced web control panel: {e}")
            return False
    
    def set_inference_service(self, inference_service):
        """Set the inference service for auto LoRa functionality"""
        self.inference_service = inference_service
        self.logger.info(f"✓ Inference service connected to web panel: {inference_service is not None}")
        
        # Test the connection
        if inference_service:
            try:
                current_status = inference_service.get_auto_lora_status()
                self.logger.info(f"✓ Auto LoRa initial status: {current_status}")
            except Exception as e:
                self.logger.error(f"❌ Error testing inference service connection: {e}")
    
    def start(self) -> None:
        """Start the web server in a separate thread"""
        if self.running:
            return
            
        self.running = True
        web_thread = threading.Thread(target=self._run_server, daemon=True)
        web_thread.start()
        
        self.logger.info(f"✓ Enhanced web control panel started at http://localhost:{self.port}")
    
    def stop(self) -> None:
        """Stop the web server"""
        self.running = False
    
    def update_live_feed(self, feed_data: dict) -> None:
        """Update live feed data"""
        self.current_feed_data.update(feed_data)
    
    def register_parameter_callback(self, parameter: str, callback: Callable) -> None:
        """Register callback for parameter changes"""
        self.parameter_callbacks[parameter] = callback
    
    def register_control_callback(self, control: str, callback: Callable) -> None:
        """Register callback for control actions"""
        self.control_callbacks[control] = callback
    
    def register_config_callback(self, config_action: str, callback: Callable) -> None:
        """Register callback for configuration actions"""
        self.config_callbacks[config_action] = callback
    
    def register_camera_service(self, camera_service) -> None:
        """Register camera service for camera parameter updates"""
        self.camera_service = camera_service
        
        # Register callback for camera parameter updates
        self.parameter_callbacks['camera_parameter_update'] = self._handle_camera_parameter_update
    
    def _handle_camera_parameter_update(self, parameter: str, value) -> None:
        """Handle camera parameter updates by forwarding to camera service"""
        if hasattr(self, 'camera_service') and self.camera_service:
            try:
                success = self.camera_service.update_camera_parameter(parameter, value)
                if success:
                    self.logger.info(f"✓ Camera parameter updated: {parameter} = {value}")
                else:
                    self.logger.warning(f"Failed to update camera parameter: {parameter}")
            except Exception as e:
                self.logger.error(f"Error updating camera parameter {parameter}: {e}")
        else:
            self.logger.warning("Camera service not registered for parameter updates")
    
    def _setup_routes(self) -> None:
        """Setup Flask routes"""
        
        @self.app.route('/')
        def index():
            return render_template('enhanced_control_panel.html')
        
        @self.app.route('/api/status')
        def get_status():
            """Get current system status"""
            return jsonify({
                'camera_parameters': self.camera_parameters,
                'view_settings': self.view_settings,
                'session_info': self.current_feed_data.get('session_info', {}),
                'system_stats': self.current_feed_data.get('system_stats', {}),
                'detections': self._serialize_detections(self.current_feed_data.get('detections', [])),
                'feed_enabled': self.view_settings['feed_enabled']
            })
        
        @self.app.route('/api/video_feed')
        def video_feed():
            """Live video feed endpoint"""
            def generate_frames():
                while self.view_settings['feed_enabled']:
                    frame = self._get_current_display_frame()
                    if frame is not None:
                        # Encode frame as JPEG
                        ret, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                        if ret:
                            frame_bytes = buffer.tobytes()
                            yield (b'--frame\r\n'
                                   b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
                    time.sleep(0.1)  # 10 FPS
            
            return Response(generate_frames(),
                          mimetype='multipart/x-mixed-replace; boundary=frame')
        
        @self.app.route('/api/update_parameter', methods=['POST'])
        def update_parameter():
            """Update camera parameter"""
            data = request.get_json()
            parameter = data.get('parameter')
            value = data.get('value')
            
            if parameter in self.camera_parameters:
                self.camera_parameters[parameter] = value
                
                # Call registered callback
                if parameter in self.parameter_callbacks:
                    self.parameter_callbacks[parameter](value)
                
                return jsonify({'success': True})
            
            return jsonify({'success': False, 'error': 'Invalid parameter'})
        
        @self.app.route('/api/update_camera_parameter', methods=['POST'])
        def update_camera_parameter():
            """Update camera parameter with proper type handling"""
            data = request.get_json()
            parameter = data.get('parameter')
            value = data.get('value')
            
            if parameter in self.camera_parameters:
                # Handle different parameter types
                if parameter in ['auto_exposure', 'auto_focus', 'auto_white_balance']:
                    # Boolean parameters
                    value = bool(value)
                elif parameter in ['exposure_time', 'iso_sensitivity', 'focus_position', 'white_balance_temperature']:
                    # Integer parameters
                    value = int(value)
                elif parameter in ['brightness', 'contrast', 'saturation', 'sharpness']:
                    # Integer parameters that can be negative
                    value = int(value)
                elif parameter == 'anti_banding_mode':
                    # String parameter
                    value = str(value)
                
                self.camera_parameters[parameter] = value
                
                # Call camera service directly for camera parameters
                camera_success = False
                if hasattr(self, 'camera_service') and self.camera_service:
                    try:
                        camera_success = self.camera_service.update_camera_parameter(parameter, value)
                        if camera_success:
                            self.logger.info(f"✅ Camera parameter updated: {parameter} = {value}")
                        else:
                            self.logger.warning(f"⚠️ Camera service failed to update: {parameter}")
                    except Exception as e:
                        self.logger.error(f"❌ Camera service error for {parameter}: {e}")
                else:
                    self.logger.warning("⚠️ Camera service not available for parameter update")
                
                # Also call registered callback if available (for compatibility)
                if parameter in self.parameter_callbacks:
                    try:
                        self.parameter_callbacks[parameter](value)
                    except Exception as e:
                        self.logger.warning(f"Parameter callback error for {parameter}: {e}")
                elif 'camera_parameter_update' in self.parameter_callbacks:
                    try:
                        self.parameter_callbacks['camera_parameter_update'](parameter, value)
                    except Exception as e:
                        self.logger.warning(f"Generic camera callback error for {parameter}: {e}")
                
                # Save camera settings to configuration after successful update
                if camera_success:
                    try:
                        camera_controls = {k: v for k, v in self.camera_parameters.items() 
                                         if k in ['auto_exposure', 'exposure_time', 'iso_sensitivity', 
                                                 'auto_focus', 'focus_position', 'auto_white_balance', 
                                                 'white_balance_temperature', 'brightness', 'contrast', 
                                                 'saturation', 'sharpness', 'anti_banding_mode']}
                        config_manager.save_camera_settings(camera_controls)
                        self.logger.info(f"✅ Camera settings saved to configuration")
                    except Exception as e:
                        self.logger.error(f"❌ Failed to save camera settings: {e}")
                
                return jsonify({
                    'success': True, 
                    'parameter': parameter, 
                    'value': value,
                    'camera_updated': camera_success
                })
            
            return jsonify({'success': False, 'error': f'Invalid parameter: {parameter}'})
        
        @self.app.route('/api/apply_camera_preset', methods=['POST'])
        def apply_camera_preset():
            """Apply camera preset through camera service"""
            data = request.get_json()
            preset_name = data.get('preset_name')
            
            if hasattr(self, 'camera_service') and self.camera_service:
                try:
                    success = self.camera_service.apply_camera_preset(preset_name)
                    if success:
                        # Update web panel parameters to match camera state
                        camera_state = self.camera_service.get_camera_state()
                        for param, value in camera_state.items():
                            if param in self.camera_parameters:
                                self.camera_parameters[param] = value
                        
                        return jsonify({
                            'success': True, 
                            'preset_name': preset_name,
                            'camera_state': camera_state
                        })
                    else:
                        return jsonify({'success': False, 'error': f'Failed to apply preset: {preset_name}'})
                    
                    # Save camera settings to configuration after successful preset application
                    if success:
                        try:
                            camera_controls = {k: v for k, v in camera_state.items() 
                                             if k in ['auto_exposure', 'exposure_time', 'iso_sensitivity', 
                                                     'auto_focus', 'focus_position', 'auto_white_balance', 
                                                     'white_balance_temperature', 'brightness', 'contrast', 
                                                     'saturation', 'sharpness', 'anti_banding_mode']}
                            config_manager.save_camera_settings(camera_controls)
                            self.logger.info(f"✅ Preset {preset_name} settings saved to configuration")
                        except Exception as e:
                            self.logger.error(f"❌ Failed to save preset settings: {e}")
                            
                except Exception as e:
                    return jsonify({'success': False, 'error': f'Preset application error: {str(e)}'})
            else:
                return jsonify({'success': False, 'error': 'Camera service not available'})
        
        @self.app.route('/api/reset_camera_defaults', methods=['POST'])
        def reset_camera_defaults():
            """Reset camera to hardware defaults through camera service"""
            if hasattr(self, 'camera_service') and self.camera_service:
                try:
                    success = self.camera_service.reset_to_hardware_defaults()
                    if success:
                        # Update web panel parameters to match camera state
                        camera_state = self.camera_service.get_camera_state()
                        for param, value in camera_state.items():
                            if param in self.camera_parameters:
                                self.camera_parameters[param] = value
                        
                        # Save reset settings to configuration
                        try:
                            camera_controls = {k: v for k, v in camera_state.items() 
                                             if k in ['auto_exposure', 'exposure_time', 'iso_sensitivity', 
                                                     'auto_focus', 'focus_position', 'auto_white_balance', 
                                                     'white_balance_temperature', 'brightness', 'contrast', 
                                                     'saturation', 'sharpness', 'anti_banding_mode']}
                            config_manager.save_camera_settings(camera_controls)
                            self.logger.info(f"✅ Reset settings saved to configuration")
                        except Exception as e:
                            self.logger.error(f"❌ Failed to save reset settings: {e}")
                        
                        return jsonify({
                            'success': True,
                            'camera_state': camera_state
                        })
                    else:
                        return jsonify({'success': False, 'error': 'Failed to reset camera to defaults'})
                except Exception as e:
                    return jsonify({'success': False, 'error': f'Reset error: {str(e)}'})
            else:
                return jsonify({'success': False, 'error': 'Camera service not available'})
        
        
        @self.app.route('/api/update_view', methods=['POST'])
        def update_view():
            """Update view settings"""
            data = request.get_json()
            
            for key, value in data.items():
                if key in self.view_settings:
                    self.view_settings[key] = value
            
            return jsonify({'success': True, 'view_settings': self.view_settings})
        
        @self.app.route('/api/control_action', methods=['POST'])
        def control_action():
            """Execute control action"""
            data = request.get_json()
            action = data.get('action')
            params = data.get('params', {})
            
            self.logger.info(f"Control action received: {action} with params: {params}")
            
            # Handle LoRa test actions and auto LoRa actions
            if action.startswith('lora_') or action.startswith('auto_lora'):
                try:
                    result = self._handle_lora_action(action, params)
                    self.logger.info(f"LoRa action result: {result}")
                    return jsonify(result)
                except Exception as e:
                    self.logger.error(f"Error in LoRa action: {e}")
                    return jsonify({'success': False, 'error': str(e)})
            
            if action in self.control_callbacks:
                try:
                    result = self.control_callbacks[action](params)
                    return jsonify(result)
                except Exception as e:
                    return jsonify({'success': False, 'error': str(e)})
            
            return jsonify({'success': False, 'error': 'Unknown action'})
        
        @self.app.route('/api/toggle_feed', methods=['POST'])
        def toggle_feed():
            """Toggle live feed on/off"""
            data = request.get_json()
            enabled = data.get('enabled', False)
            
            self.view_settings['feed_enabled'] = enabled
            
            # Call control callback if registered
            if 'toggle_live_feed' in self.control_callbacks:
                self.control_callbacks['toggle_live_feed']({'enabled': enabled})
            
            return jsonify({'success': True, 'enabled': enabled})
        
        @self.app.route('/api/capture_snapshot', methods=['POST'])
        def capture_snapshot():
            """Capture current frame as snapshot"""
            frame = self._get_current_display_frame()
            if frame is not None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"snapshot_{timestamp}.jpg"
                
                # Save snapshot
                snapshot_dir = "data/snapshots"
                os.makedirs(snapshot_dir, exist_ok=True)
                filepath = os.path.join(snapshot_dir, filename)
                cv2.imwrite(filepath, frame)
                
                return jsonify({'success': True, 'filename': filename, 'path': filepath})
            
            return jsonify({'success': False, 'error': 'No frame available'})
        
        @self.app.route('/api/get_detection_details/<int:detection_id>')
        def get_detection_details(detection_id):
            """Get detailed information for a specific detection"""
            detections = self.current_feed_data.get('detections', [])
            
            if 0 <= detection_id < len(detections):
                detection = detections[detection_id]
                details = self._serialize_detection_details(detection)
                return jsonify({'success': True, 'details': details})
            
            return jsonify({'success': False, 'error': 'Detection not found'})
        
        @self.app.route('/api/debug_inference_service')
        def debug_inference_service():
            """Debug endpoint to check inference service connection"""
            return jsonify({
                'inference_service_connected': self.inference_service is not None,
                'inference_service_type': str(type(self.inference_service)) if self.inference_service else None,
                'auto_lora_status': self.inference_service.get_auto_lora_status() if self.inference_service else None
            })
    
    def _get_current_display_frame(self) -> Optional[np.ndarray]:
        """Get current frame for display based on view settings"""
        current_view = self.view_settings['current_view']
        
        frame = None
        if current_view == 'rgb' and self.current_feed_data['rgb_frame'] is not None:
            frame = self.current_feed_data['rgb_frame'].copy()
        elif current_view == 'thermal' and self.current_feed_data['thermal_frame'] is not None:
            frame = self.current_feed_data['thermal_frame'].copy()
        elif current_view == 'blended' and self.current_feed_data['blended_frame'] is not None:
            frame = self.current_feed_data['blended_frame'].copy()
        elif current_view == 'mask' and self.current_feed_data['mask_frame'] is not None:
            frame = self.current_feed_data['mask_frame'].copy()
        
        if frame is None:
            return None
        
        # Add overlays based on settings
        if self.view_settings['show_detections']:
            frame = self._add_detection_overlays(frame)
        
        # Add system info overlay
        frame = self._add_system_info_overlay(frame)
        
        return frame
    
    def _add_detection_overlays(self, frame: np.ndarray) -> np.ndarray:
        """Add detection overlays to frame"""
        detections = self.current_feed_data.get('detections', [])
        
        for i, detection in enumerate(detections):
            if hasattr(detection, 'bbox'):
                x1, y1, x2, y2 = detection.bbox
                
                # Scale to frame size
                scale_x = frame.shape[1] / 320
                scale_y = frame.shape[0] / 320
                x1, y1, x2, y2 = int(x1 * scale_x), int(y1 * scale_y), int(x2 * scale_x), int(y2 * scale_y)
                
                # Draw bounding box
                color = (0, 255, 0) if "apple" in detection.class_name.lower() else (255, 0, 255)
                cv2.rectangle(frame, (x1, y1), (x2, y2), color, 2)
                
                # Add label
                label = f"{i+1}. {detection.class_name}: {detection.confidence:.2f}"
                cv2.putText(frame, label, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
                
                # Add FST if enabled and available
                if self.view_settings['show_fst_data'] and hasattr(detection, 'fst_data') and detection.fst_data:
                    if detection.fst_data.fst is not None:
                        fst_text = f"FST: {detection.fst_data.fst:.1f}°C"
                        cv2.putText(frame, fst_text, (x1, y2 + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
                
                # Add color data if enabled and available
                if self.view_settings['show_color_data'] and hasattr(detection, 'color_data') and detection.color_data:
                    color_text = f"R:{detection.color_data.red_percent:.0f}% G:{detection.color_data.green_percent:.0f}%"
                    cv2.putText(frame, color_text, (x1, y2 + 40), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)
        
        return frame
    
    def _add_system_info_overlay(self, frame: np.ndarray) -> np.ndarray:
        """Add system information overlay"""
        height, width = frame.shape[:2]
        
        # System stats
        system_stats = self.current_feed_data.get('system_stats', {})
        session_info = self.current_feed_data.get('session_info', {})
        
        # Background for text
        overlay = frame.copy()
        cv2.rectangle(overlay, (10, 10), (300, 120), (0, 0, 0), -1)
        frame = cv2.addWeighted(frame, 0.7, overlay, 0.3, 0)
        
        # Add text
        y_pos = 30
        font = cv2.FONT_HERSHEY_SIMPLEX
        
        # Session info
        if session_info.get('session_id'):
            cv2.putText(frame, f"Session: {session_info['session_id'][-8:]}", (15, y_pos), font, 0.4, (255, 255, 255), 1)
            y_pos += 15
        
        # Detection count
        detection_count = len(self.current_feed_data.get('detections', []))
        cv2.putText(frame, f"Detections: {detection_count}", (15, y_pos), font, 0.4, (255, 255, 255), 1)
        y_pos += 15
        
        # System stats
        if system_stats.get('cpu_usage') is not None:
            cv2.putText(frame, f"CPU: {system_stats['cpu_usage']:.1f}%", (15, y_pos), font, 0.4, (255, 255, 255), 1)
            y_pos += 15
        
        if system_stats.get('memory_usage') is not None:
            cv2.putText(frame, f"Memory: {system_stats['memory_usage']:.1f}%", (15, y_pos), font, 0.4, (255, 255, 255), 1)
            y_pos += 15
        
        # Camera parameters
        cv2.putText(frame, f"RGB: {self.camera_parameters['rgb_weight']:.0f}%", (15, y_pos), font, 0.4, (255, 255, 255), 1)
        y_pos += 15
        
        cv2.putText(frame, f"Conf: {self.camera_parameters['confidence']:.0f}%", (15, y_pos), font, 0.4, (255, 255, 255), 1)
        
        return frame
    
    def _serialize_detections(self, detections: list) -> list:
        """Serialize detections for JSON response"""
        serialized = []
        
        for i, detection in enumerate(detections):
            det_data = {
                'index': i,
                'class_name': detection.class_name if hasattr(detection, 'class_name') else 'unknown',
                'confidence': float(detection.confidence) if hasattr(detection, 'confidence') else 0.0
            }
            
            if hasattr(detection, 'bbox'):
                det_data['bbox'] = list(detection.bbox)
            
            if hasattr(detection, 'thermal_stats') and detection.thermal_stats:
                det_data['thermal_stats'] = {
                    'min': float(detection.thermal_stats.min),
                    'max': float(detection.thermal_stats.max),
                    'mean': float(detection.thermal_stats.mean),
                    'std': float(detection.thermal_stats.std)
                }
            
            if hasattr(detection, 'fst_data') and detection.fst_data:
                det_data['fst_data'] = {
                    'fst': float(detection.fst_data.fst) if detection.fst_data.fst is not None else None
                }
            
            if hasattr(detection, 'color_data') and detection.color_data:
                det_data['color_data'] = {
                    'red_percent': float(detection.color_data.red_percent),
                    'yellow_percent': float(detection.color_data.yellow_percent),
                    'green_percent': float(detection.color_data.green_percent)
                }
            
            serialized.append(det_data)
        
        return serialized
    
    def _serialize_detection_details(self, detection) -> dict:
        """Serialize detailed detection information"""
        details = {
            'class_name': detection.class_name if hasattr(detection, 'class_name') else 'unknown',
            'confidence': float(detection.confidence) if hasattr(detection, 'confidence') else 0.0
        }
        
        if hasattr(detection, 'bbox'):
            details['bbox'] = list(detection.bbox)
        
        if hasattr(detection, 'thermal_stats') and detection.thermal_stats:
            details['thermal_stats'] = {
                'min': float(detection.thermal_stats.min),
                'max': float(detection.thermal_stats.max),
                'mean': float(detection.thermal_stats.mean),
                'std': float(detection.thermal_stats.std),
                'count': int(detection.thermal_stats.count)
            }
        
        if hasattr(detection, 'fst_data') and detection.fst_data:
            details['fst_data'] = {
                'fst': float(detection.fst_data.fst) if detection.fst_data.fst is not None else None,
                'min_temp': float(detection.fst_data.min_temp) if detection.fst_data.min_temp is not None else None,
                'max_temp': float(detection.fst_data.max_temp) if detection.fst_data.max_temp is not None else None
            }
        
        if hasattr(detection, 'color_data') and detection.color_data:
            details['color_data'] = {
                'red_percent': float(detection.color_data.red_percent),
                'yellow_percent': float(detection.color_data.yellow_percent),
                'green_percent': float(detection.color_data.green_percent)
            }
        
        return details
    
    def _handle_lora_action(self, action: str, params: dict) -> dict:
        """Handle LoRa testing actions"""
        try:
            # Check if main.py (scheduled analysis) is running using lock file
            import os
            lock_file = 'data/.main_py_running.lock'
            
            if os.path.exists(lock_file):
                try:
                    # Check if lock file is recent (within last 5 minutes)
                    import time
                    lock_age = time.time() - os.path.getmtime(lock_file)
                    if lock_age < 300:  # 5 minutes
                        return {
                            'success': False,
                            'message': 'LoRa unavailable: Scheduled analysis (main.py) is running. Please wait for it to complete.',
                            'status': 'busy'
                        }
                    else:
                        # Remove stale lock file
                        os.remove(lock_file)
                except (OSError, ValueError):
                    # If we can't check the lock file, allow LoRa access
                    pass
            
            # Initialize LoRa test service if not already done
            if self.lora_test_service is None:
                try:
                    from services.lora_test_service import LoRaTestService
                    self.lora_test_service = LoRaTestService(self.logger)
                except ImportError as e:
                    return {
                        'success': False,
                        'message': f'LoRa test service not available: {e}',
                        'status': 'unavailable'
                    }
            
            # Route to appropriate test method
            if action == 'lora_test_serial':
                return self.lora_test_service.test_serial_connection()
            elif action == 'lora_test_init':
                return self.lora_test_service.test_lora_initialization()
            elif action == 'lora_test_join':
                return self.lora_test_service.test_network_join()
            elif action == 'lora_test_complete':
                data_type = params.get('data_type', 'basic')
                return self.lora_test_service.test_complete_transmission(data_type)
            elif action == 'lora_get_status':
                status = self.lora_test_service.get_status()
                return {'success': True, **status}
            elif action == 'lora_send_dummy':
                data_type = params.get('data_type', 'basic')
                custom_data = params.get('custom_data', '')
                return self.lora_test_service.send_dummy_data(data_type, custom_data)
            elif action == 'lora_send_detection':
                detection_data = params.get('detection_data', {})
                return self.lora_test_service.send_detection_data_manual(detection_data)
            elif action == 'auto_lora_toggle':
                enabled = params.get('enabled', False)
                self.logger.info(f"Auto LoRa toggle request: enabled={enabled}, inference_service={self.inference_service is not None}")
                
                if self.inference_service:
                    try:
                        self.inference_service.set_auto_lora(enabled)
                        return {
                            'success': True,
                            'message': f'Auto LoRa transmission {"enabled" if enabled else "disabled"}',
                            'enabled': enabled
                        }
                    except Exception as e:
                        self.logger.error(f"Error setting auto LoRa: {e}")
                        return {
                            'success': False,
                            'message': f'Error setting auto LoRa: {str(e)}',
                            'status': 'error'
                        }
                else:
                    self.logger.warning("Inference service not available for auto LoRa toggle")
                    return {
                        'success': False,
                        'message': 'Inference service not available',
                        'status': 'error'
                    }
            elif action == 'auto_lora_status':
                self.logger.info(f"Auto LoRa status request: inference_service={self.inference_service is not None}")
                
                if self.inference_service:
                    try:
                        enabled = self.inference_service.get_auto_lora_status()
                        return {
                            'success': True,
                            'enabled': enabled,
                            'message': f'Auto LoRa is {"enabled" if enabled else "disabled"}'
                        }
                    except Exception as e:
                        self.logger.error(f"Error getting auto LoRa status: {e}")
                        return {
                            'success': False,
                            'message': f'Error getting auto LoRa status: {str(e)}',
                            'status': 'error'
                        }
                else:
                    self.logger.warning("Inference service not available for auto LoRa status")
                    return {
                        'success': False,
                        'message': 'Inference service not available',
                        'status': 'error'
                    }
            else:
                return {
                    'success': False,
                    'message': f'Unknown LoRa action: {action}',
                    'status': 'error'
                }
                
        except Exception as e:
            self.logger.error(f"LoRa action error: {e}")
            return {
                'success': False,
                'message': f'LoRa action failed: {str(e)}',
                'status': 'error'
            }
    
    def _run_server(self) -> None:
        """Run the Flask server"""
        try:
            # Get the actual IP address
            import socket
            hostname = socket.gethostname()
            local_ip = socket.gethostbyname(hostname)
            
            self.logger.info(f"Starting enhanced web server...")
            self.logger.info(f"Local access: http://localhost:{self.port}")
            self.logger.info(f"Remote access: http://{local_ip}:{self.port}")
            
            self.app.run(host='0.0.0.0', port=self.port, debug=False, use_reloader=False, threaded=True)
        except Exception as e:
            self.logger.error(f"Enhanced web server error: {e}")
    
    def _create_enhanced_html_template(self, templates_dir: str) -> None:
        """Create the enhanced HTML template with live feed and complete interface"""
        template_path = os.path.join(templates_dir, 'enhanced_control_panel.html')
        
        html_content = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Enhanced Thermal Fruit Analysis Control Panel</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            color: #333;
        }
        
        .container {
            display: grid;
            grid-template-columns: 1fr 400px;
            grid-template-rows: auto 1fr;
            height: 100vh;
            gap: 20px;
            padding: 20px;
        }
        
        .header {
            grid-column: 1 / -1;
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(10px);
            border-radius: 15px;
            padding: 20px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
            text-align: center;
        }
        
        .header h1 {
            color: #2c3e50;
            margin-bottom: 10px;
            font-size: 2em;
        }
        
        .status-bar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 20px;
            margin-top: 15px;
        }
        
        .status-item {
            background: #3498db;
            color: white;
            padding: 8px 16px;
            border-radius: 20px;
            font-weight: 500;
            font-size: 0.9em;
        }
        
        .main-view {
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(10px);
            border-radius: 15px;
            padding: 20px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
            display: flex;
            flex-direction: column;
        }
        
        .video-container {
            flex: 1;
            background: #000;
            border-radius: 10px;
            position: relative;
            overflow: hidden;
            min-height: 400px;
        }
        
        .video-feed {
            width: 100%;
            height: 100%;
            object-fit: contain;
        }
        
        .video-overlay {
            position: absolute;
            top: 10px;
            right: 10px;
            background: rgba(0, 0, 0, 0.7);
            color: white;
            padding: 10px;
            border-radius: 5px;
            font-size: 0.9em;
        }
        
        .view-controls {
            display: flex;
            gap: 10px;
            margin-top: 15px;
            flex-wrap: wrap;
        }
        
        .view-btn {
            padding: 10px 20px;
            border: none;
            border-radius: 8px;
            background: #3498db;
            color: white;
            cursor: pointer;
            font-weight: 500;
            transition: all 0.3s ease;
        }
        
        .view-btn:hover {
            background: #2980b9;
            transform: translateY(-2px);
        }
        
        .view-btn.active {
            background: #e74c3c;
        }
        
        .control-panel {
            background: rgba(255, 255, 255, 0.95);
            backdrop-filter: blur(10px);
            border-radius: 15px;
            padding: 20px;
            box-shadow: 0 8px 32px rgba(0, 0, 0, 0.1);
            overflow-y: auto;
        }
        
        .panel-section {
            margin-bottom: 25px;
            background: #f8f9fa;
            border-radius: 10px;
            padding: 15px;
            border-left: 4px solid #3498db;
        }
        
        .panel-section h3 {
            color: #2c3e50;
            margin-bottom: 15px;
            font-size: 1.1em;
            display: flex;
            align-items: center;
            gap: 8px;
        }
        
        .control-group {
            margin-bottom: 15px;
        }
        
        .control-group label {
            display: block;
            margin-bottom: 5px;
            font-weight: 500;
            color: #34495e;
        }
        
        .slider-container {
            display: flex;
            align-items: center;
            gap: 10px;
        }
        
        .slider {
            flex: 1;
            height: 6px;
            border-radius: 3px;
            background: #ddd;
            outline: none;
            -webkit-appearance: none;
        }
        
        .slider::-webkit-slider-thumb {
            -webkit-appearance: none;
            appearance: none;
            width: 20px;
            height: 20px;
            border-radius: 50%;
            background: #3498db;
            cursor: pointer;
        }
        
        .slider::-moz-range-thumb {
            width: 20px;
            height: 20px;
            border-radius: 50%;
            background: #3498db;
            cursor: pointer;
            border: none;
        }
        
        .slider-value {
            min-width: 60px;
            text-align: center;
            font-weight: bold;
            color: #2c3e50;
        }
        
        .btn {
            padding: 10px 20px;
            border: none;
            border-radius: 8px;
            font-weight: 500;
            cursor: pointer;
            transition: all 0.3s ease;
            margin: 5px;
        }
        
        .btn-primary {
            background: #3498db;
            color: white;
        }
        
        .btn-success {
            background: #27ae60;
            color: white;
        }
        
        .btn-danger {
            background: #e74c3c;
            color: white;
        }
        
        .btn-warning {
            background: #f39c12;
            color: white;
        }
        
        .btn:hover {
            transform: translateY(-2px);
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
        }
        
        .detection-list {
            max-height: 200px;
            overflow-y: auto;
            border: 1px solid #ddd;
            border-radius: 5px;
            padding: 10px;
        }
        
        .detection-item {
            background: white;
            border: 1px solid #eee;
            border-radius: 5px;
            padding: 10px;
            margin-bottom: 10px;
            cursor: pointer;
            transition: all 0.3s ease;
        }
        
        .detection-item:hover {
            background: #f8f9fa;
            border-color: #3498db;
        }
        
        .detection-item.selected {
            background: #e3f2fd;
            border-color: #3498db;
        }
        
        .switch {
            position: relative;
            display: inline-block;
            width: 50px;
            height: 24px;
        }
        
        .switch input {
            opacity: 0;
            width: 0;
            height: 0;
        }
        
        .switch-slider {
            position: absolute;
            cursor: pointer;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background-color: #ccc;
            transition: .4s;
            border-radius: 24px;
        }
        
        .switch-slider:before {
            position: absolute;
            content: "";
            height: 18px;
            width: 18px;
            left: 3px;
            bottom: 3px;
            background-color: white;
            transition: .4s;
            border-radius: 50%;
        }
        
        input:checked + .switch-slider {
            background-color: #3498db;
        }
        
        input:checked + .switch-slider:before {
            transform: translateX(26px);
        }
        
        .system-stats {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 10px;
        }
        
        .stat-item {
            background: white;
            padding: 10px;
            border-radius: 5px;
            text-align: center;
            border-left: 3px solid #3498db;
        }
        
        .stat-value {
            font-size: 1.2em;
            font-weight: bold;
            color: #2c3e50;
        }
        
        .stat-label {
            font-size: 0.9em;
            color: #7f8c8d;
            margin-top: 5px;
        }
        
        @keyframes pulse {
            0% { opacity: 1; }
            50% { opacity: 0.5; }
            100% { opacity: 1; }
        }
        
        .recording {
            animation: pulse 1s infinite;
        }
        
        .feed-placeholder {
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100%;
            color: #7f8c8d;
            font-size: 1.2em;
            text-align: center;
        }
        
        /* Mobile responsive */
        @media (max-width: 768px) {
            .container {
                grid-template-columns: 1fr;
                grid-template-rows: auto auto 1fr;
                height: auto;
                min-height: 100vh;
            }
            
            .control-panel {
                max-height: 400px;
            }
            
            .view-controls {
                justify-content: center;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🍎 Thermal Fruit Analysis Control Panel 🌡️</h1>
            <div class="status-bar">
                <div class="status-item" id="sessionStatus">Session: Not Started</div>
                <div class="status-item" id="cameraStatus">Camera: Disconnected</div>
                <div class="status-item" id="detectionStatus">Detections: 0</div>
                <div class="status-item" id="feedStatus">Feed: Disabled</div>
            </div>
        </div>
        
        <div class="main-view">
            <div class="video-container">
                <img id="videoFeed" class="video-feed" src="" alt="Video Feed" style="display: none;">
                <div id="feedPlaceholder" class="feed-placeholder">
                    <div>
                        <h3>Live Video Feed</h3>
                        <p>Enable live feed to view camera stream</p>
                        <button class="btn btn-success" onclick="toggleVideoFeed()">🟢 Enable Feed</button>
                    </div>
                </div>
                <div class="video-overlay" id="videoOverlay" style="display: none;">
                    <div>View: <span id="currentView">Blended</span></div>
                    <div>FPS: <span id="feedFPS">--</span></div>
                </div>
            </div>
            
            <div class="view-controls">
                <button class="view-btn" onclick="changeView('rgb')">RGB</button>
                <button class="view-btn" onclick="changeView('thermal')">Thermal</button>
                <button class="view-btn active" onclick="changeView('blended')">Blended</button>
                <button class="view-btn" onclick="changeView('mask')">Mask</button>
                <button class="btn btn-success" onclick="captureSnapshot()">📷 Snapshot</button>
                <button class="btn btn-warning" onclick="singleCapture()">🔄 Single Capture</button>
                <button class="btn btn-danger" id="feedToggleBtn" onclick="toggleVideoFeed()">🔴 Disable Feed</button>
            </div>
        </div>
        
        <div class="control-panel">
            <!-- Camera Settings -->
            <div class="panel-section">
                <h3>📹 Camera Settings</h3>
                
                <div class="control-group">
                    <label>RGB Weight (%)</label>
                    <div class="slider-container">
                        <input type="range" class="slider" id="rgbWeight" min="0" max="100" value="40" 
                               oninput="updateParameter('rgb_weight', this.value)">
                        <span class="slider-value" id="rgbWeightValue">40</span>
                    </div>
                </div>
                
                <div class="control-group">
                    <label>Depth Plane (mm)</label>
                    <div class="slider-container">
                        <input type="range" class="slider" id="depthPlane" min="0" max="2000" value="823"
                               oninput="updateParameter('depth_plane', this.value)">
                        <span class="slider-value" id="depthPlaneValue">823</span>
                    </div>
                </div>
                
                <div class="control-group">
                    <label>Confidence (%)</label>
                    <div class="slider-container">
                        <input type="range" class="slider" id="confidence" min="0" max="100" value="70"
                               oninput="updateParameter('confidence', this.value)">
                        <span class="slider-value" id="confidenceValue">70</span>
                    </div>
                </div>
                
                <div class="control-group">
                    <label>FPS</label>
                    <div class="slider-container">
                        <input type="range" class="slider" id="fps" min="1" max="30" value="15"
                               oninput="updateParameter('fps', this.value)">
                        <span class="slider-value" id="fpsValue">15</span>
                    </div>
                </div>
                
                <!-- Advanced Camera Controls -->
                <div style="border-top: 1px solid #e0e0e0; margin: 15px 0; padding-top: 15px;">
                    <h4 style="margin-bottom: 10px; font-size: 0.9em; color: #2c3e50;">📷 Camera Controls</h4>
                    
                    <!-- Auto/Manual Mode Toggles -->
                    <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px; margin-bottom: 15px;">
                        <label style="display: flex; align-items: center; gap: 5px; font-size: 0.8em;">
                            <input type="checkbox" id="autoExposure" checked onchange="updateParameter('auto_exposure', this.checked)">
                            Auto Exposure
                        </label>
                        <label style="display: flex; align-items: center; gap: 5px; font-size: 0.8em;">
                            <input type="checkbox" id="autoWhiteBalance" checked onchange="updateParameter('auto_white_balance', this.checked)">
                            Auto WB
                        </label>
                        <label style="display: flex; align-items: center; gap: 5px; font-size: 0.8em;">
                            <input type="checkbox" id="autoFocus" onchange="updateParameter('auto_focus', this.checked)">
                            Auto Focus
                        </label>
                    </div>
                    
                    <!-- Exposure Controls -->
                    <div class="control-group">
                        <label>Exposure Time (μs)</label>
                        <div class="slider-container">
                            <input type="range" class="slider" id="exposureTime" min="1" max="33000" value="20000"
                                   oninput="updateParameter('exposure_time', this.value)">
                            <span class="slider-value" id="exposureTimeValue">20000</span>
                        </div>
                    </div>
                    
                    <div class="control-group">
                        <label>ISO Sensitivity</label>
                        <div class="slider-container">
                            <input type="range" class="slider" id="isoSensitivity" min="100" max="1600" value="200"
                                   oninput="updateParameter('iso_sensitivity', this.value)">
                            <span class="slider-value" id="isoSensitivityValue">200</span>
                        </div>
                    </div>
                    
                    <!-- Focus Control -->
                    <div class="control-group">
                        <label>Focus Position</label>
                        <div class="slider-container">
                            <input type="range" class="slider" id="focusPosition" min="0" max="255" value="130"
                                   oninput="updateParameter('focus_position', this.value)">
                            <span class="slider-value" id="focusPositionValue">130</span>
                        </div>
                    </div>
                    
                    <!-- White Balance -->
                    <div class="control-group">
                        <label>White Balance (K)</label>
                        <div class="slider-container">
                            <input type="range" class="slider" id="whiteBalance" min="2000" max="7000" value="4000"
                                   oninput="updateParameter('white_balance_temperature', this.value)">
                            <span class="slider-value" id="whiteBalanceValue">4000</span>
                        </div>
                    </div>
                    
                    <!-- Image Quality Controls -->
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px;">
                        <div class="control-group">
                            <label>Brightness</label>
                            <div class="slider-container">
                                <input type="range" class="slider" id="brightness" min="-10" max="10" value="0"
                                       oninput="updateParameter('brightness', this.value)">
                                <span class="slider-value" id="brightnessValue">0</span>
                            </div>
                        </div>
                        
                        <div class="control-group">
                            <label>Contrast</label>
                            <div class="slider-container">
                                <input type="range" class="slider" id="contrast" min="-10" max="10" value="0"
                                       oninput="updateParameter('contrast', this.value)">
                                <span class="slider-value" id="contrastValue">0</span>
                            </div>
                        </div>
                        
                        <div class="control-group">
                            <label>Saturation</label>
                            <div class="slider-container">
                                <input type="range" class="slider" id="saturation" min="-10" max="10" value="0"
                                       oninput="updateParameter('saturation', this.value)">
                                <span class="slider-value" id="saturationValue">0</span>
                            </div>
                        </div>
                        
                        <div class="control-group">
                            <label>Sharpness</label>
                            <div class="slider-container">
                                <input type="range" class="slider" id="sharpness" min="0" max="4" value="0"
                                       oninput="updateParameter('sharpness', this.value)">
                                <span class="slider-value" id="sharpnessValue">0</span>
                            </div>
                        </div>
                    </div>
                    
                    <!-- Anti-Banding -->
                    <div class="control-group">
                        <label>Anti-Banding Mode</label>
                        <select id="antiBandingMode" onchange="updateParameter('anti_banding_mode', this.value)" style="width: 100%; padding: 5px; border: 1px solid #ddd; border-radius: 3px;">
                            <option value="0">Off</option>
                            <option value="1" selected>50Hz</option>
                            <option value="2">60Hz</option>
                            <option value="3">Auto</option>
                        </select>
                    </div>
                    
                    <!-- Camera Control Buttons -->
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 10px;">
                        <button class="btn btn-secondary" onclick="resetCameraControls()" style="font-size: 0.8em; padding: 6px;">🔄 Reset</button>
                        <button class="btn btn-warning" onclick="applyCameraPreset('sunlight')" style="font-size: 0.8em; padding: 6px;">🌞 Sunlight</button>
                        <button class="btn btn-info" onclick="applyCameraPreset('outdoor')" style="font-size: 0.8em; padding: 6px;">☀️ Outdoor</button>
                        <button class="btn btn-info" onclick="applyCameraPreset('indoor')" style="font-size: 0.8em; padding: 6px;">🏠 Indoor</button>
                        <button class="btn btn-info" onclick="applyCameraPreset('lowlight')" style="font-size: 0.8em; padding: 6px;">🌙 Low Light</button>
                    </div>
                </div>
            </div>
            
            <!-- Display Settings -->
            <div class="panel-section">
                <h3>🖥️ Display Settings</h3>
                
                <div class="control-group">
                    <label style="display: flex; align-items: center; gap: 10px;">
                        Show Detections
                        <label class="switch">
                            <input type="checkbox" id="showDetections" checked onchange="updateViewSetting('show_detections', this.checked)">
                            <span class="switch-slider"></span>
                        </label>
                    </label>
                </div>
                
                <div class="control-group">
                    <label style="display: flex; align-items: center; gap: 10px;">
                        Show FST Data
                        <label class="switch">
                            <input type="checkbox" id="showFST" checked onchange="updateViewSetting('show_fst_data', this.checked)">
                            <span class="switch-slider"></span>
                        </label>
                    </label>
                </div>
                
                <div class="control-group">
                    <label style="display: flex; align-items: center; gap: 10px;">
                        Show Color Data
                        <label class="switch">
                            <input type="checkbox" id="showColor" checked onchange="updateViewSetting('show_color_data', this.checked)">
                            <span class="switch-slider"></span>
                        </label>
                    </label>
                </div>
            </div>
            
            <!-- Analysis Control -->
            <div class="panel-section">
                <h3>🔬 Analysis Control</h3>
                
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px;">
                    <button class="btn btn-success" onclick="startAnalysis()">▶️ Start</button>
                    <button class="btn btn-danger" onclick="stopAnalysis()">⏹️ Stop</button>
                    <button class="btn btn-warning" onclick="pauseAnalysis()">⏸️ Pause</button>
                    <button class="btn btn-primary" onclick="resumeAnalysis()">▶️ Resume</button>
                </div>
                
                <div class="control-group" style="margin-top: 15px;">
                    <label>Captures</label>
                    <input type="number" id="totalCaptures" value="5" min="1" max="100" 
                           style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 5px;">
                </div>
                
                <div class="control-group">
                    <label>Interval (seconds)</label>
                    <input type="number" id="captureInterval" value="60" min="1" max="3600"
                           style="width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 5px;">
                </div>
            </div>
            
            <!-- System Stats -->
            <div class="panel-section">
                <h3>📊 System Stats</h3>
                <div class="system-stats">
                    <div class="stat-item">
                        <div class="stat-value" id="cpuUsage">--</div>
                        <div class="stat-label">CPU %</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value" id="memoryUsage">--</div>
                        <div class="stat-label">Memory %</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value" id="systemTemp">--</div>
                        <div class="stat-label">Temp °C</div>
                    </div>
                    <div class="stat-item">
                        <div class="stat-value" id="thermalRange">--</div>
                        <div class="stat-label">Thermal Range</div>
                    </div>
                </div>
            </div>
            
            <!-- Detections -->
            <div class="panel-section">
                <h3>🎯 Current Detections</h3>
                <div class="detection-list" id="detectionList">
                    <div style="text-align: center; color: #7f8c8d; padding: 20px;">
                        No detections available
                    </div>
                </div>
            </div>
            
            <!-- LoRa Testing -->
            <div class="panel-section">
                <h3>📡 LoRa Testing</h3>
                
                <!-- Connection Status -->
                <div class="control-group">
                    <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 10px;">
                        <span>Status:</span>
                        <span id="loraStatus" style="padding: 4px 8px; border-radius: 12px; font-size: 0.8em; background: #95a5a6; color: white;">Disconnected</span>
                    </div>
                </div>
                
                <!-- Basic Connection Tests -->
                <div style="margin-bottom: 15px;">
                    <h4 style="margin-bottom: 8px; font-size: 0.9em; color: #2c3e50;">Connection Tests</h4>
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px;">
                        <button class="btn btn-info" onclick="testSerialConnection()" style="font-size: 0.8em; padding: 6px 8px;">🔌 Serial Test</button>
                        <button class="btn btn-info" onclick="testLoRaInit()" style="font-size: 0.8em; padding: 6px 8px;">⚙️ Init Test</button>
                        <button class="btn btn-warning" onclick="testNetworkJoin()" style="font-size: 0.8em; padding: 6px 8px;">🌐 Join Test</button>
                        <button class="btn btn-primary" onclick="getLoRaStatus()" style="font-size: 0.8em; padding: 6px 8px;">📊 Status</button>
                    </div>
                </div>
                
                <!-- Dummy Data Tests -->
                <div style="margin-bottom: 15px;">
                    <h4 style="margin-bottom: 8px; font-size: 0.9em; color: #2c3e50;">Data Transmission Tests</h4>
                    <div style="margin-bottom: 8px;">
                        <button class="btn btn-primary" onclick="testCompleteTransmission()" style="width: 100%; font-size: 0.8em; padding: 8px; margin-bottom: 5px;">🔄 Complete Test (Recommended)</button>
                    </div>
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px;">
                        <button class="btn btn-success" onclick="sendDummyData('fst_test')" style="font-size: 0.8em; padding: 6px 8px;">🌡️ FST Test</button>
                        <button class="btn btn-success" onclick="sendDummyData('color_test')" style="font-size: 0.8em; padding: 6px 8px;">🎨 Color Test</button>
                        <button class="btn btn-success" onclick="sendDummyData('full_test')" style="font-size: 0.8em; padding: 6px 8px;">🔬 Full Test</button>
                        <button class="btn btn-success" onclick="sendDummyData('basic')" style="font-size: 0.8em; padding: 6px 8px;">📤 Basic Test</button>
                    </div>
                </div>
                
                <!-- Manual Detection Data -->
                <div style="margin-bottom: 15px;">
                    <h4 style="margin-bottom: 8px; font-size: 0.9em; color: #2c3e50;">Manual Detection Data</h4>
                    <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 5px; margin-bottom: 8px;">
                        <input type="text" id="manualClassName" placeholder="Class (e.g., apple)" style="padding: 4px; border: 1px solid #ddd; border-radius: 3px; font-size: 0.8em;">
                        <input type="number" id="manualConfidence" placeholder="Confidence" min="0" max="100" value="85" style="padding: 4px; border: 1px solid #ddd; border-radius: 3px; font-size: 0.8em;">
                        <input type="number" id="manualFST" placeholder="FST °C" step="0.1" value="18.5" style="padding: 4px; border: 1px solid #ddd; border-radius: 3px; font-size: 0.8em;">
                        <input type="number" id="manualRed" placeholder="Red %" min="0" max="100" value="45" style="padding: 4px; border: 1px solid #ddd; border-radius: 3px; font-size: 0.8em;">
                        <input type="number" id="manualYellow" placeholder="Yellow %" min="0" max="100" value="35" style="padding: 4px; border: 1px solid #ddd; border-radius: 3px; font-size: 0.8em;">
                        <input type="number" id="manualGreen" placeholder="Green %" min="0" max="100" value="20" style="padding: 4px; border: 1px solid #ddd; border-radius: 3px; font-size: 0.8em;">
                    </div>
                    <button class="btn btn-primary" onclick="sendManualDetectionData()" style="width: 100%; font-size: 0.8em; padding: 6px;">📡 Send Manual Data</button>
                </div>
                
                <!-- Automatic LoRa Transmission -->
                <div style="margin-bottom: 15px; border-top: 1px solid #e0e0e0; padding-top: 15px;">
                    <h4 style="margin-bottom: 8px; font-size: 0.9em; color: #2c3e50;">🤖 Automatic Transmission</h4>
                    <div style="display: flex; align-items: center; gap: 10px; margin-bottom: 10px;">
                        <span style="font-size: 0.8em;">Auto LoRa:</span>
                        <label class="switch">
                            <input type="checkbox" id="autoLoraToggle" onchange="toggleAutoLora()">
                            <span class="switch-slider"></span>
                        </label>
                        <span id="autoLoraStatus" style="font-size: 0.8em; color: #7f8c8d;">Disabled</span>
                    </div>
                    <div style="font-size: 0.7em; color: #6c757d; line-height: 1.3;">
                        When enabled, LoRa transmission will automatically send FST and color data for each detected fruit during live detection.
                    </div>
                </div>
                
                <!-- Custom Data -->
                <div style="margin-bottom: 15px;">
                    <h4 style="margin-bottom: 8px; font-size: 0.9em; color: #2c3e50;">Custom Payload</h4>
                    <textarea id="customPayload" placeholder="Enter custom payload (e.g., TEST123,apple,85,15.2,18.5,22.1,18.7,45.2,35.8,19.0)" 
                              style="width: 100%; height: 60px; padding: 6px; border: 1px solid #ddd; border-radius: 3px; font-size: 0.8em; resize: vertical;"></textarea>
                    <button class="btn btn-secondary" onclick="sendCustomData()" style="width: 100%; margin-top: 5px; font-size: 0.8em; padding: 6px;">📤 Send Custom</button>
                </div>
                
                <!-- Test Results -->
                <div id="loraTestResults" style="max-height: 150px; overflow-y: auto; background: #f8f9fa; border: 1px solid #dee2e6; border-radius: 5px; padding: 8px; font-size: 0.8em; margin-top: 10px;">
                    <div style="color: #6c757d; text-align: center;">Test results will appear here...</div>
                </div>
            </div>
            
            <!-- Configuration -->
            <div class="panel-section">
                <h3>⚙️ Configuration</h3>
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px;">
                    <button class="btn btn-primary" onclick="saveConfig()">💾 Save</button>
                    <button class="btn btn-warning" onclick="loadConfig()">📁 Load</button>
                </div>
            </div>
        </div>
    </div>

    <script>
        let feedEnabled = false;
        let currentView = 'blended';
        let feedUpdateInterval;
        
        // Update status every 2 seconds
        setInterval(updateStatus, 2000);
        updateStatus();
        
        function updateStatus() {
            fetch('/api/status')
                .then(response => response.json())
                .then(data => {
                    // Update status bar
                    document.getElementById('sessionStatus').textContent = 
                        `Session: ${data.session_info?.session_id || 'Not Started'}`;
                    
                    document.getElementById('cameraStatus').textContent = 
                        `Camera: ${data.system_stats?.camera_connected ? 'Connected' : 'Disconnected'}`;
                    
                    document.getElementById('detectionStatus').textContent = 
                        `Detections: ${data.detections?.length || 0}`;
                    
                    document.getElementById('feedStatus').textContent = 
                        `Feed: ${data.feed_enabled ? 'Enabled' : 'Disabled'}`;
                    
                    // Update controls
                    if (data.camera_parameters) {
                        document.getElementById('rgbWeight').value = data.camera_parameters.rgb_weight;
                        document.getElementById('rgbWeightValue').textContent = data.camera_parameters.rgb_weight;
                        document.getElementById('depthPlane').value = data.camera_parameters.depth_plane;
                        document.getElementById('depthPlaneValue').textContent = data.camera_parameters.depth_plane;
                        document.getElementById('confidence').value = data.camera_parameters.confidence;
                        document.getElementById('confidenceValue').textContent = data.camera_parameters.confidence;
                        document.getElementById('fps').value = data.camera_parameters.fps;
                        document.getElementById('fpsValue').textContent = data.camera_parameters.fps;
                    }
                    
                    // Update system stats
                    if (data.system_stats) {
                        document.getElementById('cpuUsage').textContent = 
                            data.system_stats.cpu_usage ? data.system_stats.cpu_usage.toFixed(1) : '--';
                        document.getElementById('memoryUsage').textContent = 
                            data.system_stats.memory_usage ? data.system_stats.memory_usage.toFixed(1) : '--';
                        document.getElementById('systemTemp').textContent = 
                            data.system_stats.system_temperature ? data.system_stats.system_temperature.toFixed(1) : '--';
                        
                        if (data.system_stats.thermal_stats) {
                            const range = data.system_stats.thermal_stats.max - data.system_stats.thermal_stats.min;
                            document.getElementById('thermalRange').textContent = range.toFixed(1);
                        }
                    }
                    
                    // Update detections
                    updateDetectionsList(data.detections || []);
                    
                    feedEnabled = data.feed_enabled;
                    updateFeedToggleButton();
                })
                .catch(error => console.error('Error updating status:', error));
        }
        
        function updateDetectionsList(detections) {
            const list = document.getElementById('detectionList');
            
            if (detections.length === 0) {
                list.innerHTML = '<div style="text-align: center; color: #7f8c8d; padding: 20px;">No detections available</div>';
                return;
            }
            
            list.innerHTML = detections.map((det, index) => `
                <div class="detection-item" onclick="selectDetection(${index})">
                    <div style="font-weight: bold;">${det.class_name} (${(det.confidence * 100).toFixed(1)}%)</div>
                    ${det.fst_data?.fst ? `<div>FST: ${det.fst_data.fst.toFixed(1)}°C</div>` : ''}
                    ${det.color_data ? `<div>Colors: R:${det.color_data.red_percent.toFixed(0)}% G:${det.color_data.green_percent.toFixed(0)}%</div>` : ''}
                </div>
            `).join('');
        }
        
        function selectDetection(index) {
            fetch(`/api/get_detection_details/${index}`)
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        alert(`Detection Details:\\n${JSON.stringify(data.details, null, 2)}`);
                    }
                });
        }
        
        function toggleVideoFeed() {
            feedEnabled = !feedEnabled;
            
            fetch('/api/toggle_feed', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({enabled: feedEnabled})
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    updateFeedToggleButton();
                    if (feedEnabled) {
                        startVideoFeed();
                    } else {
                        stopVideoFeed();
                    }
                }
            });
        }
        
        function updateFeedToggleButton() {
            const btn = document.getElementById('feedToggleBtn');
            const placeholderBtn = document.querySelector('#feedPlaceholder button');
            
            if (feedEnabled) {
                btn.innerHTML = '🔴 Disable Feed';
                btn.className = 'btn btn-danger';
                if (placeholderBtn) {
                    placeholderBtn.innerHTML = '🔴 Disable Feed';
                    placeholderBtn.className = 'btn btn-danger';
                }
            } else {
                btn.innerHTML = '🟢 Enable Feed';
                btn.className = 'btn btn-success';
                if (placeholderBtn) {
                    placeholderBtn.innerHTML = '🟢 Enable Feed';
                    placeholderBtn.className = 'btn btn-success';
                }
            }
        }
        
        function startVideoFeed() {
            document.getElementById('feedPlaceholder').style.display = 'none';
            document.getElementById('videoFeed').style.display = 'block';
            document.getElementById('videoOverlay').style.display = 'block';
            document.getElementById('videoFeed').src = '/api/video_feed?t=' + new Date().getTime();
        }
        
        function stopVideoFeed() {
            document.getElementById('feedPlaceholder').style.display = 'flex';
            document.getElementById('videoFeed').style.display = 'none';
            document.getElementById('videoOverlay').style.display = 'none';
            document.getElementById('videoFeed').src = '';
        }
        
        function changeView(view) {
            currentView = view;
            
            // Update button states
            document.querySelectorAll('.view-btn').forEach(btn => btn.classList.remove('active'));
            event.target.classList.add('active');
            
            // Update view setting
            fetch('/api/update_view', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({current_view: view})
            });
            
            document.getElementById('currentView').textContent = view.charAt(0).toUpperCase() + view.slice(1);
        }
        
        function updateParameter(parameter, value) {
            // Check if this is a camera parameter
            const cameraParams = [
                'auto_exposure', 'auto_focus', 'auto_white_balance',
                'exposure_time', 'iso_sensitivity', 'focus_position', 'white_balance_temperature', 
                'brightness', 'contrast', 'saturation', 'sharpness', 'anti_banding_mode'
            ];
            
            if (cameraParams.includes(parameter)) {
                // Use camera parameter API for real-time camera updates
                updateCameraParameter(parameter, value);
            } else {
                // For other parameters, use the original API
                fetch('/api/update_parameter', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({parameter: parameter, value: parseFloat(value)})
                });
            }
            
            // Always update display immediately for responsive UI
            updateParameterDisplay(parameter, value);
        }
        
        function updateParameterDisplay(parameter, value) {
            // Update display values
            if (parameter === 'rgb_weight') {
                document.getElementById('rgbWeightValue').textContent = value;
            } else if (parameter === 'depth_plane') {
                document.getElementById('depthPlaneValue').textContent = value;
            } else if (parameter === 'confidence') {
                document.getElementById('confidenceValue').textContent = value;
            } else if (parameter === 'fps') {
                document.getElementById('fpsValue').textContent = value;
            } else if (parameter === 'exposure_time') {
                const display = document.getElementById('exposureValue');
                if (display) display.textContent = value;
            } else if (parameter === 'iso_sensitivity') {
                const display = document.getElementById('isoValue');
                if (display) display.textContent = value;
            } else if (parameter === 'focus_position') {
                const display = document.getElementById('focusValue');
                if (display) display.textContent = value;
            } else if (parameter === 'white_balance_temperature') {
                const display = document.getElementById('whiteBalanceValue');
                if (display) display.textContent = value;
            } else if (parameter === 'brightness') {
                const display = document.getElementById('brightnessValue');
                if (display) display.textContent = value;
            } else if (parameter === 'contrast') {
                const display = document.getElementById('contrastValue');
                if (display) display.textContent = value;
            } else if (parameter === 'saturation') {
                const display = document.getElementById('saturationValue');
                if (display) display.textContent = value;
            } else if (parameter === 'sharpness') {
                const display = document.getElementById('sharpnessValue');
                if (display) display.textContent = value;
            }
        }
        
        function updateCameraParameter(parameter, value) {
            fetch('/api/update_camera_parameter', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({parameter: parameter, value: value})
            })
            .then(response => response.json())
            .then(data => {
                if (data.success && data.camera_updated) {
                    console.log(`Camera parameter updated: ${parameter} = ${value}`);
                } else if (data.success && !data.camera_updated) {
                    console.warn(`Parameter saved but camera update failed: ${parameter}`);
                } else {
                    console.error(`Failed to update parameter: ${parameter}`, data.error);
                }
            })
            .catch(error => {
                console.error('Error updating camera parameter:', error);
            });
        }
        
        function toggleCameraMode(parameter, checkbox) {
            const manualControlId = parameter.replace('auto_', '') + '_manual';
            const manualControl = document.getElementById(manualControlId);
            
            if (checkbox.checked) {
                manualControl.style.display = 'none';
                updateCameraParameter(parameter, true);
            } else {
                manualControl.style.display = 'block';
                updateCameraParameter(parameter, false);
            }
        }
        
        function resetCameraControls() {
            // Use the camera service hardware reset
            fetch('/api/reset_camera_defaults', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({})
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    console.log('Camera reset to hardware defaults');
                    
                    // Reset all UI sliders and checkboxes to hardware defaults
                    resetUIToDefaults();
                    
                    showStatusMessage('🔄 Camera reset to original defaults', 'success');
                } else {
                    console.error('Failed to reset camera:', data.error);
                    showStatusMessage('❌ Failed to reset camera', 'error');
                }
            })
            .catch(error => {
                console.error('Error resetting camera:', error);
                showStatusMessage('❌ Error resetting camera', 'error');
            });
        }
        
        function resetUIToDefaults() {
            // Define hardware default values
            const defaults = {
                'auto_exposure': true,
                'auto_focus': true,
                'auto_white_balance': true,
                'exposure_time': 8000,
                'iso_sensitivity': 400,
                'focus_position': 130,
                'white_balance_temperature': 4000,
                'brightness': 0,
                'contrast': 0,
                'saturation': 0,
                'sharpness': 0,
                'anti_banding_mode': '60Hz'
            };
            
            // Reset checkboxes
            const autoExposureCheckbox = document.getElementById('autoExposure');
            if (autoExposureCheckbox) {
                autoExposureCheckbox.checked = defaults.auto_exposure;
            }
            
            const autoFocusCheckbox = document.getElementById('autoFocus');
            if (autoFocusCheckbox) {
                autoFocusCheckbox.checked = defaults.auto_focus;
            }
            
            const autoWhiteBalanceCheckbox = document.getElementById('autoWhiteBalance');
            if (autoWhiteBalanceCheckbox) {
                autoWhiteBalanceCheckbox.checked = defaults.auto_white_balance;
            }
            
            // Reset sliders and their displays
            const exposureSlider = document.getElementById('exposureTime');
            if (exposureSlider) {
                exposureSlider.value = defaults.exposure_time;
                const exposureValue = document.getElementById('exposureValue');
                if (exposureValue) exposureValue.textContent = defaults.exposure_time;
            }
            
            const isoSlider = document.getElementById('isoSensitivity');
            if (isoSlider) {
                isoSlider.value = defaults.iso_sensitivity;
                const isoValue = document.getElementById('isoValue');
                if (isoValue) isoValue.textContent = defaults.iso_sensitivity;
            }
            
            const focusSlider = document.getElementById('focusPosition');
            if (focusSlider) {
                focusSlider.value = defaults.focus_position;
                const focusValue = document.getElementById('focusValue');
                if (focusValue) focusValue.textContent = defaults.focus_position;
            }
            
            const whiteBalanceSlider = document.getElementById('whiteBalance');
            if (whiteBalanceSlider) {
                whiteBalanceSlider.value = defaults.white_balance_temperature;
                const whiteBalanceValue = document.getElementById('whiteBalanceValue');
                if (whiteBalanceValue) whiteBalanceValue.textContent = defaults.white_balance_temperature;
            }
            
            const brightnessSlider = document.getElementById('brightness');
            if (brightnessSlider) {
                brightnessSlider.value = defaults.brightness;
                const brightnessValue = document.getElementById('brightnessValue');
                if (brightnessValue) brightnessValue.textContent = defaults.brightness;
            }
            
            const contrastSlider = document.getElementById('contrast');
            if (contrastSlider) {
                contrastSlider.value = defaults.contrast;
                const contrastValue = document.getElementById('contrastValue');
                if (contrastValue) contrastValue.textContent = defaults.contrast;
            }
            
            const saturationSlider = document.getElementById('saturation');
            if (saturationSlider) {
                saturationSlider.value = defaults.saturation;
                const saturationValue = document.getElementById('saturationValue');
                if (saturationValue) saturationValue.textContent = defaults.saturation;
            }
            
            const sharpnessSlider = document.getElementById('sharpness');
            if (sharpnessSlider) {
                sharpnessSlider.value = defaults.sharpness;
                const sharpnessValue = document.getElementById('sharpnessValue');
                if (sharpnessValue) sharpnessValue.textContent = defaults.sharpness;
            }
            
            // Reset anti-banding dropdown
            const antiBandingSelect = document.getElementById('antiBandingMode');
            if (antiBandingSelect) {
                antiBandingSelect.value = defaults.anti_banding_mode;
            }
        }
        
        function applyCameraPreset(presetName) {
            // Use the backend API to apply preset through camera service
            fetch('/api/apply_camera_preset', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({preset_name: presetName})
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    console.log(`Camera preset '${presetName}' applied successfully`);
                    
                    // Update UI elements to reflect the camera state
                    if (data.camera_state) {
                        Object.entries(data.camera_state).forEach(([param, value]) => {
                            const element = document.getElementById(param);
                            if (element) {
                                if (element.type === 'checkbox') {
                                    element.checked = value;
                                    if (param.startsWith('auto_')) {
                                        toggleCameraMode(param, element);
                                    }
                                } else if (element.type === 'range') {
                                    element.value = value;
                                    const valueDisplay = document.getElementById(param.replace('_', '') + 'Value');
                                    if (valueDisplay) valueDisplay.textContent = value;
                                } else if (element.tagName === 'SELECT') {
                                    element.value = value;
                                }
                            }
                        });
                    }
                    
                    // Show success feedback
                    showStatusMessage(`📸 ${presetName.charAt(0).toUpperCase() + presetName.slice(1)} preset applied`, 'success');
                } else {
                    console.error('Failed to apply camera preset:', data.error);
                    showStatusMessage(`❌ Failed to apply ${presetName} preset: ${data.error}`, 'error');
                }
            })
            .catch(error => {
                console.error('Error applying camera preset:', error);
                showStatusMessage(`❌ Error applying ${presetName} preset`, 'error');
            });
        }
        
        function showStatusMessage(message, type) {
            // Create or update status message element
            let statusElement = document.getElementById('status-message');
            if (!statusElement) {
                statusElement = document.createElement('div');
                statusElement.id = 'status-message';
                statusElement.style.position = 'fixed';
                statusElement.style.top = '20px';
                statusElement.style.right = '20px';
                statusElement.style.padding = '10px 15px';
                statusElement.style.borderRadius = '5px';
                statusElement.style.zIndex = '9999';
                statusElement.style.fontWeight = 'bold';
                document.body.appendChild(statusElement);
            }
            
            statusElement.textContent = message;
            statusElement.style.backgroundColor = type === 'success' ? '#28a745' : '#dc3545';
            statusElement.style.color = 'white';
            statusElement.style.display = 'block';
            
            // Auto-hide after 3 seconds
            setTimeout(() => {
                statusElement.style.display = 'none';
            }, 3000);
        }
        
        function updateViewSetting(setting, value) {
            fetch('/api/update_view', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({[setting]: value})
            });
        }
        
        function controlAction(action, params = {}) {
            return fetch('/api/control_action', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({action: action, params: params})
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    console.log(`Action ${action} successful:`, data.message);
                } else {
                    console.error(`Action ${action} failed:`, data.error);
                }
                return data;
            });
        }
        
        function startAnalysis() {
            const params = {
                total_captures: parseInt(document.getElementById('totalCaptures').value),
                interval_seconds: parseInt(document.getElementById('captureInterval').value)
            };
            controlAction('start_analysis', params);
        }
        
        function stopAnalysis() {
            controlAction('stop_analysis');
        }
        
        function pauseAnalysis() {
            controlAction('pause_analysis');
        }
        
        function resumeAnalysis() {
            controlAction('resume_analysis');
        }
        
        function singleCapture() {
            controlAction('capture_single');
        }
        
        function captureSnapshot() {
            fetch('/api/capture_snapshot', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'}
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    alert(`Snapshot saved: ${data.filename}`);
                } else {
                    alert(`Snapshot failed: ${data.error}`);
                }
            });
        }
        
        function saveConfig() {
            controlAction('save_config').then(data => {
                if (data.success) {
                    alert('Configuration saved successfully!');
                } else {
                    alert('Failed to save configuration: ' + data.error);
                }
            });
        }
        
        function loadConfig() {
            controlAction('load_config').then(data => {
                if (data.success) {
                    alert('Configuration loaded successfully!');
                    updateStatus(); // Refresh the interface
                } else {
                    alert('Failed to load configuration: ' + data.error);
                }
            });
        }
        
        // LoRa Testing Functions
        function testSerialConnection() {
            addLoRaTestResult('Testing serial connection...', 'info');
            controlAction('lora_test_serial').then(data => {
                updateLoRaStatus(data.status || 'error');
                if (data.success) {
                    addLoRaTestResult(`✅ Serial: ${data.message}`, 'success');
                } else {
                    addLoRaTestResult(`❌ Serial: ${data.message}`, 'error');
                }
            }).catch(err => {
                addLoRaTestResult(`❌ Serial test failed: ${err}`, 'error');
            });
        }
        
        function testLoRaInit() {
            addLoRaTestResult('Testing LoRa initialization...', 'info');
            controlAction('lora_test_init').then(data => {
                if (data.success) {
                    addLoRaTestResult(`✅ Init: ${data.message}`, 'success');
                    if (data.responses) {
                        data.responses.forEach(resp => {
                            addLoRaTestResult(`   ${resp}`, 'info');
                        });
                    }
                } else {
                    addLoRaTestResult(`❌ Init: ${data.message}`, 'error');
                }
            }).catch(err => {
                addLoRaTestResult(`❌ Init test failed: ${err}`, 'error');
            });
        }
        
        function testNetworkJoin() {
            addLoRaTestResult('Testing network join...', 'info');
            controlAction('lora_test_join').then(data => {
                updateLoRaStatus(data.status || 'error');
                if (data.success) {
                    addLoRaTestResult(`✅ Join: ${data.message}`, 'success');
                } else {
                    addLoRaTestResult(`❌ Join: ${data.message}`, 'warning');
                }
            }).catch(err => {
                addLoRaTestResult(`❌ Join test failed: ${err}`, 'error');
            });
        }
        
        function getLoRaStatus() {
            controlAction('lora_get_status').then(data => {
                if (data.success) {
                    addLoRaTestResult(`📊 Status: ${data.connection_status}`, 'info');
                    addLoRaTestResult(`   Port: ${data.serial_port}, Baud: ${data.baud_rate}`, 'info');
                    updateLoRaStatus(data.connection_status);
                } else {
                    addLoRaTestResult(`❌ Status: ${data.message}`, 'error');
                }
            }).catch(err => {
                addLoRaTestResult(`❌ Status check failed: ${err}`, 'error');
            });
        }
        
        function testCompleteTransmission() {
            addLoRaTestResult('Starting complete transmission test...', 'info');
            controlAction('lora_test_complete').then(data => {
                if (data.success) {
                    addLoRaTestResult(`✅ Complete Test: ${data.message}`, 'success');
                    if (data.steps) {
                        data.steps.forEach(step => {
                            addLoRaTestResult(`   ${step}`, 'info');
                        });
                    }
                    if (data.payload) {
                        addLoRaTestResult(`   Payload: ${data.payload}`, 'info');
                    }
                } else {
                    addLoRaTestResult(`❌ Complete Test: ${data.message}`, 'error');
                    if (data.steps) {
                        data.steps.forEach(step => {
                            addLoRaTestResult(`   ${step}`, 'info');
                        });
                    }
                }
            }).catch(err => {
                addLoRaTestResult(`❌ Complete test failed: ${err}`, 'error');
            });
        }
        
        function sendDummyData(dataType) {
            addLoRaTestResult(`Sending ${dataType} dummy data...`, 'info');
            const params = { data_type: dataType };
            controlAction('lora_send_dummy', params).then(data => {
                if (data.success) {
                    addLoRaTestResult(`✅ Sent: ${data.message}`, 'success');
                    addLoRaTestResult(`   Payload: ${data.payload}`, 'info');
                } else {
                    addLoRaTestResult(`❌ Send: ${data.message}`, 'error');
                }
            }).catch(err => {
                addLoRaTestResult(`❌ Send failed: ${err}`, 'error');
            });
        }
        
        function sendManualDetectionData() {
            const detectionData = {
                image_id: 'MANUAL_' + new Date().getTime(),
                class_name: document.getElementById('manualClassName').value || 'fruit',
                confidence: parseFloat(document.getElementById('manualConfidence').value) || 85,
                fst: parseFloat(document.getElementById('manualFST').value) || 18.5,
                red_percent: parseFloat(document.getElementById('manualRed').value) || 45,
                yellow_percent: parseFloat(document.getElementById('manualYellow').value) || 35,
                green_percent: parseFloat(document.getElementById('manualGreen').value) || 20,
                thermal_min: 15.0,
                thermal_mean: 18.0,
                thermal_max: 22.0
            };
            
            addLoRaTestResult('Sending manual detection data...', 'info');
            const params = { detection_data: detectionData };
            controlAction('lora_send_detection', params).then(data => {
                if (data.success) {
                    addLoRaTestResult(`✅ Detection: ${data.message}`, 'success');
                    addLoRaTestResult(`   Payload: ${data.payload}`, 'info');
                } else {
                    addLoRaTestResult(`❌ Detection: ${data.message}`, 'error');
                }
            }).catch(err => {
                addLoRaTestResult(`❌ Detection send failed: ${err}`, 'error');
            });
        }
        
        function sendCustomData() {
            const customPayload = document.getElementById('customPayload').value;
            if (!customPayload.trim()) {
                addLoRaTestResult('❌ Custom: Please enter a payload', 'error');
                return;
            }
            
            addLoRaTestResult('Sending custom data...', 'info');
            const params = { data_type: 'custom', custom_data: customPayload };
            controlAction('lora_send_dummy', params).then(data => {
                if (data.success) {
                    addLoRaTestResult(`✅ Custom: ${data.message}`, 'success');
                    addLoRaTestResult(`   Payload: ${data.payload}`, 'info');
                } else {
                    addLoRaTestResult(`❌ Custom: ${data.message}`, 'error');
                }
            }).catch(err => {
                addLoRaTestResult(`❌ Custom send failed: ${err}`, 'error');
            });
        }
        
        // Auto LoRa Functions
        function toggleAutoLora() {
            const toggle = document.getElementById('autoLoraToggle');
            const enabled = toggle.checked;
            
            addLoRaTestResult(`${enabled ? 'Enabling' : 'Disabling'} automatic LoRa transmission...`, 'info');
            
            const params = { enabled: enabled };
            controlAction('auto_lora_toggle', params).then(data => {
                if (data.success) {
                    updateAutoLoRaStatus(data.enabled);
                    addLoRaTestResult(`✅ Auto LoRa: ${data.message}`, 'success');
                } else {
                    // Revert toggle if failed
                    toggle.checked = !enabled;
                    addLoRaTestResult(`❌ Auto LoRa: ${data.message}`, 'error');
                }
            }).catch(err => {
                // Revert toggle if failed
                toggle.checked = !enabled;
                addLoRaTestResult(`❌ Auto LoRa toggle failed: ${err}`, 'error');
            });
        }
        
        function updateAutoLoRaStatus(enabled) {
            const statusElement = document.getElementById('autoLoraStatus');
            const toggle = document.getElementById('autoLoraToggle');
            
            toggle.checked = enabled;
            statusElement.textContent = enabled ? 'Enabled' : 'Disabled';
            statusElement.style.color = enabled ? '#27ae60' : '#7f8c8d';
        }
        
        function checkAutoLoRaStatus() {
            controlAction('auto_lora_status').then(data => {
                if (data.success) {
                    updateAutoLoRaStatus(data.enabled);
                } else {
                    console.log('Could not get auto LoRa status:', data.message);
                }
            }).catch(err => {
                console.log('Auto LoRa status check failed:', err);
            });
        }
        
        function addLoRaTestResult(message, type) {
            const resultsDiv = document.getElementById('loraTestResults');
            const timestamp = new Date().toLocaleTimeString();
            
            const colors = {
                success: '#28a745',
                error: '#dc3545',
                warning: '#ffc107',
                info: '#17a2b8'
            };
            
            const color = colors[type] || colors.info;
            
            const resultHtml = `
                <div style="margin-bottom: 5px; padding: 3px 0; border-bottom: 1px solid #eee;">
                    <span style="color: #6c757d; font-size: 0.7em;">[${timestamp}]</span>
                    <span style="color: ${color}; margin-left: 5px;">${message}</span>
                </div>
            `;
            
            resultsDiv.innerHTML += resultHtml;
            resultsDiv.scrollTop = resultsDiv.scrollHeight;
            
            // Keep only last 50 results
            const results = resultsDiv.children;
            if (results.length > 50) {
                resultsDiv.removeChild(results[0]);
            }
        }
        
        function updateLoRaStatus(status) {
            const statusElement = document.getElementById('loraStatus');
            const statusColors = {
                connected: '#28a745',
                joined: '#17a2b8',
                initialized: '#ffc107',
                disconnected: '#6c757d',
                error: '#dc3545'
            };
            
            const color = statusColors[status] || statusColors.disconnected;
            const displayStatus = status.charAt(0).toUpperCase() + status.slice(1);
            
            statusElement.textContent = displayStatus;
            statusElement.style.backgroundColor = color;
        }
        
        // Initialize interface
        document.addEventListener('DOMContentLoaded', function() {
            updateFeedToggleButton();
            // Check auto LoRa status on page load
            checkAutoLoRaStatus();
        });
    </script>
</body>
</html>'''
        
        with open(template_path, 'w') as f:
            f.write(html_content)

# Alias for backward compatibility
WebControlPanel = EnhancedWebControlPanel