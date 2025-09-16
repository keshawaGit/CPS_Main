"""
Configuration manager for saving and loading camera control settings
"""
import json
import os
import logging
from typing import Dict, Any, Optional
from datetime import datetime

class ConfigurationManager:
    """Manages saving and loading of camera configuration settings"""
    
    def __init__(self, config_dir: str = "config"):
        self.config_dir = config_dir
        self.scheduled_config_file = os.path.join(config_dir, "scheduled_analysis.json")
        self.camera_config_file = os.path.join(config_dir, "camera_settings.json")
        self.logger = logging.getLogger(__name__)
        
        # Ensure config directory exists
        os.makedirs(config_dir, exist_ok=True)
    
    def save_camera_settings(self, camera_settings: Dict[str, Any]) -> bool:
        """
        Save current camera control settings
        
        Args:
            camera_settings: Dictionary of camera parameters and values
            
        Returns:
            True if saved successfully, False otherwise
        """
        try:
            config_data = {
                "last_updated": datetime.now().isoformat(),
                "camera_controls": camera_settings,
                "version": "1.0"
            }
            
            with open(self.camera_config_file, 'w') as f:
                json.dump(config_data, f, indent=2)
            
            self.logger.info(f"✓ Camera settings saved to {self.camera_config_file}")
            
            # Also update the main scheduled_analysis.json file
            self.update_scheduled_config_camera_settings(camera_settings)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to save camera settings: {e}")
            return False
    
    def load_camera_settings(self) -> Optional[Dict[str, Any]]:
        """
        Load saved camera control settings
        
        Returns:
            Dictionary of camera settings or None if not found
        """
        try:
            # Try to load from dedicated camera config file first
            if os.path.exists(self.camera_config_file):
                with open(self.camera_config_file, 'r') as f:
                    config_data = json.load(f)
                return config_data.get("camera_controls", {})
            
            # Fallback to scheduled_analysis.json
            if os.path.exists(self.scheduled_config_file):
                with open(self.scheduled_config_file, 'r') as f:
                    config_data = json.load(f)
                return config_data.get("camera_controls", {})
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to load camera settings: {e}")
            return None
    
    def update_scheduled_config_camera_settings(self, camera_settings: Dict[str, Any]) -> bool:
        """
        Update camera_controls section in scheduled_analysis.json
        
        Args:
            camera_settings: Dictionary of camera parameters and values
            
        Returns:
            True if updated successfully, False otherwise
        """
        try:
            # Load existing config
            if os.path.exists(self.scheduled_config_file):
                with open(self.scheduled_config_file, 'r') as f:
                    config = json.load(f)
            else:
                config = {}
            
            # Update camera controls section
            config["camera_controls"] = camera_settings
            config["camera_controls_last_updated"] = datetime.now().isoformat()
            
            # Save updated config
            with open(self.scheduled_config_file, 'w') as f:
                json.dump(config, f, indent=2)
            
            self.logger.info(f"✓ Updated camera controls in {self.scheduled_config_file}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to update scheduled config: {e}")
            return False
    
    def get_capture_settings(self) -> Dict[str, Any]:
        """Get capture settings from configuration"""
        try:
            if os.path.exists(self.scheduled_config_file):
                with open(self.scheduled_config_file, 'r') as f:
                    config = json.load(f)
                return config.get("capture_settings", {})
            return {}
        except Exception as e:
            self.logger.error(f"Failed to load capture settings: {e}")
            return {}
    
    def update_capture_settings(self, capture_settings: Dict[str, Any]) -> bool:
        """Update capture settings in configuration"""
        try:
            # Load existing config
            if os.path.exists(self.scheduled_config_file):
                with open(self.scheduled_config_file, 'r') as f:
                    config = json.load(f)
            else:
                config = {}
            
            # Update capture settings
            config["capture_settings"] = capture_settings
            config["capture_settings_last_updated"] = datetime.now().isoformat()
            
            # Save updated config
            with open(self.scheduled_config_file, 'w') as f:
                json.dump(config, f, indent=2)
            
            self.logger.info(f"✓ Updated capture settings in {self.scheduled_config_file}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to update capture settings: {e}")
            return False


# Global configuration manager instance
config_manager = ConfigurationManager()
