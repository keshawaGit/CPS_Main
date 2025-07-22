"""
Analysis panel UI component for detailed fruit analysis
"""
import cv2
import numpy as np
from typing import List, Optional
import logging

from models.detection_result import FruitDetection, ColorData
from ui.plot_generator import PlotGenerator
from config.constants import DISPLAY_COLORS

class AnalysisPanel:
    """Right-side analysis panel with fruit selection and detailed analysis"""
    
    def __init__(self, panel_width: int = 400, panel_height: int = 1080, 
                 logger: Optional[logging.Logger] = None):
        self.panel_width = panel_width
        self.panel_height = panel_height
        self.logger = logger or logging.getLogger(__name__)
        self.plot_generator = PlotGenerator(logger)
        
    def create_panel(self, detections: List[FruitDetection], 
                    selected_index: int) -> np.ndarray:
        """
        Create analysis panel with fruit selection and detailed analysis
        
        Args:
            detections: List of fruit detections
            selected_index: Currently selected fruit index
            
        Returns:
            Panel image as numpy array
        """
        # Create white background
        panel = np.ones((self.panel_height, self.panel_width, 3), dtype=np.uint8) * 255
        
        # Add title
        self._add_title(panel)
        
        if not detections or len(detections) == 0:
            self._add_no_fruits_message(panel)
            return panel
        
        # Ensure selected index is valid
        selected_index = min(selected_index, len(detections) - 1)
        
        y_offset = self._add_fruit_list(panel, detections, selected_index)
        y_offset = self._add_selected_fruit_analysis(panel, detections, selected_index, y_offset)
        self._add_instructions(panel)
        
        return panel
    
    def _add_title(self, panel: np.ndarray) -> None:
        """Add panel title"""
        cv2.putText(panel, "Fruit Analysis Panel", (10, 30), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, DISPLAY_COLORS['text_primary'], 2)
    
    def _add_no_fruits_message(self, panel: np.ndarray) -> None:
        """Add message when no fruits are detected"""
        cv2.putText(panel, "No fruits detected", (10, 80), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, DISPLAY_COLORS['error'], 2)
    
    def _add_fruit_list(self, panel: np.ndarray, detections: List[FruitDetection], 
                       selected_index: int) -> int:
        """
        Add list of detected fruits
        
        Returns:
            Y offset for next section
        """
        y_offset = 70
        cv2.putText(panel, f"Detected Fruits ({len(detections)}):", (10, y_offset), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, DISPLAY_COLORS['text_primary'], 2)
        
        y_offset += 30
        for i, detection in enumerate(detections):
            class_name = detection.class_name
            confidence = detection.confidence
            color = DISPLAY_COLORS['success'] if i == selected_index else DISPLAY_COLORS['text_secondary']
            marker = ">>>" if i == selected_index else "   "
            
            text = f"{marker} {i+1}. {class_name.title()} ({confidence:.2f})"
            cv2.putText(panel, text, (10, y_offset), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
            y_offset += 25
        
        return y_offset + 20
    
    def _add_selected_fruit_analysis(self, panel: np.ndarray, detections: List[FruitDetection],
                                   selected_index: int, y_offset: int) -> int:
        """
        Add detailed analysis for selected fruit
        
        Returns:
            Y offset for next section
        """
        if selected_index >= len(detections):
            return y_offset
            
        selected_fruit = detections[selected_index]
        
        # Separator line
        cv2.line(panel, (10, y_offset), (self.panel_width-10, y_offset), 
                DISPLAY_COLORS['text_primary'], 1)
        y_offset += 30
        
        # Selected fruit header
        cv2.putText(panel, f"Selected: {selected_fruit.class_name.title()}", (10, y_offset), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, DISPLAY_COLORS['success'], 2)
        y_offset += 40
        
        # Thermal analysis
        y_offset = self._add_thermal_analysis(panel, selected_fruit, y_offset)
        
        # FST analysis
        y_offset = self._add_fst_analysis(panel, selected_fruit, y_offset)
        
        # Color analysis and graph
        y_offset = self._add_color_analysis(panel, selected_fruit, y_offset)
        
        return y_offset
    
    def _add_thermal_analysis(self, panel: np.ndarray, fruit: FruitDetection, 
                            y_offset: int) -> int:
        """Add thermal statistics section"""
        cv2.putText(panel, "Thermal Analysis:", (10, y_offset), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, DISPLAY_COLORS['text_primary'], 2)
        y_offset += 25
        
        thermal_stats = fruit.thermal_stats
        temp_info = [
            f"Mean: {thermal_stats.mean:.1f}°C",
            f"Min: {thermal_stats.min:.1f}°C",
            f"Max: {thermal_stats.max:.1f}°C",
            f"Std: {thermal_stats.std:.1f}°C"
        ]
        
        for info in temp_info:
            cv2.putText(panel, info, (20, y_offset), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, DISPLAY_COLORS['text_primary'], 1)
            y_offset += 20
        
        return y_offset + 15
    
    def _add_fst_analysis(self, panel: np.ndarray, fruit: FruitDetection, 
                         y_offset: int) -> int:
        """Add FST analysis section"""
        fst_data = fruit.fst_data
        if not fst_data:
            return y_offset
            
        cv2.putText(panel, "FST Analysis:", (10, y_offset), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, DISPLAY_COLORS['text_primary'], 2)
        y_offset += 25
        
        fst_info = [
            f"FST: {fst_data.fst:.1f}°C" if fst_data.fst else "FST: N/A",
            f"Range: {fst_data.min_temp:.1f}-{fst_data.max_temp:.1f}°C" if fst_data.min_temp else "Range: N/A"
        ]
        
        for info in fst_info:
            cv2.putText(panel, info, (20, y_offset), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 150), 1)
            y_offset += 20
        
        return y_offset + 20
    
    def _add_color_analysis(self, panel: np.ndarray, fruit: FruitDetection, 
                          y_offset: int) -> int:
        """Add color analysis section with graph"""
        color_data = fruit.color_data
        if not color_data:
            return y_offset
            
        cv2.putText(panel, "Color Distribution:", (10, y_offset), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, DISPLAY_COLORS['text_primary'], 2)
        y_offset += 25
        
        # Display color percentages
        color_info = [
            f"Red: {color_data.red_percent:.1f}%",
            f"Yellow: {color_data.yellow_percent:.1f}%", 
            f"Green: {color_data.green_percent:.1f}%"
        ]
        
        colors = [(0, 0, 200), (0, 200, 200), (0, 150, 0)]
        for info, color in zip(color_info, colors):
            cv2.putText(panel, info, (20, y_offset), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
            y_offset += 20
        
        # Create and add color distribution graph
        try:
            color_plot = self.plot_generator.create_color_distribution_plot(color_data)
            
            if color_plot is not None:
                # Resize plot to fit in panel
                plot_height = 250
                plot_width = min(self.panel_width - 40, 300)
                color_plot_resized = cv2.resize(color_plot, (plot_width, plot_height))
                
                # Position for graph
                graph_y = y_offset + 20
                graph_x = (self.panel_width - plot_width) // 2
                
                # Ensure graph fits in panel
                if graph_y + plot_height < self.panel_height - 100:
                    panel[graph_y:graph_y+plot_height, graph_x:graph_x+plot_width] = color_plot_resized
                    y_offset = graph_y + plot_height + 20
                
        except Exception as e:
            self.logger.error(f"Error adding color graph: {e}")
            cv2.putText(panel, "Graph Error", (20, y_offset + 30), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, DISPLAY_COLORS['error'], 1)
        
        return y_offset
    
    def _add_instructions(self, panel: np.ndarray) -> None:
        """Add control instructions at bottom"""
        instructions = [
            "Controls:",
            "Mouse: Hover to select fruit",
            "Numbers 1-9: Select fruit",
            "'q': Quit, 's': Save",
            "'r': Reset settings"
        ]
        
        start_y = self.panel_height - (len(instructions) * 20 + 20)
        for i, instruction in enumerate(instructions):
            color = DISPLAY_COLORS['text_primary'] if i == 0 else DISPLAY_COLORS['text_secondary']
            weight = 2 if i == 0 else 1
            cv2.putText(panel, instruction, (10, start_y + i * 20), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, weight)
    
    def get_panel_dimensions(self) -> tuple:
        """Get panel dimensions"""
        return (self.panel_width, self.panel_height)