"""
Real UI control panel using tkinter for fruit analysis
"""
import tkinter as tk
from tkinter import ttk, messagebox
import threading
from typing import Optional, Callable, List, Dict
import logging
import json
import os
from datetime import datetime

from models.detection_result import FruitDetection, ColorData, FSTData
from config.settings import EXPORTS_DIR

class ControlPanelUI:
    """Real UI control panel with dropdowns, text fields, and interactive controls"""
    
"""
Real UI control panel using tkinter for fruit analysis
"""
import tkinter as tk
from tkinter import ttk, messagebox
import threading
from typing import Optional, Callable, List, Dict
import logging
import json
import os
from datetime import datetime

from models.detection_result import FruitDetection, ColorData, FSTData
from config.settings import EXPORTS_DIR

class ControlPanelUI:
    """Real UI control panel with dropdowns, text fields, and interactive controls"""
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        self.logger = logger or logging.getLogger(__name__)
        self.root = None
        self.running = False
        
        # UI Variables (will be initialized after root window)
        self.selected_fruit_var = None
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
        self.fst_display = None
        self.color_display = None
        self.thermal_display = None
        self.red_progress = None
        self.yellow_progress = None
        self.green_progress = None
        
    def initialize(self) -> bool:
        """Initialize the control panel UI"""
        try:
            # Set display environment for SSH/remote access
            import os
            if 'DISPLAY' not in os.environ:
                os.environ['DISPLAY'] = ':0'
            
            # For SSH X11 forwarding, try both local and forwarded display
            display_options = [':0', ':10.0', ':11.0', os.environ.get('DISPLAY', ':0')]
            
            for display in display_options:
                try:
                    os.environ['DISPLAY'] = display
                    self.root = tk.Tk()
                    self.root.withdraw()  # Hide window temporarily
                    self.root.update()    # Test if display works
                    self.logger.info(f"✓ Display {display} is working")
                    break
                except Exception as e:
                    self.logger.debug(f"Display {display} failed: {e}")
                    if self.root:
                        try:
                            self.root.destroy()
                        except:
                            pass
                        self.root = None
                    continue
            
            if not self.root:
                raise Exception("No working display found")
            
            # Configure window
            self.root.title("Thermal Fruit Analysis Control Panel")
            self.root.geometry("400x700")
            self.root.resizable(True, True)
            self.root.deiconify()  # Show window again
            
            # Force window to appear on physical display (not SSH client)
            self.root.lift()
            self.root.attributes('-topmost', True)
            self.root.after_idle(self.root.attributes, '-topmost', False)
            
            # Position on right side of screen
            try:
                self.root.update_idletasks()
                screen_width = self.root.winfo_screenwidth()
                self.root.geometry(f"400x700+{screen_width-420}+50")
            except:
                pass
            
            # Initialize tkinter variables after root window is created
            self.selected_fruit_var = tk.StringVar()
            self.rgb_weight_var = tk.DoubleVar(value=40.0)
            self.depth_plane_var = tk.IntVar(value=823)
            self.confidence_var = tk.DoubleVar(value=70.0)
            
            # Set up the UI layout
            self._create_widgets()
            self._setup_callbacks()
            
            # Force final update and focus
            self.root.update()
            self.root.focus_force()
            
            self.logger.info("✓ Control panel UI initialized and positioned on local display")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize control panel: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def start(self) -> None:
        """Start the UI in a separate thread"""
        if not self.root:
            self.logger.error("Root window not initialized")
            return
            
        self.running = True
        
        # Show the window immediately in main thread first
        try:
            self.root.lift()
            self.root.focus_force()
            self.root.update()
        except Exception as e:
            self.logger.error(f"Error showing window: {e}")
        
        # Then start the UI thread
        ui_thread = threading.Thread(target=self._run_ui, daemon=True)
        ui_thread.start()
        self.logger.info("✓ Control panel started and should be visible")
        
        # Give it a moment to appear
        import time
        time.sleep(0.5)
    
    def stop(self) -> None:
        """Stop the UI"""
        self.running = False
        if self.root:
            try:
                self.root.quit()
                self.root.destroy()
            except:
                pass
    
    def update_detections(self, detections: List[FruitDetection]) -> None:
        """Update the list of detected fruits"""
        if not self.running or not self.root:
            return
            
        self.current_detections = detections
        
        # Update dropdown options
        fruit_options = []
        for i, detection in enumerate(detections):
            fruit_options.append(f"{i+1}. {detection.class_name.title()} ({detection.confidence:.2f})")
        
        if not fruit_options:
            fruit_options = ["No fruits detected"]
        
        # Update dropdown in UI thread
        try:
            self.root.after(0, self._update_fruit_dropdown, fruit_options)
        except:
            pass  # Ignore if UI is being destroyed
    
    def update_selected_fruit(self, index: int) -> None:
        """Update the selected fruit index"""
        if not self.running or not self.root:
            return
            
        self.selected_fruit_index = index
        
        # Update displays
        if index < len(self.current_detections):
            detection = self.current_detections[index]
            try:
                self.root.after(0, self._update_analysis_displays, detection)
            except:
                pass  # Ignore if UI is being destroyed
    
    def register_parameter_callback(self, parameter: str, callback: Callable) -> None:
        """Register callback for parameter changes"""
        self.parameter_callbacks[parameter] = callback
    
    def register_fruit_selection_callback(self, callback: Callable) -> None:
        """Register callback for fruit selection changes"""
        self.fruit_selection_callback = callback
    
    def _create_widgets(self) -> None:
        """Create all UI widgets"""
        # Main frame with scrollbar
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Title
        title_label = ttk.Label(main_frame, text="Thermal Fruit Analysis", 
                               font=("Arial", 16, "bold"))
        title_label.pack(pady=(0, 20))
        
        # Control Parameters Section
        self._create_control_section(main_frame)
        
        # Fruit Selection Section
        self._create_fruit_selection_section(main_frame)
        
        # Analysis Results Section
        self._create_analysis_section(main_frame)
        
        # Action Buttons Section
        self._create_action_buttons(main_frame)
    
    def _create_control_section(self, parent) -> None:
        """Create control parameters section"""
        control_frame = ttk.LabelFrame(parent, text="Control Parameters", padding=10)
        control_frame.pack(fill=tk.X, pady=(0, 10))
        
        # RGB Weight
        ttk.Label(control_frame, text="RGB Weight (%):").grid(row=0, column=0, sticky=tk.W, pady=2)
        rgb_scale = ttk.Scale(control_frame, from_=0, to=100, variable=self.rgb_weight_var,
                             orient=tk.HORIZONTAL, length=200,
                             command=self._on_rgb_weight_change)
        rgb_scale.grid(row=0, column=1, sticky=tk.EW, padx=(10, 0), pady=2)
        
        rgb_value_label = ttk.Label(control_frame, textvariable=self.rgb_weight_var)
        rgb_value_label.grid(row=0, column=2, padx=(5, 0), pady=2)
        
        # Depth Plane
        ttk.Label(control_frame, text="Depth Plane (mm):").grid(row=1, column=0, sticky=tk.W, pady=2)
        depth_scale = ttk.Scale(control_frame, from_=0, to=2000, variable=self.depth_plane_var,
                               orient=tk.HORIZONTAL, length=200,
                               command=self._on_depth_plane_change)
        depth_scale.grid(row=1, column=1, sticky=tk.EW, padx=(10, 0), pady=2)
        
        depth_value_label = ttk.Label(control_frame, textvariable=self.depth_plane_var)
        depth_value_label.grid(row=1, column=2, padx=(5, 0), pady=2)
        
        # Confidence Threshold
        ttk.Label(control_frame, text="Confidence (%):").grid(row=2, column=0, sticky=tk.W, pady=2)
        conf_scale = ttk.Scale(control_frame, from_=0, to=100, variable=self.confidence_var,
                              orient=tk.HORIZONTAL, length=200,
                              command=self._on_confidence_change)
        conf_scale.grid(row=2, column=1, sticky=tk.EW, padx=(10, 0), pady=2)
        
        conf_value_label = ttk.Label(control_frame, textvariable=self.confidence_var)
        conf_value_label.grid(row=2, column=2, padx=(5, 0), pady=2)
        
        # Configure column weights
        control_frame.columnconfigure(1, weight=1)
    
    def _create_fruit_selection_section(self, parent) -> None:
        """Create fruit selection section"""
        selection_frame = ttk.LabelFrame(parent, text="Fruit Selection", padding=10)
        selection_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(selection_frame, text="Select Fruit:").pack(anchor=tk.W)
        
        # Fruit dropdown
        self.fruit_dropdown = ttk.Combobox(selection_frame, textvariable=self.selected_fruit_var,
                                          state="readonly", width=40)
        self.fruit_dropdown.pack(fill=tk.X, pady=(5, 0))
        self.fruit_dropdown.bind('<<ComboboxSelected>>', self._on_fruit_selection_change)
        
        # Quick selection buttons
        quick_frame = ttk.Frame(selection_frame)
        quick_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Label(quick_frame, text="Quick Select:").pack(anchor=tk.W)
        
        buttons_frame = ttk.Frame(quick_frame)
        buttons_frame.pack(fill=tk.X, pady=(5, 0))
        
        for i in range(1, 10):
            btn = ttk.Button(buttons_frame, text=str(i), width=3,
                           command=lambda x=i-1: self._select_fruit_by_index(x))
            btn.pack(side=tk.LEFT, padx=(0, 2))
    
    def _create_analysis_section(self, parent) -> None:
        """Create analysis results section"""
        analysis_frame = ttk.LabelFrame(parent, text="Analysis Results", padding=10)
        analysis_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Create notebook for tabbed analysis
        notebook = ttk.Notebook(analysis_frame)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        # Thermal Analysis Tab
        thermal_tab = ttk.Frame(notebook)
        notebook.add(thermal_tab, text="Thermal Analysis")
        self._create_thermal_analysis_tab(thermal_tab)
        
        # FST Analysis Tab
        fst_tab = ttk.Frame(notebook)
        notebook.add(fst_tab, text="FST Analysis")
        self._create_fst_analysis_tab(fst_tab)
        
        # Color Analysis Tab
        color_tab = ttk.Frame(notebook)
        notebook.add(color_tab, text="Color Analysis")
        self._create_color_analysis_tab(color_tab)
    
    def _create_thermal_analysis_tab(self, parent) -> None:
        """Create thermal analysis tab"""
        # Create text widget with scrollbar
        text_frame = ttk.Frame(parent)
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        self.thermal_display = tk.Text(text_frame, height=8, wrap=tk.WORD, 
                                      font=("Courier", 10))
        scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, 
                                 command=self.thermal_display.yview)
        self.thermal_display.configure(yscrollcommand=scrollbar.set)
        
        self.thermal_display.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Default content
        self.thermal_display.insert(tk.END, "Select a fruit to view thermal analysis...")
        self.thermal_display.configure(state=tk.DISABLED)
    
    def _create_fst_analysis_tab(self, parent) -> None:
        """Create FST analysis tab"""
        # FST value display
        fst_info_frame = ttk.Frame(parent)
        fst_info_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(fst_info_frame, text="Fruit Surface Temperature:", 
                 font=("Arial", 12, "bold")).pack(anchor=tk.W)
        
        self.fst_display = tk.Text(fst_info_frame, height=6, wrap=tk.WORD,
                                  font=("Courier", 11))
        self.fst_display.pack(fill=tk.X, pady=(5, 0))
        self.fst_display.insert(tk.END, "Select a fruit to view FST analysis...")
        self.fst_display.configure(state=tk.DISABLED)
        
        # FST explanation
        explanation_frame = ttk.LabelFrame(parent, text="About FST", padding=5)
        explanation_frame.pack(fill=tk.X, pady=(10, 0))
        
        explanation_text = (
            "FST (Fruit Surface Temperature) is calculated using the mean "
            "of the hottest 20% pixels in the fruit region. This provides "
            "a reliable indicator of fruit temperature distribution."
        )
        
        ttk.Label(explanation_frame, text=explanation_text, 
                 wraplength=350, justify=tk.LEFT).pack()
    
    def _create_color_analysis_tab(self, parent) -> None:
        """Create color analysis tab"""
        # Color percentages display
        color_info_frame = ttk.Frame(parent)
        color_info_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(color_info_frame, text="Color Distribution:", 
                 font=("Arial", 12, "bold")).pack(anchor=tk.W)
        
        self.color_display = tk.Text(color_info_frame, height=6, wrap=tk.WORD,
                                    font=("Courier", 11))
        self.color_display.pack(fill=tk.X, pady=(5, 0))
        self.color_display.insert(tk.END, "Select a fruit to view color analysis...")
        self.color_display.configure(state=tk.DISABLED)
        
        # Color bars (visual representation)
        bars_frame = ttk.LabelFrame(parent, text="Visual Distribution", padding=5)
        bars_frame.pack(fill=tk.X, pady=(10, 0))
        
        # Progress bars for color percentages
        self.red_progress = ttk.Progressbar(bars_frame, length=300, mode='determinate')
        self.yellow_progress = ttk.Progressbar(bars_frame, length=300, mode='determinate')
        self.green_progress = ttk.Progressbar(bars_frame, length=300, mode='determinate')
        
        ttk.Label(bars_frame, text="Red:", foreground="red").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.red_progress.grid(row=0, column=1, sticky=tk.EW, padx=(10, 0), pady=2)
        
        ttk.Label(bars_frame, text="Yellow:", foreground="orange").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.yellow_progress.grid(row=1, column=1, sticky=tk.EW, padx=(10, 0), pady=2)
        
        ttk.Label(bars_frame, text="Green:", foreground="green").grid(row=2, column=0, sticky=tk.W, pady=2)
        self.green_progress.grid(row=2, column=1, sticky=tk.EW, padx=(10, 0), pady=2)
        
        bars_frame.columnconfigure(1, weight=1)
    
    def _create_action_buttons(self, parent) -> None:
        """Create action buttons section"""
        button_frame = ttk.Frame(parent)
        button_frame.pack(fill=tk.X)
        
        # Export button
        export_btn = ttk.Button(button_frame, text="Export Analysis Data",
                               command=self._export_data)
        export_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # Reset button
        reset_btn = ttk.Button(button_frame, text="Reset Parameters",
                              command=self._reset_parameters)
        reset_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # Help button
        help_btn = ttk.Button(button_frame, text="Help",
                             command=self._show_help)
        help_btn.pack(side=tk.RIGHT)
    
    def _setup_callbacks(self) -> None:
        """Setup UI callbacks"""
        # Bind window close event
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)
    
    def _run_ui(self) -> None:
        """Run the UI main loop"""
        try:
            self.root.mainloop()
        except Exception as e:
            self.logger.error(f"UI error: {e}")
    
    def _update_fruit_dropdown(self, options: List[str]) -> None:
        """Update fruit dropdown options"""
        if self.fruit_dropdown:
            self.fruit_dropdown['values'] = options
            if options and options[0] != "No fruits detected":
                if self.selected_fruit_index < len(options):
                    self.fruit_dropdown.set(options[self.selected_fruit_index])
                else:
                    self.fruit_dropdown.set(options[0])
            else:
                self.fruit_dropdown.set("No fruits detected")
    
    def _update_analysis_displays(self, detection: FruitDetection) -> None:
        """Update analysis display tabs with detection data"""
        # Update thermal analysis
        if self.thermal_display:
            self.thermal_display.configure(state=tk.NORMAL)
            self.thermal_display.delete(1.0, tk.END)
            
            thermal_text = f"""Thermal Statistics for {detection.class_name.title()}:

Confidence: {detection.confidence:.3f}
Bounding Box: {detection.bbox}

Temperature Analysis:
  • Minimum: {detection.thermal_stats.min:.2f}°C
  • Maximum: {detection.thermal_stats.max:.2f}°C
  • Mean: {detection.thermal_stats.mean:.2f}°C
  • Std Dev: {detection.thermal_stats.std:.2f}°C
  • Pixel Count: {detection.thermal_stats.count}

Temperature Range: {detection.thermal_stats.max - detection.thermal_stats.min:.2f}°C
"""
            self.thermal_display.insert(tk.END, thermal_text)
            self.thermal_display.configure(state=tk.DISABLED)
        
        # Update FST analysis
        if self.fst_display and detection.fst_data:
            self.fst_display.configure(state=tk.NORMAL)
            self.fst_display.delete(1.0, tk.END)
            
            fst_text = f"""FST Analysis for {detection.class_name.title()}:

Fruit Surface Temperature: {detection.fst_data.fst:.2f}°C
(Mean of hottest 20% pixels)

Temperature Range:
  • Minimum: {detection.fst_data.min_temp:.2f}°C
  • Maximum: {detection.fst_data.max_temp:.2f}°C
  • Span: {detection.fst_data.max_temp - detection.fst_data.min_temp:.2f}°C

Status: {"Normal" if 15 <= detection.fst_data.fst <= 25 else "Attention Required"}
"""
            self.fst_display.insert(tk.END, fst_text)
            self.fst_display.configure(state=tk.DISABLED)
        
        # Update color analysis
        if self.color_display and detection.color_data:
            self.color_display.configure(state=tk.NORMAL)
            self.color_display.delete(1.0, tk.END)
            
            color_text = f"""Color Distribution for {detection.class_name.title()}:

Red: {detection.color_data.red_percent:.1f}%
Yellow: {detection.color_data.yellow_percent:.1f}%
Green: {detection.color_data.green_percent:.1f}%

Dominant Color: {self._get_dominant_color(detection.color_data)}
Ripeness Indicator: {self._get_ripeness_status(detection.color_data, detection.class_name)}
"""
            self.color_display.insert(tk.END, color_text)
            self.color_display.configure(state=tk.DISABLED)
            
            # Update progress bars
            if self.red_progress and self.yellow_progress and self.green_progress:
                self.red_progress['value'] = detection.color_data.red_percent
                self.yellow_progress['value'] = detection.color_data.yellow_percent
                self.green_progress['value'] = detection.color_data.green_percent
    
    def _get_dominant_color(self, color_data: ColorData) -> str:
        """Get the dominant color from color data"""
        colors = {
            'Red': color_data.red_percent,
            'Yellow': color_data.yellow_percent,
            'Green': color_data.green_percent
        }
        return max(colors, key=colors.get)
    
    def _get_ripeness_status(self, color_data: ColorData, class_name: str) -> str:
        """Get ripeness status based on color distribution"""
        if class_name.lower() == 'apple':
            if color_data.red_percent > 50:
                return "Ripe"
            elif color_data.green_percent > 40:
                return "Unripe"
            else:
                return "Partially Ripe"
        elif class_name.lower() == 'grape':
            if color_data.red_percent > 60:
                return "Ripe"
            elif color_data.green_percent > 50:
                return "Unripe"
            else:
                return "Ripening"
        return "Unknown"
    
    # Event handlers
    def _on_rgb_weight_change(self, value) -> None:
        """Handle RGB weight slider change"""
        try:
            float_value = float(value)
            self.rgb_weight_var.set(float_value)
            if hasattr(self, 'rgb_value_label'):
                self.rgb_value_label.config(text=str(int(float_value)))
            
            if 'rgb_weight' in self.parameter_callbacks:
                self.parameter_callbacks['rgb_weight'](float_value)
        except Exception as e:
            self.logger.error(f"Error in RGB weight change: {e}")
    
    def _on_depth_plane_change(self, value) -> None:
        """Handle depth plane slider change"""
        try:
            int_value = int(float(value))
            self.depth_plane_var.set(int_value)
            if hasattr(self, 'depth_value_label'):
                self.depth_value_label.config(text=str(int_value))
            
            if 'depth_plane' in self.parameter_callbacks:
                self.parameter_callbacks['depth_plane'](int_value)
        except Exception as e:
            self.logger.error(f"Error in depth plane change: {e}")
    
    def _on_confidence_change(self, value) -> None:
        """Handle confidence slider change"""
        try:
            float_value = float(value)
            self.confidence_var.set(float_value)
            if hasattr(self, 'conf_value_label'):
                self.conf_value_label.config(text=str(int(float_value)))
            
            if 'confidence' in self.parameter_callbacks:
                self.parameter_callbacks['confidence'](float_value)
        except Exception as e:
            self.logger.error(f"Error in confidence change: {e}")
    
    def _on_fruit_selection_change(self, event) -> None:
        """Handle fruit selection dropdown change"""
        selection = self.fruit_dropdown.get()
        if selection and selection != "No fruits detected":
            try:
                # Extract index from selection string (format: "1. Apple (0.95)")
                index = int(selection.split('.')[0]) - 1
                self.selected_fruit_index = index
                
                if self.fruit_selection_callback:
                    self.fruit_selection_callback(index)
                    
            except (ValueError, IndexError):
                pass
    
    def _select_fruit_by_index(self, index: int) -> None:
        """Select fruit by index using quick buttons"""
        if index < len(self.current_detections):
            self.selected_fruit_index = index
            
            # Update dropdown
            options = self.fruit_dropdown['values']
            if index < len(options):
                self.fruit_dropdown.set(options[index])
            
            if self.fruit_selection_callback:
                self.fruit_selection_callback(index)
    
    def _export_data(self) -> None:
        """Export current analysis data"""
        if not self.current_detections:
            messagebox.showwarning("No Data", "No fruit detections to export.")
            return
        
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            export_data = {
                'timestamp': timestamp,
                'total_fruits': len(self.current_detections),
                'selected_fruit': self.selected_fruit_index,
                'parameters': {
                    'rgb_weight': self.rgb_weight_var.get() if self.rgb_weight_var else 40.0,
                    'depth_plane': self.depth_plane_var.get() if self.depth_plane_var else 823,
                    'confidence': self.confidence_var.get() if self.confidence_var else 70.0
                },
                'fruits': []
            }
            
            for i, detection in enumerate(self.current_detections):
                fruit_data = {
                    'index': i,
                    'class_name': detection.class_name,
                    'confidence': detection.confidence,
                    'thermal_stats': {
                        'min': detection.thermal_stats.min,
                        'max': detection.thermal_stats.max,
                        'mean': detection.thermal_stats.mean,
                        'std': detection.thermal_stats.std
                    }
                }
                
                if detection.fst_data:
                    fruit_data['fst_data'] = {
                        'fst': detection.fst_data.fst,
                        'min_temp': detection.fst_data.min_temp,
                        'max_temp': detection.fst_data.max_temp
                    }
                
                if detection.color_data:
                    fruit_data['color_data'] = {
                        'red_percent': detection.color_data.red_percent,
                        'yellow_percent': detection.color_data.yellow_percent,
                        'green_percent': detection.color_data.green_percent
                    }
                
                export_data['fruits'].append(fruit_data)
            
            filename = f"ui_export_{timestamp}.json"
            filepath = os.path.join(EXPORTS_DIR, filename)
            
            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=2)
            
            messagebox.showinfo("Export Success", f"Data exported to:\n{filepath}")
            
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export data:\n{str(e)}")
    
    def _reset_parameters(self) -> None:
        """Reset all parameters to defaults"""
        if self.rgb_weight_var:
            self.rgb_weight_var.set(40.0)
        if self.depth_plane_var:
            self.depth_plane_var.set(823)
        if self.confidence_var:
            self.confidence_var.set(70.0)
        
        messagebox.showinfo("Reset", "Parameters reset to default values.")
    
    def _show_help(self) -> None:
        """Show help dialog"""
        help_text = """Thermal Fruit Analysis Control Panel

Controls:
• RGB Weight: Adjust thermal/RGB blending (0-100%)
• Depth Plane: Thermal alignment depth (0-2000mm)
• Confidence: Detection confidence threshold (0-100%)

Fruit Selection:
• Use dropdown to select detected fruits
• Use number buttons (1-9) for quick selection

Analysis Tabs:
• Thermal: Temperature statistics and distribution
• FST: Fruit Surface Temperature analysis
• Color: HSV-based color distribution

Actions:
• Export: Save analysis data to JSON file
• Reset: Restore default parameter values
• Help: Show this information
"""
        messagebox.showinfo("Help", help_text)
    
    def _on_closing(self) -> None:
        """Handle window close event"""
        self.running = False
        if self.root:
            try:
                self.root.quit()
                self.root.destroy()
            except:
                pass
        
    def initialize(self) -> bool:
        """Initialize the control panel UI"""
        try:
            self.root = tk.Tk()
            self.root.title("Thermal Fruit Analysis Control Panel")
            self.root.geometry("400x700")
            self.root.resizable(True, True)
            
            # Set up the UI layout
            self._create_widgets()
            self._setup_callbacks()
            
            self.logger.info("✓ Control panel UI initialized")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to initialize control panel: {e}")
            return False
    
    def start(self) -> None:
        """Start the UI in a separate thread"""
        if not self.root:
            return
            
        self.running = True
        ui_thread = threading.Thread(target=self._run_ui, daemon=True)
        ui_thread.start()
        self.logger.info("✓ Control panel started")
    
    def stop(self) -> None:
        """Stop the UI"""
        self.running = False
        if self.root:
            self.root.quit()
    
    def update_detections(self, detections: List[FruitDetection]) -> None:
        """Update the list of detected fruits"""
        if not self.running or not self.root:
            return
            
        self.current_detections = detections
        
        # Update dropdown options
        fruit_options = []
        for i, detection in enumerate(detections):
            fruit_options.append(f"{i+1}. {detection.class_name.title()} ({detection.confidence:.2f})")
        
        if not fruit_options:
            fruit_options = ["No fruits detected"]
        
        # Update dropdown in UI thread
        self.root.after(0, self._update_fruit_dropdown, fruit_options)
    
    def update_selected_fruit(self, index: int) -> None:
        """Update the selected fruit index"""
        if not self.running or not self.root:
            return
            
        self.selected_fruit_index = index
        
        # Update displays
        if index < len(self.current_detections):
            detection = self.current_detections[index]
            self.root.after(0, self._update_analysis_displays, detection)
    
    def register_parameter_callback(self, parameter: str, callback: Callable) -> None:
        """Register callback for parameter changes"""
        self.parameter_callbacks[parameter] = callback
    
    def register_fruit_selection_callback(self, callback: Callable) -> None:
        """Register callback for fruit selection changes"""
        self.fruit_selection_callback = callback
    
    def _create_widgets(self) -> None:
        """Create all UI widgets"""
        # Main frame with scrollbar
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Title
        title_label = ttk.Label(main_frame, text="Thermal Fruit Analysis", 
                               font=("Arial", 16, "bold"))
        title_label.pack(pady=(0, 20))
        
        # Control Parameters Section
        self._create_control_section(main_frame)
        
        # Fruit Selection Section
        self._create_fruit_selection_section(main_frame)
        
        # Analysis Results Section
        self._create_analysis_section(main_frame)
        
        # Action Buttons Section
        self._create_action_buttons(main_frame)
    
    def _create_control_section(self, parent) -> None:
        """Create control parameters section"""
        control_frame = ttk.LabelFrame(parent, text="Control Parameters", padding=10)
        control_frame.pack(fill=tk.X, pady=(0, 10))
        
        # RGB Weight
        ttk.Label(control_frame, text="RGB Weight (%):").grid(row=0, column=0, sticky=tk.W, pady=2)
        rgb_scale = ttk.Scale(control_frame, from_=0, to=100, variable=self.rgb_weight_var,
                             orient=tk.HORIZONTAL, length=200,
                             command=self._on_rgb_weight_change)
        rgb_scale.grid(row=0, column=1, sticky=tk.EW, padx=(10, 0), pady=2)
        
        rgb_value_label = ttk.Label(control_frame, textvariable=self.rgb_weight_var)
        rgb_value_label.grid(row=0, column=2, padx=(5, 0), pady=2)
        
        # Depth Plane
        ttk.Label(control_frame, text="Depth Plane (mm):").grid(row=1, column=0, sticky=tk.W, pady=2)
        depth_scale = ttk.Scale(control_frame, from_=0, to=2000, variable=self.depth_plane_var,
                               orient=tk.HORIZONTAL, length=200,
                               command=self._on_depth_plane_change)
        depth_scale.grid(row=1, column=1, sticky=tk.EW, padx=(10, 0), pady=2)
        
        depth_value_label = ttk.Label(control_frame, textvariable=self.depth_plane_var)
        depth_value_label.grid(row=1, column=2, padx=(5, 0), pady=2)
        
        # Confidence Threshold
        ttk.Label(control_frame, text="Confidence (%):").grid(row=2, column=0, sticky=tk.W, pady=2)
        conf_scale = ttk.Scale(control_frame, from_=0, to=100, variable=self.confidence_var,
                              orient=tk.HORIZONTAL, length=200,
                              command=self._on_confidence_change)
        conf_scale.grid(row=2, column=1, sticky=tk.EW, padx=(10, 0), pady=2)
        
        conf_value_label = ttk.Label(control_frame, textvariable=self.confidence_var)
        conf_value_label.grid(row=2, column=2, padx=(5, 0), pady=2)
        
        # Configure column weights
        control_frame.columnconfigure(1, weight=1)
    
    def _create_fruit_selection_section(self, parent) -> None:
        """Create fruit selection section"""
        selection_frame = ttk.LabelFrame(parent, text="Fruit Selection", padding=10)
        selection_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(selection_frame, text="Select Fruit:").pack(anchor=tk.W)
        
        # Fruit dropdown
        self.fruit_dropdown = ttk.Combobox(selection_frame, textvariable=self.selected_fruit_var,
                                          state="readonly", width=40)
        self.fruit_dropdown.pack(fill=tk.X, pady=(5, 0))
        self.fruit_dropdown.bind('<<ComboboxSelected>>', self._on_fruit_selection_change)
        
        # Quick selection buttons
        quick_frame = ttk.Frame(selection_frame)
        quick_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Label(quick_frame, text="Quick Select:").pack(anchor=tk.W)
        
        buttons_frame = ttk.Frame(quick_frame)
        buttons_frame.pack(fill=tk.X, pady=(5, 0))
        
        for i in range(1, 10):
            btn = ttk.Button(buttons_frame, text=str(i), width=3,
                           command=lambda x=i-1: self._select_fruit_by_index(x))
            btn.pack(side=tk.LEFT, padx=(0, 2))
    
    def _create_analysis_section(self, parent) -> None:
        """Create analysis results section"""
        analysis_frame = ttk.LabelFrame(parent, text="Analysis Results", padding=10)
        analysis_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 10))
        
        # Create notebook for tabbed analysis
        notebook = ttk.Notebook(analysis_frame)
        notebook.pack(fill=tk.BOTH, expand=True)
        
        # Thermal Analysis Tab
        thermal_tab = ttk.Frame(notebook)
        notebook.add(thermal_tab, text="Thermal Analysis")
        self._create_thermal_analysis_tab(thermal_tab)
        
        # FST Analysis Tab
        fst_tab = ttk.Frame(notebook)
        notebook.add(fst_tab, text="FST Analysis")
        self._create_fst_analysis_tab(fst_tab)
        
        # Color Analysis Tab
        color_tab = ttk.Frame(notebook)
        notebook.add(color_tab, text="Color Analysis")
        self._create_color_analysis_tab(color_tab)
    
    def _create_thermal_analysis_tab(self, parent) -> None:
        """Create thermal analysis tab"""
        # Create text widget with scrollbar
        text_frame = ttk.Frame(parent)
        text_frame.pack(fill=tk.BOTH, expand=True)
        
        self.thermal_display = tk.Text(text_frame, height=8, wrap=tk.WORD, 
                                      font=("Courier", 10))
        scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, 
                                 command=self.thermal_display.yview)
        self.thermal_display.configure(yscrollcommand=scrollbar.set)
        
        self.thermal_display.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # Default content
        self.thermal_display.insert(tk.END, "Select a fruit to view thermal analysis...")
        self.thermal_display.configure(state=tk.DISABLED)
    
    def _create_fst_analysis_tab(self, parent) -> None:
        """Create FST analysis tab"""
        # FST value display
        fst_info_frame = ttk.Frame(parent)
        fst_info_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(fst_info_frame, text="Fruit Surface Temperature:", 
                 font=("Arial", 12, "bold")).pack(anchor=tk.W)
        
        self.fst_display = tk.Text(fst_info_frame, height=6, wrap=tk.WORD,
                                  font=("Courier", 11))
        self.fst_display.pack(fill=tk.X, pady=(5, 0))
        self.fst_display.insert(tk.END, "Select a fruit to view FST analysis...")
        self.fst_display.configure(state=tk.DISABLED)
        
        # FST explanation
        explanation_frame = ttk.LabelFrame(parent, text="About FST", padding=5)
        explanation_frame.pack(fill=tk.X, pady=(10, 0))
        
        explanation_text = (
            "FST (Fruit Surface Temperature) is calculated using the mean "
            "of the hottest 20% pixels in the fruit region. This provides "
            "a reliable indicator of fruit temperature distribution."
        )
        
        ttk.Label(explanation_frame, text=explanation_text, 
                 wraplength=350, justify=tk.LEFT).pack()
    
    def _create_color_analysis_tab(self, parent) -> None:
        """Create color analysis tab"""
        # Color percentages display
        color_info_frame = ttk.Frame(parent)
        color_info_frame.pack(fill=tk.X, pady=(0, 10))
        
        ttk.Label(color_info_frame, text="Color Distribution:", 
                 font=("Arial", 12, "bold")).pack(anchor=tk.W)
        
        self.color_display = tk.Text(color_info_frame, height=6, wrap=tk.WORD,
                                    font=("Courier", 11))
        self.color_display.pack(fill=tk.X, pady=(5, 0))
        self.color_display.insert(tk.END, "Select a fruit to view color analysis...")
        self.color_display.configure(state=tk.DISABLED)
        
        # Color bars (visual representation)
        bars_frame = ttk.LabelFrame(parent, text="Visual Distribution", padding=5)
        bars_frame.pack(fill=tk.X, pady=(10, 0))
        
        # Progress bars for color percentages
        self.red_progress = ttk.Progressbar(bars_frame, length=300, mode='determinate')
        self.yellow_progress = ttk.Progressbar(bars_frame, length=300, mode='determinate')
        self.green_progress = ttk.Progressbar(bars_frame, length=300, mode='determinate')
        
        ttk.Label(bars_frame, text="Red:", foreground="red").grid(row=0, column=0, sticky=tk.W, pady=2)
        self.red_progress.grid(row=0, column=1, sticky=tk.EW, padx=(10, 0), pady=2)
        
        ttk.Label(bars_frame, text="Yellow:", foreground="orange").grid(row=1, column=0, sticky=tk.W, pady=2)
        self.yellow_progress.grid(row=1, column=1, sticky=tk.EW, padx=(10, 0), pady=2)
        
        ttk.Label(bars_frame, text="Green:", foreground="green").grid(row=2, column=0, sticky=tk.W, pady=2)
        self.green_progress.grid(row=2, column=1, sticky=tk.EW, padx=(10, 0), pady=2)
        
        bars_frame.columnconfigure(1, weight=1)
    
    def _create_action_buttons(self, parent) -> None:
        """Create action buttons section"""
        button_frame = ttk.Frame(parent)
        button_frame.pack(fill=tk.X)
        
        # Export button
        export_btn = ttk.Button(button_frame, text="Export Analysis Data",
                               command=self._export_data)
        export_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # Reset button
        reset_btn = ttk.Button(button_frame, text="Reset Parameters",
                              command=self._reset_parameters)
        reset_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        # Help button
        help_btn = ttk.Button(button_frame, text="Help",
                             command=self._show_help)
        help_btn.pack(side=tk.RIGHT)
    
    def _setup_callbacks(self) -> None:
        """Setup UI callbacks"""
        # Bind window close event
        self.root.protocol("WM_DELETE_WINDOW", self._on_closing)
    
    def _run_ui(self) -> None:
        """Run the UI main loop"""
        try:
            self.root.mainloop()
        except Exception as e:
            self.logger.error(f"UI error: {e}")
    
    def _update_fruit_dropdown(self, options: List[str]) -> None:
        """Update fruit dropdown options"""
        if self.fruit_dropdown:
            self.fruit_dropdown['values'] = options
            if options and options[0] != "No fruits detected":
                if self.selected_fruit_index < len(options):
                    self.fruit_dropdown.set(options[self.selected_fruit_index])
                else:
                    self.fruit_dropdown.set(options[0])
            else:
                self.fruit_dropdown.set("No fruits detected")
    
    def _update_analysis_displays(self, detection: FruitDetection) -> None:
        """Update analysis display tabs with detection data"""
        # Update thermal analysis
        if self.thermal_display:
            self.thermal_display.configure(state=tk.NORMAL)
            self.thermal_display.delete(1.0, tk.END)
            
            thermal_text = f"""Thermal Statistics for {detection.class_name.title()}:

Confidence: {detection.confidence:.3f}
Bounding Box: {detection.bbox}

Temperature Analysis:
  • Minimum: {detection.thermal_stats.min:.2f}°C
  • Maximum: {detection.thermal_stats.max:.2f}°C
  • Mean: {detection.thermal_stats.mean:.2f}°C
  • Std Dev: {detection.thermal_stats.std:.2f}°C
  • Pixel Count: {detection.thermal_stats.count}

Temperature Range: {detection.thermal_stats.max - detection.thermal_stats.min:.2f}°C
"""
            self.thermal_display.insert(tk.END, thermal_text)
            self.thermal_display.configure(state=tk.DISABLED)
        
        # Update FST analysis
        if self.fst_display and detection.fst_data:
            self.fst_display.configure(state=tk.NORMAL)
            self.fst_display.delete(1.0, tk.END)
            
            fst_text = f"""FST Analysis for {detection.class_name.title()}:

Fruit Surface Temperature: {detection.fst_data.fst:.2f}°C
(Mean of hottest 20% pixels)

Temperature Range:
  • Minimum: {detection.fst_data.min_temp:.2f}°C
  • Maximum: {detection.fst_data.max_temp:.2f}°C
  • Span: {detection.fst_data.max_temp - detection.fst_data.min_temp:.2f}°C

Status: {"Normal" if 15 <= detection.fst_data.fst <= 25 else "Attention Required"}
"""
            self.fst_display.insert(tk.END, fst_text)
            self.fst_display.configure(state=tk.DISABLED)
        
        # Update color analysis
        if self.color_display and detection.color_data:
            self.color_display.configure(state=tk.NORMAL)
            self.color_display.delete(1.0, tk.END)
            
            color_text = f"""Color Distribution for {detection.class_name.title()}:

Red: {detection.color_data.red_percent:.1f}%
Yellow: {detection.color_data.yellow_percent:.1f}%
Green: {detection.color_data.green_percent:.1f}%

Dominant Color: {self._get_dominant_color(detection.color_data)}
Ripeness Indicator: {self._get_ripeness_status(detection.color_data, detection.class_name)}
"""
            self.color_display.insert(tk.END, color_text)
            self.color_display.configure(state=tk.DISABLED)
            
            # Update progress bars
            self.red_progress['value'] = detection.color_data.red_percent
            self.yellow_progress['value'] = detection.color_data.yellow_percent
            self.green_progress['value'] = detection.color_data.green_percent
    
    def _get_dominant_color(self, color_data: ColorData) -> str:
        """Get the dominant color from color data"""
        colors = {
            'Red': color_data.red_percent,
            'Yellow': color_data.yellow_percent,
            'Green': color_data.green_percent
        }
        return max(colors, key=colors.get)
    
    def _get_ripeness_status(self, color_data: ColorData, class_name: str) -> str:
        """Get ripeness status based on color distribution"""
        if class_name.lower() == 'apple':
            if color_data.red_percent > 50:
                return "Ripe"
            elif color_data.green_percent > 40:
                return "Unripe"
            else:
                return "Partially Ripe"
        elif class_name.lower() == 'grape':
            if color_data.red_percent > 60:
                return "Ripe"
            elif color_data.green_percent > 50:
                return "Unripe"
            else:
                return "Ripening"
        return "Unknown"
    
    # Event handlers
    def _on_rgb_weight_change(self, value) -> None:
        """Handle RGB weight slider change"""
        if 'rgb_weight' in self.parameter_callbacks:
            self.parameter_callbacks['rgb_weight'](float(value))
    
    def _on_depth_plane_change(self, value) -> None:
        """Handle depth plane slider change"""
        if 'depth_plane' in self.parameter_callbacks:
            self.parameter_callbacks['depth_plane'](int(float(value)))
    
    def _on_confidence_change(self, value) -> None:
        """Handle confidence slider change"""
        if 'confidence' in self.parameter_callbacks:
            self.parameter_callbacks['confidence'](float(value))
    
    def _on_fruit_selection_change(self, event) -> None:
        """Handle fruit selection dropdown change"""
        selection = self.fruit_dropdown.get()
        if selection and selection != "No fruits detected":
            try:
                # Extract index from selection string (format: "1. Apple (0.95)")
                index = int(selection.split('.')[0]) - 1
                self.selected_fruit_index = index
                
                if self.fruit_selection_callback:
                    self.fruit_selection_callback(index)
                    
            except (ValueError, IndexError):
                pass
    
    def _select_fruit_by_index(self, index: int) -> None:
        """Select fruit by index using quick buttons"""
        if index < len(self.current_detections):
            self.selected_fruit_index = index
            
            # Update dropdown
            options = self.fruit_dropdown['values']
            if index < len(options):
                self.fruit_dropdown.set(options[index])
            
            if self.fruit_selection_callback:
                self.fruit_selection_callback(index)
    
    def _export_data(self) -> None:
        """Export current analysis data"""
        if not self.current_detections:
            messagebox.showwarning("No Data", "No fruit detections to export.")
            return
        
        try:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            
            export_data = {
                'timestamp': timestamp,
                'total_fruits': len(self.current_detections),
                'selected_fruit': self.selected_fruit_index,
                'parameters': {
                    'rgb_weight': self.rgb_weight_var.get(),
                    'depth_plane': self.depth_plane_var.get(),
                    'confidence': self.confidence_var.get()
                },
                'fruits': []
            }
            
            for i, detection in enumerate(self.current_detections):
                fruit_data = {
                    'index': i,
                    'class_name': detection.class_name,
                    'confidence': detection.confidence,
                    'thermal_stats': {
                        'min': detection.thermal_stats.min,
                        'max': detection.thermal_stats.max,
                        'mean': detection.thermal_stats.mean,
                        'std': detection.thermal_stats.std
                    }
                }
                
                if detection.fst_data:
                    fruit_data['fst_data'] = {
                        'fst': detection.fst_data.fst,
                        'min_temp': detection.fst_data.min_temp,
                        'max_temp': detection.fst_data.max_temp
                    }
                
                if detection.color_data:
                    fruit_data['color_data'] = {
                        'red_percent': detection.color_data.red_percent,
                        'yellow_percent': detection.color_data.yellow_percent,
                        'green_percent': detection.color_data.green_percent
                    }
                
                export_data['fruits'].append(fruit_data)
            
            filename = f"ui_export_{timestamp}.json"
            filepath = os.path.join(EXPORTS_DIR, filename)
            
            with open(filepath, 'w') as f:
                json.dump(export_data, f, indent=2)
            
            messagebox.showinfo("Export Success", f"Data exported to:\n{filepath}")
            
        except Exception as e:
            messagebox.showerror("Export Error", f"Failed to export data:\n{str(e)}")
    
    def _reset_parameters(self) -> None:
        """Reset all parameters to defaults"""
        self.rgb_weight_var.set(40.0)
        self.depth_plane_var.set(823)
        self.confidence_var.set(70.0)
        
        messagebox.showinfo("Reset", "Parameters reset to default values.")
    
    def _show_help(self) -> None:
        """Show help dialog"""
        help_text = """Thermal Fruit Analysis Control Panel

Controls:
• RGB Weight: Adjust thermal/RGB blending (0-100%)
• Depth Plane: Thermal alignment depth (0-2000mm)
• Confidence: Detection confidence threshold (0-100%)

Fruit Selection:
• Use dropdown to select detected fruits
• Use number buttons (1-9) for quick selection

Analysis Tabs:
• Thermal: Temperature statistics and distribution
• FST: Fruit Surface Temperature analysis
• Color: HSV-based color distribution

Actions:
• Export: Save analysis data to JSON file
• Reset: Restore default parameter values
• Help: Show this information
"""
        messagebox.showinfo("Help", help_text)
    
    def _on_closing(self) -> None:
        """Handle window close event"""
        self.running = False
        self.root.quit()
        self.root.destroy()