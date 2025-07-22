"""
Plot generation utilities for analysis visualization
"""
import cv2
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.backends.backend_agg import FigureCanvasAgg
from typing import Optional
import logging

from models.detection_result import ColorData
from config.constants import CHART_COLORS

class PlotGenerator:
    """Generate plots and charts for analysis visualization"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
    
    def create_color_distribution_plot(self, color_data: ColorData, 
                                     figure_size: tuple = (3, 4)) -> Optional[np.ndarray]:
        """
        Create a vertical bar chart for color distribution
        
        Args:
            color_data: ColorData object with percentages
            figure_size: Size of the matplotlib figure
            
        Returns:
            OpenCV image array or None if creation fails
        """
        try:
            fig, ax = plt.subplots(figsize=figure_size)
            
            colors = ['red', 'yellow', 'green']
            values = [color_data.red_percent, color_data.yellow_percent, color_data.green_percent]
            bar_colors = [CHART_COLORS['red'], CHART_COLORS['yellow'], CHART_COLORS['green']]
            
            bars = ax.bar(colors, values, color=bar_colors, alpha=0.8)
            
            # Add value labels on bars
            for bar, value in zip(bars, values):
                height = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2., height + 0.5,
                        f'{value:.1f}%', ha='center', va='bottom', 
                        fontsize=10, fontweight='bold')
            
            ax.set_ylabel('Percentage (%)', fontsize=12)
            ax.set_title('Color Distribution', fontsize=14, fontweight='bold')
            ax.set_ylim(0, 100)
            ax.grid(True, alpha=0.3)
            
            # Convert plot to OpenCV image
            plot_image = self._fig_to_opencv(fig)
            plt.close(fig)
            
            return plot_image
            
        except Exception as e:
            self.logger.error(f"Error creating color distribution plot: {e}")
            return None
    
    def create_temperature_histogram(self, temperatures: np.ndarray,
                                   figure_size: tuple = (4, 3)) -> Optional[np.ndarray]:
        """
        Create temperature distribution histogram
        
        Args:
            temperatures: Array of temperature values
            figure_size: Size of the matplotlib figure
            
        Returns:
            OpenCV image array or None if creation fails
        """
        try:
            if len(temperatures) == 0:
                return None
                
            fig, ax = plt.subplots(figsize=figure_size)
            
            ax.hist(temperatures, bins=20, alpha=0.7, color='red', edgecolor='black')
            ax.set_xlabel('Temperature (°C)', fontsize=12)
            ax.set_ylabel('Frequency', fontsize=12)
            ax.set_title('Temperature Distribution', fontsize=14, fontweight='bold')
            ax.grid(True, alpha=0.3)
            
            # Add statistics
            mean_temp = np.mean(temperatures)
            std_temp = np.std(temperatures)
            ax.axvline(mean_temp, color='blue', linestyle='--', 
                      label=f'Mean: {mean_temp:.1f}°C')
            ax.legend()
            
            plot_image = self._fig_to_opencv(fig)
            plt.close(fig)
            
            return plot_image
            
        except Exception as e:
            self.logger.error(f"Error creating temperature histogram: {e}")
            return None
    
    def create_fst_comparison(self, fst_values: list, fruit_names: list,
                            figure_size: tuple = (4, 3)) -> Optional[np.ndarray]:
        """
        Create FST comparison chart
        
        Args:
            fst_values: List of FST values
            fruit_names: List of corresponding fruit names
            figure_size: Size of the matplotlib figure
            
        Returns:
            OpenCV image array or None if creation fails
        """
        try:
            if len(fst_values) == 0:
                return None
                
            fig, ax = plt.subplots(figsize=figure_size)
            
            # Create color map for different fruits
            colors = ['#FF6B6B' if 'apple' in name.lower() else '#9B59B6' 
                     for name in fruit_names]
            
            bars = ax.bar(range(len(fst_values)), fst_values, color=colors, alpha=0.8)
            
            # Add value labels
            for i, (bar, value) in enumerate(zip(bars, fst_values)):
                height = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2., height + 0.5,
                        f'{value:.1f}°C', ha='center', va='bottom', fontsize=9)
            
            ax.set_xlabel('Fruit Index', fontsize=12)
            ax.set_ylabel('FST (°C)', fontsize=12)
            ax.set_title('Fruit Surface Temperature Comparison', fontsize=14, fontweight='bold')
            ax.set_xticks(range(len(fruit_names)))
            ax.set_xticklabels([f'{i+1}' for i in range(len(fruit_names))])
            ax.grid(True, alpha=0.3)
            
            plot_image = self._fig_to_opencv(fig)
            plt.close(fig)
            
            return plot_image
            
        except Exception as e:
            self.logger.error(f"Error creating FST comparison: {e}")
            return None
    
    def _fig_to_opencv(self, fig) -> np.ndarray:
        """
        Convert matplotlib figure to OpenCV image
        
        Args:
            fig: Matplotlib figure object
            
        Returns:
            OpenCV image array (BGR format)
        """
    def _fig_to_opencv(self, fig) -> np.ndarray:
        """
        Convert matplotlib figure to OpenCV image
        
        Args:
            fig: Matplotlib figure object
            
        Returns:
            OpenCV image array (BGR format)
        """
        # Draw the figure on canvas
        canvas = FigureCanvasAgg(fig)
        canvas.draw()
        renderer = canvas.get_renderer()
        raw_data = renderer.tostring_rgb()
        size = canvas.get_width_height()
        
        # Convert to numpy array and reshape
        plot_image = np.frombuffer(raw_data, dtype=np.uint8)
        plot_image = plot_image.reshape(size[1], size[0], 3)
        
        # Convert RGB to BGR for OpenCV
        plot_image = cv2.cvtColor(plot_image, cv2.COLOR_RGB2BGR)
        
        return plot_image