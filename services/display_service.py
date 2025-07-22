"""
Display service with web-based UI controls only
"""
import cv2
import numpy as np
import os
from typing import Optional, Tuple, List, Callable
import logging

from models.detection_result import FruitDetection, AnalysisResults
from ui.web_control_panel import WebControlPanel
from config.settings import WINDOW_SIZE, DISPLAY_ENV
from config.constants import DISPLAY_COLORS, PANEL_LABELS, KEY_BINDINGS

class DisplayService:
    """Manage display windows with web-based control panel only"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        self.window_name = "Enhanced Thermal Fruit Analysis - Main Display"
        self.display_available = False
        self.selected_fruit_index = 0
        self.mouse_x, self.mouse_y = 0, 0
        
        # Web-based UI control panel only
        self.web_panel = WebControlPanel(port=5000, logger=logger)
        
        # Callback functions for parameter updates
        self.parameter_callbacks = {}
    
    def initialize(self) -> bool:
        """
        Initialize display environment and web control panel
        
        Returns:
            True if initialization successful, False otherwise
        """
        try:
            # Set up display environment for OpenCV
            for key, value in DISPLAY_ENV.items():
                os.environ[key] = value
            
            # Initialize web control panel
            if not self.web_panel.initialize():
                self.logger.error("❌ Web control panel initialization failed")
                return False
            
            self.logger.info("✓ Display environment setup successful")
            self.display_available = True
            return True
            
        except Exception as e:
            self.logger.error(f"⚠ Display initialization failed: {e}")
            self.display_available = False
            return False
    
    def create_main_window(self) -> bool:
        """
        Create main OpenCV window and start web control panel
        
        Returns:
            True if successful, False otherwise
        """
        if not self.display_available:
            return False
            
        try:
            # Create OpenCV window
            cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(self.window_name, WINDOW_SIZE[0], WINDOW_SIZE[1])
            
            # Set mouse callback
            cv2.setMouseCallback(self.window_name, self._mouse_callback)
            
            # Start web control panel
            self.web_panel.start()
            
            # Get IP addresses for remote access
            import socket
            try:
                hostname = socket.gethostname()
                local_ip = socket.gethostbyname(hostname)
                self.logger.info("✓ Main window created and web control panel started")
                self.logger.info(f"✓ Web panel: http://localhost:5000")
                self.logger.info(f"✓ Remote access: http://{local_ip}:5000")
                
                # Try to get network IP
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                network_ip = s.getsockname()[0]
                s.close()
                if network_ip != local_ip:
                    self.logger.info(f"✓ Network access: http://{network_ip}:5000")
            except Exception as e:
                self.logger.warning(f"Could not determine IP addresses: {e}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Window creation failed: {e}")
            self.display_available = False
            return False
    
    def register_parameter_callback(self, parameter: str, callback: Callable) -> None:
        """
        Register callback for parameter updates from web UI
        
        Args:
            parameter: Parameter name ('rgb_weight', 'depth_plane', 'confidence')
            callback: Callback function to call when parameter changes
        """
        self.parameter_callbacks[parameter] = callback
        self.web_panel.register_parameter_callback(parameter, callback)
    
    def register_fruit_selection_callback(self, callback: Callable) -> None:
        """Register callback for fruit selection changes from web UI"""
        self.web_panel.register_fruit_selection_callback(callback)
    
    def update_display(self, rgb_detected: np.ndarray, thermal_aligned: np.ndarray,
                      fruit_mask: np.ndarray, rgb_annotated: np.ndarray,
                      detections: List[FruitDetection], fps: float,
                      system_info: dict) -> bool:
        """
        Update main display and web control panel
        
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
            # Update web control panel with new detections
            self.web_panel.update_detections(detections)
            
            # Add system overlays to panels
            self._add_system_overlays(rgb_detected, thermal_aligned, fruit_mask, rgb_annotated, 
                                    detections, fps, system_info)
            
            # Create quad display layout
            quad_display = self._create_quad_layout(
                rgb_detected, thermal_aligned, fruit_mask, rgb_annotated
            )
            
            # Display the image
            cv2.imshow(self.window_name, quad_display)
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
        elif key == KEY_BINDINGS['help']:
            return 'help'
        elif key == ord('w'):  # Open web panel in browser
            return 'open_web_panel'
        elif key == ord('l'):  # Force log current detections
            return 'force_log'
        elif key == ord('i'):  # Show log statistics
            return 'show_log_stats'
        elif key == ord('t'):  # Toggle auto logging
            return 'toggle_auto_log'
        elif key == ord('r'):  # Change log interval
            return 'change_log_interval'
        elif KEY_BINDINGS['fruit_1'] <= key <= KEY_BINDINGS['fruit_9']:
            # Handle fruit selection
            fruit_num = key - KEY_BINDINGS['fruit_1']
            return f'select_fruit_{fruit_num}'
        
        return None
    
    def update_selected_fruit(self, index: int, detections: List[FruitDetection]) -> None:
        """Update selected fruit in web control panel"""
        self.selected_fruit_index = index
        self.web_panel.update_selected_fruit(index)
    
    def get_selected_fruit_index(self) -> int:
        """Get currently selected fruit index"""
        return self.selected_fruit_index
    
    def set_selected_fruit_index(self, index: int) -> None:
        """Set selected fruit index"""
        self.selected_fruit_index = index
        self.web_panel.update_selected_fruit(index)
    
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
        cv2.putText(thermal_aligned, f"RGB Weight: {system_info.get('rgb_weight', 0.4):.1f}", 
                   (10, thermal_aligned.shape[0] - 30), font, 0.7, color, 2)
        
        # Panel 3: Mask info
        if len(detections) > 0:
            mask_coverage = system_info.get('mask_coverage', 0)
            cv2.putText(fruit_mask, f"Coverage: {mask_coverage:.1f}%", 
                       (10, fruit_mask.shape[0] - 30), font, 0.7, color, 2)
        
        # Panel 4: Enhanced analysis visualization
        self._add_analysis_visualization(rgb_annotated, detections, system_info)
    
    def _add_analysis_visualization(self, rgb_annotated: np.ndarray, 
                                   detections: List[FruitDetection], system_info: dict) -> None:
        """Add minimal system info - FST and color data shown in main annotations"""
        height, width = rgb_annotated.shape[:2]
        font = cv2.FONT_HERSHEY_SIMPLEX
        
        # Add minimal system info at bottom
        system_y = height - 40
        cpu_temp_text = f"CPU: {system_info.get('cpu_usage', 0):.1f}% | Temp: {system_info.get('system_temp', 0):.1f}°C"
        cv2.putText(rgb_annotated, cpu_temp_text, (10, system_y), font, 0.5, (200, 200, 200), 1)
        
        # Selected fruit indicator
        if len(detections) > 0 and self.selected_fruit_index < len(detections):
            selected_fruit = detections[self.selected_fruit_index]
            selected_text = f"Selected: {selected_fruit.class_name.title()} #{self.selected_fruit_index + 1}"
            cv2.putText(rgb_annotated, selected_text, (10, system_y + 20), font, 0.5, (0, 255, 255), 1)
    
    def _get_fst_color(self, fst_value: float) -> tuple:
        """Get color for FST value based on temperature ranges"""
        if fst_value < 10:
            return (255, 0, 0)    # Blue - too cold
        elif fst_value < 15:
            return (255, 255, 0)  # Cyan - cool
        elif fst_value <= 25:
            return (0, 255, 0)    # Green - normal
        elif fst_value <= 30:
            return (0, 255, 255)  # Yellow - warm
        else:
            return (0, 0, 255)    # Red - hot
    
    def _get_dominant_color(self, color_data) -> str:
        """Get the dominant color name"""
        colors = {
            'Red': color_data.red_percent,
            'Yellow': color_data.yellow_percent,
            'Green': color_data.green_percent
        }
        return max(colors, key=colors.get)
    
    def _get_color_rgb(self, color_name: str) -> tuple:
        """Get BGR color tuple for OpenCV"""
        color_map = {
            'Red': (0, 0, 255),
            'Yellow': (0, 255, 255),
            'Green': (0, 255, 0)
        }
        return color_map.get(color_name, (255, 255, 255))
    
    def _add_color_legend(self, img: np.ndarray, width: int, height: int) -> None:
        """Add color and FST legends"""
        legend_x = width - 180
        legend_y = height - 120
        
        # FST legend
        cv2.putText(img, "FST Legend:", (legend_x, legend_y), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
        
        fst_ranges = [
            ("<10°C", (255, 0, 0)),
            ("10-15°C", (255, 255, 0)),
            ("15-25°C", (0, 255, 0)),
            ("25-30°C", (0, 255, 255)),
            (">30°C", (0, 0, 255))
        ]
        
        for i, (temp_range, color) in enumerate(fst_ranges):
            y_pos = legend_y + 15 + (i * 12)
            cv2.circle(img, (legend_x + 10, y_pos), 4, color, -1)
            cv2.putText(img, temp_range, (legend_x + 20, y_pos + 3), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.3, (200, 200, 200), 1)
        
        # Color legend
        color_legend_y = legend_y + 80
        cv2.putText(img, "Color:", (legend_x, color_legend_y), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 255, 255), 1)
        
        colors = [("Red", (0, 0, 255)), ("Yellow", (0, 255, 255)), ("Green", (0, 255, 0))]
        for i, (color_name, color_bgr) in enumerate(colors):
            y_pos = color_legend_y + 15 + (i * 12)
            cv2.circle(img, (legend_x + 10, y_pos), 4, color_bgr, -1)
            cv2.putText(img, color_name, (legend_x + 20, y_pos + 3), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.3, (200, 200, 200), 1)
    
    def _create_quad_layout(self, rgb_detected: np.ndarray, thermal_aligned: np.ndarray,
                           fruit_mask: np.ndarray, rgb_annotated: np.ndarray) -> np.ndarray:
        """Create 2x2 quad display layout"""
        # Calculate panel sizes for full window
        panel_width = WINDOW_SIZE[0] // 2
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
        cv2.putText(annotated_panel, "FST & Color Analysis", (10, 30), font, 0.8, label_color, 2)
        
        # Create quad layout
        top_row = np.hstack([rgb_panel, thermal_panel])
        bottom_row = np.hstack([mask_panel, annotated_panel])
        quad_display = np.vstack([top_row, bottom_row])
        
        return quad_display
    
    def close(self) -> None:
        """Close display windows and cleanup"""
        if self.web_panel:
            self.web_panel.stop()
            
        if self.display_available:
            cv2.destroyAllWindows()
            self.logger.info("✓ Display service closed")
    
    def is_available(self) -> bool:
        """Check if display is available"""
        return self.display_available