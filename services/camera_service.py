"""
Camera service for DepthAI thermal camera management
"""
import depthai as dai
import cv2
import numpy as np
from datetime import timedelta
from typing import Optional, Tuple, Generator
import logging

from config.settings import (
    FPS, RGB_SOCKET, COLOR_RESOLUTION, ISP_SCALE, POE_IP
)
from models.detection_result import FrameData

class CameraService:
    """Manage DepthAI thermal camera operations"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        self.device: Optional[dai.Device] = None
        self.pipeline: Optional[dai.Pipeline] = None
        self.queue_device = None
        self.config_queue = None
        self.control_queue = None
        self.cam_rgb = None
        self.calibration_handler = None
        self.rgb_distortion = None
        self.thermal_socket = None
        self.thermal_width = 0
        self.thermal_height = 0
        self.static_depth_plane = 823
        
        # Camera control state tracking
        self.camera_state = {
            'auto_exposure': True,  # Start with auto modes (hardware defaults)
            'exposure_time': 8000,  # Default exposure
            'iso_sensitivity': 400,  # Default ISO
            'auto_focus': True,     # Auto focus enabled
            'focus_position': 130,
            'auto_white_balance': True,  # Auto WB enabled (hardware default)
            'white_balance_temperature': 4000,  # Default temperature
            'brightness': 0,
            'contrast': 0,
            'saturation': 0,
            'sharpness': 0,
            'anti_banding_mode': '60Hz'
        }
        
        # Save original hardware defaults for reset
        self.hardware_defaults = self.camera_state.copy()
        
    def initialize(self) -> bool:
        """
        Initialize camera connection and pipeline
        
        Returns:
            True if initialization successful, False otherwise
        """
        try:
            # Connect to Oak Thermal device
            poe_device = dai.DeviceInfo(POE_IP)
            self.device = dai.Device(poe_device)
            self.logger.info(f"✓ Connected to Oak Thermal device at {POE_IP}")
            
            # Find thermal camera
            if not self._detect_thermal_camera():
                return False
            
            # Get calibration data
            if not self._load_calibration():
                return False
            
            # Create and start pipeline
            if not self._create_pipeline():
                return False
                
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Camera initialization failed: {e}")
            return False
    
    def _detect_thermal_camera(self) -> bool:
        """Detect thermal camera capabilities"""
        thermal_found = False
        
        self.logger.info("Detecting cameras...")
        for features in self.device.getConnectedCameraFeatures():
            self.logger.info(f"  - {features.sensorName} on socket {features.socket.name}")
            
            if dai.CameraSensorType.THERMAL in features.supportedTypes:
                thermal_found = True
                self.thermal_socket = features.socket
                self.thermal_width, self.thermal_height = features.width, features.height
                self.logger.info(f"    ✓ Thermal camera found: {self.thermal_width}x{self.thermal_height}")
                break
        
        if not thermal_found:
            self.logger.error("❌ No thermal camera found!")
            return False
            
        return True
    
    def _load_calibration(self) -> bool:
        """Load camera calibration data"""
        try:
            self.calibration_handler = self.device.readCalibration()
            self.rgb_distortion = self.calibration_handler.getDistortionCoefficients(RGB_SOCKET)
            distortion_model = self.calibration_handler.getDistortionModel(RGB_SOCKET)
            
            if distortion_model != dai.CameraModel.Perspective:
                raise RuntimeError("Unsupported distortion model for RGB camera")
            
            self.logger.info("✓ Camera calibration loaded")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Calibration loading failed: {e}")
            return False
    
    def _create_pipeline(self) -> bool:
        """Create and start DepthAI pipeline"""
        try:
            self.pipeline = dai.Pipeline()
            
            # RGB Camera
            self.cam_rgb = self.pipeline.create(dai.node.ColorCamera)
            self.cam_rgb.setBoardSocket(RGB_SOCKET)
            self.cam_rgb.setResolution(COLOR_RESOLUTION)
            self.cam_rgb.setFps(FPS)
            self.cam_rgb.setIspScale(1, ISP_SCALE)
            
            # Thermal Camera
            thermal_cam = self.pipeline.create(dai.node.Camera)
            thermal_cam.setBoardSocket(self.thermal_socket)
            thermal_cam.setFps(FPS)
            
            # Sync node
            sync = self.pipeline.create(dai.node.Sync)
            sync.setSyncThreshold(timedelta(seconds=0.5 / FPS))
            
            # Image alignment node
            align = self.pipeline.create(dai.node.ImageAlign)
            
            # Config input
            cfg_in = self.pipeline.create(dai.node.XLinkIn)
            cfg_in.setStreamName("config")
            
            # Camera control input
            control_in = self.pipeline.create(dai.node.XLinkIn)
            control_in.setStreamName("control")
            control_in.out.link(self.cam_rgb.inputControl)
            
            # Output
            out = self.pipeline.create(dai.node.XLinkOut)
            out.setStreamName("out")
            
            # Link nodes
            align.outputAligned.link(sync.inputs["aligned"])
            self.cam_rgb.isp.link(sync.inputs["rgb"])
            self.cam_rgb.isp.link(align.inputAlignTo)
            thermal_cam.raw.link(align.input)
            sync.out.link(out.input)
            cfg_in.out.link(align.inputConfig)
            
            self.logger.info("✓ Pipeline created")
            
            # Start pipeline
            self.device.startPipeline(self.pipeline)
            
            # Get queues
            self.queue_device = self.device.getOutputQueue("out", 8, False)
            self.config_queue = self.device.getInputQueue("config")
            self.control_queue = self.device.getInputQueue("control")
            
            # Initialize alignment configuration
            cfg = align.initialConfig.get()
            cfg.staticDepthPlane = self.static_depth_plane
            self.config_queue.send(cfg)
            
            self.logger.info("✓ Pipeline started")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Pipeline creation failed: {e}")
            return False
    
    def get_frame_data(self, frame_id: int) -> Optional[FrameData]:
        """
        Get synchronized RGB and thermal frame data
        
        Args:
            frame_id: Frame identifier
            
        Returns:
            FrameData object with RGB and thermal frames, or None if no data available
        """
        try:
            message_group = self.queue_device.get()
            if message_group is None:
                return None
                
            assert isinstance(message_group, dai.MessageGroup)
            
            frame_rgb = message_group["rgb"]
            thermal_aligned = message_group["aligned"]
            
            assert isinstance(frame_rgb, dai.ImgFrame)
            assert isinstance(thermal_aligned, dai.ImgFrame)
            
            # Get RGB frame and undistort
            frame_rgb_cv = frame_rgb.getCvFrame()
            rgb_intrinsics = self.calibration_handler.getCameraIntrinsics(
                RGB_SOCKET, 
                int(frame_rgb_cv.shape[1]), 
                int(frame_rgb_cv.shape[0])
            )
            
            cv_frame_undistorted = cv2.undistort(
                frame_rgb_cv,
                np.array(rgb_intrinsics),
                np.array(self.rgb_distortion),
            )
            
            # Process thermal frame
            thermal_frame = thermal_aligned.getCvFrame().astype(np.float32)
            
            return FrameData(
                rgb_frame=cv_frame_undistorted,
                thermal_frame=thermal_frame,
                frame_id=frame_id
            )
            
        except Exception as e:
            self.logger.error(f"Error getting frame data: {e}")
            return None
    
    def update_depth_plane(self, depth_plane: int) -> None:
        """
        Update thermal alignment depth plane
        
        Args:
            depth_plane: New depth plane value in mm
        """
        try:
            self.static_depth_plane = depth_plane
            if self.config_queue and self.pipeline:
                # Get current alignment node
                align_nodes = [node for node in self.pipeline.getAllNodes() 
                             if isinstance(node, dai.node.ImageAlign)]
                if align_nodes:
                    cfg = align_nodes[0].initialConfig.get()
                    cfg.staticDepthPlane = depth_plane
                    self.config_queue.send(cfg)
                    
        except Exception as e:
            self.logger.error(f"Error updating depth plane: {e}")
    
    def get_camera_info(self) -> dict:
        """
        Get camera information
        
        Returns:
            Dictionary with camera specifications
        """
        return {
            'thermal_width': self.thermal_width,
            'thermal_height': self.thermal_height,
            'thermal_socket': str(self.thermal_socket) if self.thermal_socket else None,
            'rgb_socket': str(RGB_SOCKET),
            'fps': FPS,
            'static_depth_plane': self.static_depth_plane
        }
    
    def update_camera_parameter(self, parameter: str, value) -> bool:
        """
        Update camera parameter through control queue with proper state management
        
        Args:
            parameter: Parameter name to update
            value: New parameter value
            
        Returns:
            True if parameter updated successfully
        """
        if not self.control_queue:
            self.logger.warning("Control queue not available")
            return False
            
        try:
            # Update internal state
            if parameter in self.camera_state:
                self.camera_state[parameter] = value
            
            ctrl = dai.CameraControl()
            
            # Handle exposure controls with proper coordination
            if parameter == 'auto_exposure':
                if value:
                    ctrl.setAutoExposureEnable()
                    self.logger.info("Auto exposure enabled")
                else:
                    # Use current state values for manual exposure
                    exposure_time = self.camera_state['exposure_time']
                    iso_value = self.camera_state['iso_sensitivity']
                    ctrl.setManualExposure(exposure_time, iso_value)
                    self.logger.info(f"Manual exposure: {exposure_time}µs, ISO {iso_value}")
                    
            elif parameter == 'exposure_time':
                # Always set manual exposure when changing exposure time
                self.camera_state['auto_exposure'] = False
                iso_value = self.camera_state['iso_sensitivity']
                ctrl.setManualExposure(int(value), iso_value)
                self.logger.info(f"Manual exposure: {value}µs, ISO {iso_value}")
                
            elif parameter == 'iso_sensitivity':
                # Always set manual exposure when changing ISO
                self.camera_state['auto_exposure'] = False
                exposure_time = self.camera_state['exposure_time']
                ctrl.setManualExposure(exposure_time, int(value))
                self.logger.info(f"Manual exposure: {exposure_time}µs, ISO {value}")
                
            # Handle focus controls
            elif parameter == 'auto_focus':
                if value:
                    ctrl.setAutoFocusMode(dai.CameraControl.AutoFocusMode.AUTO)
                    self.logger.info("Auto focus enabled")
                else:
                    ctrl.setAutoFocusMode(dai.CameraControl.AutoFocusMode.OFF)
                    # Set manual focus position
                    focus_pos = self.camera_state['focus_position']
                    ctrl.setManualFocus(focus_pos)
                    self.logger.info(f"Manual focus: position {focus_pos}")
                    
            elif parameter == 'focus_position':
                # Always set manual focus when changing position
                self.camera_state['auto_focus'] = False
                ctrl.setAutoFocusMode(dai.CameraControl.AutoFocusMode.OFF)
                ctrl.setManualFocus(int(value))
                self.logger.info(f"Manual focus: position {value}")
                
            # Handle white balance controls
            elif parameter == 'auto_white_balance':
                if value:
                    ctrl.setAutoWhiteBalanceMode(dai.CameraControl.AutoWhiteBalanceMode.AUTO)
                    self.logger.info("Auto white balance enabled")
                else:
                    ctrl.setAutoWhiteBalanceMode(dai.CameraControl.AutoWhiteBalanceMode.OFF)
                    # Set manual white balance temperature
                    wb_temp = self.camera_state['white_balance_temperature']
                    ctrl.setManualWhiteBalance(wb_temp)
                    self.logger.info(f"Manual white balance: {wb_temp}K")
                    
            elif parameter == 'white_balance_temperature':
                # Always set manual white balance when changing temperature
                self.camera_state['auto_white_balance'] = False
                ctrl.setAutoWhiteBalanceMode(dai.CameraControl.AutoWhiteBalanceMode.OFF)
                ctrl.setManualWhiteBalance(int(value))
                self.logger.info(f"Manual white balance: {value}K")
                
            # Handle image quality controls
            elif parameter == 'brightness':
                ctrl.setBrightness(int(value))
                self.logger.info(f"Brightness: {value}")
                
            elif parameter == 'contrast':
                ctrl.setContrast(int(value))
                self.logger.info(f"Contrast: {value}")
                
            elif parameter == 'saturation':
                ctrl.setSaturation(int(value))
                self.logger.info(f"Saturation: {value}")
                
            elif parameter == 'sharpness':
                ctrl.setSharpness(int(value))
                self.logger.info(f"Sharpness: {value}")
                
            elif parameter == 'anti_banding_mode':
                if value == '50Hz':
                    ctrl.setAntiBandingMode(dai.CameraControl.AntiBandingMode.MAINS_50_HZ)
                elif value == '60Hz':
                    ctrl.setAntiBandingMode(dai.CameraControl.AntiBandingMode.MAINS_60_HZ)
                else:
                    ctrl.setAntiBandingMode(dai.CameraControl.AntiBandingMode.OFF)
                self.logger.info(f"Anti-banding: {value}")
                
            else:
                self.logger.warning(f"Unknown camera parameter: {parameter}")
                return False
            
            # Send control command
            self.control_queue.send(ctrl)
            self.logger.info(f"✅ Camera control sent: {parameter} = {value}")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Failed to update camera parameter {parameter}: {e}")
            return False
    
    def apply_camera_preset(self, preset_name: str) -> bool:
        """
        Apply a camera preset configuration
        
        Args:
            preset_name: Name of preset ('outdoor', 'indoor', 'lowlight')
            
        Returns:
            True if preset applied successfully
        """
        presets = {
            'outdoor': {
                'auto_exposure': False,
                'exposure_time': 5000,
                'iso_sensitivity': 250,
                'auto_focus': False,
                'focus_position': 200,
                'auto_white_balance': False,
                'white_balance_temperature': 5200,
                'brightness': 2,
                'contrast': 5,
                'saturation': 2,
                'sharpness': 2,
                'anti_banding_mode': '60Hz'
            },
            'indoor': {
                'auto_exposure': False,
                'exposure_time': 10000,
                'iso_sensitivity': 350,
                'auto_focus': True,
                'focus_position': 130,
                'auto_white_balance': False,
                'white_balance_temperature': 3500,
                'brightness': 0,
                'contrast': 3,
                'saturation': 0,
                'sharpness': 1,
                'anti_banding_mode': '60Hz'
            },
            'lowlight': {
                'auto_exposure': False,
                'exposure_time': 20000,
                'iso_sensitivity': 600,
                'auto_focus': True,
                'focus_position': 130,
                'auto_white_balance': False,
                'white_balance_temperature': 3200,
                'brightness': 5,
                'contrast': 8,
                'saturation': -2,
                'sharpness': 2,
                'anti_banding_mode': '50Hz'
            },
            # Moderate sunlight preset - less aggressive
            'sunlight': {
                'auto_exposure': False,
                'exposure_time': 3000,  # Shorter but not extreme
                'iso_sensitivity': 150,  # Lower but reasonable
                'auto_focus': False,
                'focus_position': 220,   # Focus to distance
                'auto_white_balance': False,
                'white_balance_temperature': 5800,  # Less extreme daylight
                'brightness': -5,        # Moderate reduction
                'contrast': 8,           # Moderate increase
                'saturation': 3,         # Slight boost, not extreme
                'sharpness': 3,          # Good sharpness
                'anti_banding_mode': '60Hz'
            }
        }
        
        if preset_name not in presets:
            self.logger.error(f"Unknown camera preset: {preset_name}")
            return False
            
        preset = presets[preset_name]
        self.logger.info(f"Applying camera preset: {preset_name}")
        
        # Apply all preset parameters
        success = True
        for param, value in preset.items():
            if not self.update_camera_parameter(param, value):
                success = False
                
        if success:
            self.logger.info(f"✅ Camera preset '{preset_name}' applied successfully")
        else:
            self.logger.warning(f"⚠️ Some parameters in preset '{preset_name}' failed to apply")
            
        return success
    
    def reset_to_hardware_defaults(self) -> bool:
        """
        Reset camera to true hardware defaults (auto modes enabled)
        
        Returns:
            True if reset successful
        """
        if not self.control_queue:
            self.logger.warning("Control queue not available for reset")
            return False
            
        try:
            self.logger.info("🔄 Resetting camera to hardware defaults...")
            
            # Reset to hardware defaults (auto modes)
            ctrl = dai.CameraControl()
            
            # Enable all auto modes (true hardware defaults)
            ctrl.setAutoExposureEnable()
            ctrl.setAutoFocusMode(dai.CameraControl.AutoFocusMode.AUTO)
            ctrl.setAutoWhiteBalanceMode(dai.CameraControl.AutoWhiteBalanceMode.AUTO)
            
            # Reset image quality to neutral
            ctrl.setBrightness(0)
            ctrl.setContrast(0) 
            ctrl.setSaturation(0)
            ctrl.setSharpness(0)
            ctrl.setAntiBandingMode(dai.CameraControl.AntiBandingMode.MAINS_60_HZ)
            
            # Send reset command
            self.control_queue.send(ctrl)
            
            # Update internal state to match hardware defaults
            self.camera_state = self.hardware_defaults.copy()
            
            self.logger.info("✅ Camera reset to hardware defaults (auto modes enabled)")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Failed to reset camera to defaults: {e}")
            return False
    
    def get_camera_state(self) -> dict:
        """Get current camera parameter state"""
        return self.camera_state.copy()
    
    def close(self) -> None:
        """Clean up camera resources"""
        try:
            if self.device:
                self.device.close()
                self.logger.info("✓ Camera service closed")
        except Exception as e:
            self.logger.error(f"Error closing camera service: {e}")
    
    def __enter__(self):
        """Context manager entry"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()