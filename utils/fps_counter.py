"""
FPS tracking utility
"""
import time
from typing import List

class FPSCounter:
    """Track and calculate frames per second"""
    
    def __init__(self, window_size: int = 30):
        """
        Initialize FPS counter
        
        Args:
            window_size: Number of frames to consider for FPS calculation
        """
        self.window_size = window_size
        self.frame_times: List[float] = []
    
    def tick(self) -> None:
        """Record a new frame timestamp"""
        now = time.time()
        self.frame_times.append(now)
        
        # Keep only the most recent frames
        if len(self.frame_times) > self.window_size:
            self.frame_times = self.frame_times[-self.window_size:]
    
    def get_fps(self) -> float:
        """
        Calculate current FPS
        
        Returns:
            Current frames per second
        """
        if len(self.frame_times) <= 1:
            return 0.0
            
        time_span = self.frame_times[-1] - self.frame_times[0]
        if time_span <= 0:
            return 0.0
            
        return (len(self.frame_times) - 1) / time_span
    
    def reset(self) -> None:
        """Reset the FPS counter"""
        self.frame_times.clear()