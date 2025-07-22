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
        self.calibration_handler = None
        self.rgb_distortion = None
        self.thermal_socket = None
        self.thermal_width = 0
        self.thermal_height = 0
        self.static_depth_plane = 823
        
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
            cam_rgb = self.pipeline.create(dai.node.ColorCamera)
            cam_rgb.setBoardSocket(RGB_SOCKET)
            cam_rgb.setResolution(COLOR_RESOLUTION)
            cam_rgb.setFps(FPS)
            cam_rgb.setIspScale(1, ISP_SCALE)
            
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
            
            # Output
            out = self.pipeline.create(dai.node.XLinkOut)
            out.setStreamName("out")
            
            # Link nodes
            align.outputAligned.link(sync.inputs["aligned"])
            cam_rgb.isp.link(sync.inputs["rgb"])
            cam_rgb.isp.link(align.inputAlignTo)
            thermal_cam.raw.link(align.input)
            sync.out.link(out.input)
            cfg_in.out.link(align.inputConfig)
            
            self.logger.info("✓ Pipeline created")
            
            # Start pipeline
            self.device.startPipeline(self.pipeline)
            
            # Get queues
            self.queue_device = self.device.getOutputQueue("out", 8, False)
            self.config_queue = self.device.getInputQueue("config")
            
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