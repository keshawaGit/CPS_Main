"""
Display service for managing UI windows and visualization
"""
import cv2
import numpy as np
import os
from typing import Optional, Tuple, List, Callable
import logging

from models.detection_result import FruitDetection, AnalysisResults
from ui.analysis_panel import AnalysisPanel
from config.settings import WINDOW_SIZE, MAIN_AREA_RATIO, ANALYSIS_PANEL_RATIO, DISPLAY_ENV
from config.constants import DISPLAY_COLORS, PANEL_LABELS, TRACKBAR_NAMES, KEY_BINDINGS

class DisplayService:
    """Manage display windows, trackbars, and user interactions"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        self.window_name = "Enhanced Thermal Fruit Analysis with FST & Color"
        self.display_available = False
        self.analysis_panel = AnalysisPanel()
        self.selected_fruit_index = 0
        self.mouse_x, self.mouse_y = 0, 0
        
        # Callback functions for trackbar updates
        self.update_callbacks = {}
        
    def initialize(self) -> bool:
        """
        Initialize display environment and create windows
        
        Returns:
            True if initialization successful, False otherwise
        """
        try:
            # Set up display environment
            for key, value in DISPLAY_ENV.items():
                os.environ[key] = value
            
            # Test display capability
            test_img = np.zeros((100, 100, 3), dtype=np.uint8)
            cv2.imshow("Display Test", test_img)
            cv2.waitKey(1)
            cv2.destroyWindow("Display Test")
            
            self.logger.info("✓ Display environment setup successful")
            self.display_available = True
            return True
            
        except Exception as e:
            self.logger.error(f"⚠ Display test failed: {e}")
            self.display_available = False
            return False
    
    def create_main_window(self) -> bool:
        """
        Create main window with trackbars
        
        Returns:
            True if successful, False otherwise
        """
        if not self.display_available:
            return False
            
        try:
            cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(self.window_name, WINDOW_SIZE[0], WINDOW_SIZE[1])
            
            # Set mouse callback
            cv2.setMouseCallback(self.window_name, self._mouse_callback)
            
            self.logger.info("✓ Main window created")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Window creation failed: {e}")
            self.display_available = False
            return False
    
    def create_trackbars(self, initial_values: dict) -> None:
        """
        Create trackbars for interactive control
        
        Args:
            initial_values: Dictionary with initial values for trackbars
        """
        if not self.display_available:
            return
            
        try:
            # RGB Weight trackbar
            cv2.createTrackbar(
                TRACKBAR_NAMES['rgb_weight'], 
                self.window_name, 
                initial_values.get('rgb_weight', 40), 
                100, 
                self._create_callback('rgb_weight')
            )
            
            # Depth Plane trackbar
            cv2.createTrackbar(
                TRACKBAR_NAMES['depth_plane'], 
                self.window_name, 
                initial_values.get('depth_plane', 823), 
                2000, 
                self._create_callback('depth_plane')
            )
            
            # Confidence trackbar
            cv2.createTrackbar(
                TRACKBAR_NAMES['confidence'], 
                self.window_name, 
                initial_values.get('confidence', 70), 
                100, 
                self._create_callback('confidence')
            )
            
            # Fruit selection trackbar
            cv2.createTrackbar(
                TRACKBAR_NAMES['select_fruit'], 
                self.window_name, 
                0, 
                9, 
                self._create_callback('select_fruit')
            )
            
            self.logger.info("✓ Trackbars created")
            
        except Exception as e:
            self.logger.error(f"Error creating trackbars: {e}")
    
    def register_update_callback(self, parameter: str, callback: Callable) -> None:
        """
        Register callback for parameter updates
        
        Args:
            parameter: Parameter name ('rgb_weight', 'depth_plane', 'confidence', 'select_fruit')
            callback: Callback function to call when parameter changes
        """
        self.update_callbacks[parameter] = callback
    
    def update_display(self, rgb_detected: np.ndarray, thermal_aligned: np.ndarray,
                      fruit_mask: np.ndarray, rgb_annotated: np.ndarray,
                      detections: List[FruitDetection], fps: float,
                      system_info: dict) -> bool:
        """
        Update main display with all panels
        
        Args:
            rgb_detected: RGB frame with detections
            thermal_aligned: Thermal-RGB blended frame
            fruit_mask: Fruit segmentation mask
            rgb_annotated: RGB frame with detailed annotations
            detections: List of fruit detections
            fps: Current FPS
            system_info: System performance information
            
        Returns:
            True if display updated successfully, False otherwise
        """
        if not self.display_available:
            return False
            
        try:
            # Update selected fruit index limits
            if len(detections) > 0:
                cv2.setTrackbarMax(TRACKBAR_NAMES['select_fruit'], self.window_name, len(detections) - 1)
                self.selected_fruit_index = min(self.selected_fruit_index, len(detections) - 1)
            
            # Add system overlays to panels
            self._add_system_overlays(rgb_detected, thermal_aligned, fruit_mask, rgb_annotated, 
                                    detections, fps, system_info)
            
            # Create analysis panel
            analysis_panel = self.analysis_panel.create_panel(detections, self.selected_fruit_index)
            
            # Create enhanced display layout
            enhanced_display = self._create_enhanced_layout(
                rgb_detected, thermal_aligned, fruit_mask, rgb_annotated, analysis_panel
            )
            
            # Display the image
            cv2.imshow(self.window_name, enhanced_display)
            return True
            
        except Exception as e:
            self.logger.error(f"Display error: {e}")
            self.display_available = False
            return False
    
    def handle_key_events(self) -> Optional[str]:
        """
        Handle keyboard events
        
        Returns:
            Key action string or None
        """
        if not self.display_available:
            return None
            
        key = cv2.waitKey(1) & 0xFF
        
        if key == KEY_BINDINGS['quit']:
            return 'quit'
        elif key == KEY_BINDINGS['save']:
            return 'save'
        elif key == KEY_BINDINGS['reset']:
            return 'reset'
        elif key == KEY_BINDINGS['help']:
            return 'help'
        elif KEY_BINDINGS['fruit_1'] <= key <= KEY_BINDINGS['fruit_9']:
            # Handle fruit selection
            fruit_num = key - KEY_BINDINGS['fruit_1']
            return f'select_fruit_{fruit_num}'
        
        return None
    
    def update_trackbar_values(self, values: dict) -> None:
        """Update trackbar positions"""
        if not self.display_available:
            return
            
        try:
            for param, value in values.items():
                if param in TRACKBAR_NAMES:
                    cv2.setTrackbarPos(TRACKBAR_NAMES[param], self.window_name, int(value))
        except Exception as e:
            self.logger.error(f"Error updating trackbars: {e}")
    
    def get_selected_fruit_index(self) -> int:
        """Get currently selected fruit index"""
        return self.selected_fruit_index
    
    def set_selected_fruit_index(self, index: int) -> None:
        """Set selected fruit index"""
        self.selected_fruit_index = index
        if self.display_available:
            cv2.setTrackbarPos(TRACKBAR_NAMES['select_fruit'], self.window_name, index)
    
    def _create_callback(self, parameter: str) -> Callable:
        """Create callback function for trackbar"""
        def callback(value):
            if parameter == 'select_fruit':
                self.selected_fruit_index = value
            
            if parameter in self.update_callbacks:
                self.update_callbacks[parameter](value)
        
        return callback
    
    def _mouse_callback(self, event, x, y, flags, param):
        """Handle mouse events"""
        if event == cv2.EVENT_MOUSEMOVE:
            self.mouse_x, self.mouse_y = x, y
    
    def _add_system_overlays(self, rgb_detected: np.ndarray, thermal_aligned: np.ndarray,
                           fruit_mask: np.ndarray, rgb_annotated: np.ndarray,
                           detections: List[FruitDetection], fps: float, system_info: dict) -> None:
        """Add system information overlays to panels"""
        font = cv2.FONT_HERSHEY_SIMPLEX
        color = DISPLAY_COLORS['text_primary']
        
        # Panel 1: Detection info
        apple_count = sum(1 for d in detections if "apple" in d.class_name.lower())
        grape_count = sum(1 for d in detections if "grape" in d.class_name.lower())
        
        cv2.putText(rgb_detected, f"Detections: {apple_count} apples, {grape_count} grapes", 
                   (10, rgb_detected.shape[0] - 60), font, 0.7, color, 2)
        cv2.putText(rgb_detected, f"FPS: {fps:.1f}", 
                   (10, rgb_detected.shape[0] - 30), font, 0.7, color, 2)
        
        # Panel 2: Thermal info
        cv2.putText(thermal_aligned, f"Thermal Range: {system_info.get('temp_range', 'N/A')}", 
                   (10, thermal_aligned.shape[0] - 60), font, 0.7, color, 2)
        cv2.putText(thermal_aligned, f"Blend: RGB {system_info.get('rgb_weight', 0.4):.1f}", 
                   (10, thermal_aligned.shape[0] - 30), font, 0.7, color, 2)
        
        # Panel 3: Mask info
        if len(detections) > 0:
            mask_coverage = system_info.get('mask_coverage', 0)
            cv2.putText(fruit_mask, f"Fruit coverage: {mask_coverage:.1f}%", 
                       (10, fruit_mask.shape[0] - 30), font, 0.7, color, 2)
        
        # Panel 4: System info
        cv2.putText(rgb_annotated, f"CPU: {system_info.get('cpu_usage', 0):.1f}% | "
                   f"Temp: {system_info.get('system_temp', 0):.1f}°C", 
                   (10, rgb_annotated.shape[0] - 60), font, 0.7, color, 2)
        cv2.putText(rgb_annotated, f"Selected: Fruit {self.selected_fruit_index + 1}", 
                   (10, rgb_annotated.shape[0] - 30), font, 0.7, color, 2)
    
    def _create_enhanced_layout(self, rgb_detected: np.ndarray, thermal_aligned: np.ndarray,
                              fruit_mask: np.ndarray, rgb_annotated: np.ndarray,
                              analysis_panel: np.ndarray) -> np.ndarray:
        """Create enhanced display layout with analysis panel"""
        # Calculate panel sizes
        main_width = int(WINDOW_SIZE[0] * MAIN_AREA_RATIO)
        analysis_width = WINDOW_SIZE[0] - main_width
        
        # Create 2x2 quad for main area
        panel_width = main_width // 2
        panel_height = WINDOW_SIZE[1] // 2
        
        # Resize main panels
        rgb_panel = cv2.resize(rgb_detected, (panel_width, panel_height))
        thermal_panel = cv2.resize(thermal_aligned, (panel_width, panel_height))
        mask_panel = cv2.resize(fruit_mask, (panel_width, panel_height))
        annotated_panel = cv2.resize(rgb_annotated, (panel_width, panel_height))
        
        # Convert mask to 3-channel if needed
        if len(mask_panel.shape) == 2:
            mask_panel = cv2.cvtColor(mask_panel, cv2.COLOR_GRAY2BGR)
        
        # Add panel labels
        font = cv2.FONT_HERSHEY_SIMPLEX
        label_color = DISPLAY_COLORS['text_primary']
        
        cv2.putText(rgb_panel, PANEL_LABELS['rgb_detected'], (10, 30), font, 0.8, label_color, 2)
        cv2.putText(thermal_panel, PANEL_LABELS['thermal_aligned'], (10, 30), font, 0.8, label_color, 2)
        cv2.putText(mask_panel, PANEL_LABELS['fruit_mask'], (10, 30), font, 0.8, label_color, 2)
        cv2.putText(annotated_panel, PANEL_LABELS['thermal_analysis'], (10, 30), font, 0.8, label_color, 2)
        
        # Create main quad layout
        top_row = np.hstack([rgb_panel, thermal_panel])
        bottom_row = np.hstack([mask_panel, annotated_panel])
        main_display = np.vstack([top_row, bottom_row])
        
        # Resize analysis panel to match main display height
        analysis_panel_resized = cv2.resize(analysis_panel, (analysis_width, WINDOW_SIZE[1]))
        
        # Combine main display with analysis panel
        enhanced_display = np.hstack([main_display, analysis_panel_resized])
        
        return enhanced_display
    
    def close(self) -> None:
        """Close display windows and cleanup"""
        if self.display_available:
            cv2.destroyAllWindows()
            self.logger.info("✓ Display service closed")
    
    def is_available(self) -> bool:
        """Check if display is available"""
        return self.display_available