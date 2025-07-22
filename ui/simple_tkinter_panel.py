"""
Simple tkinter control panel without threading issues
"""
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Optional, Callable, List, Dict
import logging
import json
import os
from datetime import datetime

from models.detection_result import FruitDetection, ColorData, FSTData
from config.settings import EXPORTS_DIR

class SimpleTkinterPanel:
    """Simple tkinter control panel that runs in main thread"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        self.root = None
        self.running = False
        
        # UI Variables (will be initialized after root window)
        self.rgb_weight_var = None
        self.depth_plane_var = None
        self.confidence_var = None
        
        # Data storage
        self.current_detections: List[FruitDetection] = []
        self.selected_fruit_index = 0
        
        # Callback functions
        self.parameter_callbacks: Dict[str, Callable] = {}
        self.fruit_selection_callback: Optional[Callable] = None
        
        # UI Components
        self.fruit_dropdown = None
        self.analysis_text = None
        
    def initialize(self) -> bool:
        """Initialize the control panel UI"""
        try:
            # Set display environment for SSH/remote access
            import os
            if 'DISPLAY' not in os.environ:
                os.environ['DISPLAY'] = ':0'
            
            self.root = tk.Toplevel()  # Use Toplevel instead of Tk() to avoid conflicts
            self.root.title("Thermal Fruit Analysis Control Panel")
            self.root.geometry("400x600")
            self.root.resizable(True, True)
            
            # Position on right side
            try:
                self.root.update_idletasks()
                screen_width = self.root.winfo_screenwidth()
                self.root.geometry(f"400x600+{screen_width-420}+50")
            except:
                pass
            
            # Initialize tkinter variables
            self.rgb_weight_var = tk.DoubleVar(value=40.0)
            self.depth_plane_var = tk.IntVar(value=823)
            self.confidence_var = tk.DoubleVar(value=70.0)
            
            # Create widgets
            self._create_simple_widgets()
            
            # Force window to appear
            self.root.lift()
            self.root.attributes('-topmost', True)
            self.root.after_idle(self.root.attributes, '-topmost', False)
            self.root.update()
            
            self.logger.info("✓ Simple tkinter panel initialized")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize simple tkinter panel: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _create_simple_widgets(self) -> None:
        """Create simplified widgets"""
        # Main frame
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Title
        title_label = ttk.Label(main_frame, text="Fruit Analysis Control", 
                               font=("Arial", 14, "bold"))
        title_label.pack(pady=(0, 15))
        
        # Parameters frame
        params_frame = ttk.LabelFrame(main_frame, text="Parameters", padding=10)
        params_frame.pack(fill=tk.X, pady=(0, 10))
        
        # RGB Weight
        ttk.Label(params_frame, text="RGB Weight (%):").pack(anchor=tk.W)
        self.rgb_scale = ttk.Scale(params_frame, from_=0, to=100, 
                                  orient=tk.HORIZONTAL, length=300)
        self.rgb_scale.set(40)
        self.rgb_scale.pack(fill=tk.X, pady=(2, 10))
        self.rgb_scale.configure(command=self._on_rgb_change)
        
        # Depth Plane
        ttk.Label(params_frame, text="Depth Plane (mm):").pack(anchor=tk.W)
        self.depth_scale = ttk.Scale(params_frame, from_=0, to=2000, 
                                    orient=tk.HORIZONTAL, length=300)
        self.depth_scale.set(823)
        self.depth_scale.pack(fill=tk.X, pady=(2, 10))
        self.depth_scale.configure(command=self._on_depth_change)
        
        # Confidence
        ttk.Label(params_frame, text="Confidence (%):").pack(anchor=tk.W)
        self.conf_scale = ttk.Scale(params_frame, from_=0, to=100, 
                                   orient=tk.HORIZONTAL, length=300)
        self.conf_scale.set(70)
        self.conf_scale.pack(fill=tk.X, pady=(2, 10))
        self.conf_scale.configure(command=self._on_conf_change)
        
        # Fruit selection
        fruit_frame = ttk.LabelFrame(main_frame, text="Fruit Selection", padding=10)
        fruit_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(fruit_frame, text="Select Fruit:").pack(anchor=tk.W)
        self.fruit_dropdown = ttk.Combobox(fruit_frame, state="readonly", width=35)
        self.fruit_dropdown.set("No fruits detected")
        self.fruit_dropdown.pack(fill=tk.X, pady=(5, 10))
        self.fruit_dropdown.bind('<<ComboboxSelected>>', self._on_fruit_change)
        
        # Quick buttons
        btn_frame = ttk.Frame(fruit_frame)
        btn_frame.pack(fill=tk.X)
        ttk.Label(btn_frame, text="Quick:").pack(side=tk.LEFT)
        for i in range(1, 6):
            btn = ttk.Button(btn_frame, text=str(i), width=3,
                           command=lambda x=i-1: self._select_fruit(x))
            btn.pack(side=tk.LEFT, padx=2)
        
        # Analysis display
        analysis_frame = ttk.LabelFrame(main_frame, text="Analysis", padding=10)
        analysis_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Text widget with scrollbar
        text_frame = ttk.Frame(analysis_frame)
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        self.analysis_text = tk.Text(text_frame, height=12, wrap=tk.WORD, 
                                    font=("Courier", 9))
        scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, 
                                 command=self.analysis_text.yview)
        self.analysis_text.configure(yscrollcommand=scrollbar.set)
        
        self.analysis_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.analysis_text.insert(tk.END, "Select a fruit to view analysis...\n\nControls:\n- Use sliders to adjust parameters\n- Select fruits from dropdown\n- Analysis updates automatically")
        self.analysis_text.configure(state=tk.DISABLED)
        
        # Action buttons
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X)
        
        ttk.Button(btn_frame, text="Export Data", 
                  command=self._export_data).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(btn_frame, text="Reset", 
                  command=self._reset_params).pack(side=tk.LEFT, padx=(0, 5))
        ttk.Button(btn_frame, text="Help", 
                  command=self._show_help).pack(side=tk.RIGHT)
        
        # Setup close handler
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)
    
    def start(self) -> None:
        """Start the panel (no threading)"""
        self.running = True
        if self.root:
            self.root.deiconify()
            self.logger.info("✓ Simple tkinter panel started")
    
    def update(self) -> None:
        """Update the panel (call this from main thread)"""
        if self.root and self.running:
            try:
                self.root.update()
            except:
                self.running = False
    
    def update_detections(self, detections: List[FruitDetection]) -> None:
        """Update detected fruits"""
        if not self.running or not self.root:
            return
            
        self.current_detections = detections
        
        # Update dropdown
        fruit_options = []
        for i, detection in enumerate(detections):
            fruit_options.append(f"{i+1}. {detection.class_name.title()} ({detection.confidence:.2f})")
        
        if not fruit_options:
            fruit_options = ["No fruits detected"]
        
        if self.fruit_dropdown:
            self.fruit_dropdown['values'] = fruit_options
            if self.selected_fruit_index < len(fruit_options):
                self.fruit_dropdown.set(fruit_options[self.selected_fruit_index])
    
    def update_selected_fruit(self, index: int) -> None:
        """Update selected fruit analysis"""
        if not self.running or not self.root or not self.analysis_text:
            return
            
        self.selected_fruit_index = index
        
        if index < len(self.current_detections):
            detection = self.current_detections[index]
            
            # Update analysis text
            self.analysis_text.configure(state=tk.NORMAL)
            self.analysis_text.delete(1.0, tk.END)
            
            analysis_text = f"=== {detection.class_name.upper()} ANALYSIS ===\n\n"
            analysis_text += f"Confidence: {detection.confidence:.3f}\n\n"
            
            # Thermal stats
            stats = detection.thermal_stats
            analysis_text += f"THERMAL ANALYSIS:\n"
            analysis_text += f"  Min: {stats.min:.2f}°C\n"
            analysis_text += f"  Max: {stats.max:.2f}°C\n"
            analysis_text += f"  Mean: {stats.mean:.2f}°C\n"
            analysis_text += f"  Std: {stats.std:.2f}°C\n"
            analysis_text += f"  Pixels: {stats.count}\n\n"
            
            # FST data
            if detection.fst_data and detection.fst_data.fst:
                fst = detection.fst_data
                analysis_text += f"FST ANALYSIS:\n"
                analysis_text += f"  FST: {fst.fst:.2f}°C\n"
                analysis_text += f"  Range: {fst.min_temp:.1f}-{fst.max_temp:.1f}°C\n\n"
            
            # Color data
            if detection.color_data:
                color = detection.color_data
                analysis_text += f"COLOR ANALYSIS:\n"
                analysis_text += f"  Red: {color.red_percent:.1f}%\n"
                analysis_text += f"  Yellow: {color.yellow_percent:.1f}%\n"
                analysis_text += f"  Green: {color.green_percent:.1f}%\n\n"
                
                # Dominant color
                colors = {'Red': color.red_percent, 'Yellow': color.yellow_percent, 'Green': color.green_percent}
                dominant = max(colors, key=colors.get)
                analysis_text += f"  Dominant: {dominant}\n"
            
            self.analysis_text.insert(tk.END, analysis_text)
            self.analysis_text.configure(state=tk.DISABLED)
    
    def register_parameter_callback(self, parameter: str, callback: Callable) -> None:
        """Register parameter callback"""
        self.parameter_callbacks[parameter] = callback
    
    def register_fruit_selection_callback(self, callback: Callable) -> None:
        """Register fruit selection callback"""
        self.fruit_selection_callback = callback
    
    # Event handlers
    def _on_rgb_change(self, value):
        if 'rgb_weight' in self.parameter_callbacks:
            self.parameter_callbacks['rgb_weight'](float(value))
    
    def _on_depth_change(self, value):
        if 'depth_plane' in self.parameter_callbacks:
            self.parameter_callbacks['depth_plane'](int(float(value)))
    
    def _on_conf_change(self, value):
        if 'confidence' in self.parameter_callbacks:
            self.parameter_callbacks['confidence'](float(value))
    
    def _on_fruit_change(self, event):
        selection = self.fruit_dropdown.get()
        if selection and selection != "No fruits detected":
            try:
                index = int(selection.split('.')[0]) - 1
                self._select_fruit(index)
            except:
                pass
    
    def _select_fruit(self, index):
        if index < len(self.current_detections):
            self.selected_fruit_index = index
            if self.fruit_selection_callback:
                self.fruit_selection_callback(index)
    
    def _export_data(self):
        messagebox.showinfo("Export", "Use main app 's' key or web panel to export data")
    
    def _reset_params(self):
        self.rgb_scale.set(40)
        self.depth_scale.set(823)
        self.conf_scale.set(70)
        messagebox.showinfo("Reset", "Parameters reset to defaults")
    
    def _show_help(self):
        help_text = """Thermal Fruit Analysis Control Panel

Sliders:
• RGB Weight: Thermal/RGB blend (0-100%)
• Depth Plane: Thermal alignment (0-2000mm)  
• Confidence: Detection threshold (0-100%)

Fruit Selection:
• Dropdown: Select detected fruits
• Quick buttons: Fast selection (1-5)

Analysis shows thermal, FST, and color data for selected fruit.

Use main window 't' key to toggle panel types."""
        messagebox.showinfo("Help", help_text)
    
    def _on_closing(self):
        if self.root:
            self.root.withdraw()  # Hide instead of destroy
    
    def stop(self) -> None:
        """Stop the panel"""
        self.running = False
        if self.root:
            try:
                self.root.destroy()
            except:
                pass