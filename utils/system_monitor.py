"""
System monitoring utilities
"""
import psutil
from models.detection_result import SystemStatus

class SystemMonitor:
    """Monitor system performance metrics"""
    
    def __init__(self):
        self.status = SystemStatus(0, 0, 0)
    
    def update(self) -> SystemStatus:
        """Update system status metrics"""
        try:
            self.status.cpu_usage = psutil.cpu_percent(interval=0.1)
            self.status.memory_usage = psutil.virtual_memory().percent
            
            # Try to get temperature from thermal zone
            try:
                with open('/sys/class/thermal/thermal_zone0/temp', 'r') as f:
                    self.status.temperature = int(f.read()) / 1000.0
            except:
                self.status.temperature = 0
                
        except Exception:
            # Keep previous values if update fails
            pass
            
        return self.status
    
    def is_overloaded(self, cpu_threshold: float = 85, 
                     memory_threshold: float = 85, 
                     temp_threshold: float = 70) -> bool:
        """Check if system is currently overloaded"""
        return self.status.is_overloaded(cpu_threshold, memory_threshold, temp_threshold)