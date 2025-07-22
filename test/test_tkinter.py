#!/usr/bin/env python3
"""
Test tkinter widgets to debug the empty panel issue
"""
import tkinter as tk
from tkinter import ttk
import os

def test_widgets():
    """Test tkinter widgets step by step"""
    
    # Set display environment
    os.environ['DISPLAY'] = ':0'
    
    print("🧪 Testing tkinter widgets...")
    
    try:
        # Create root window
        root = tk.Tk()
        root.title("Tkinter Widget Test")
        root.geometry("500x600")
        
        print("✓ Root window created")
        
        # Test basic frame
        main_frame = ttk.Frame(root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)
        print("✓ Main frame created")
        
        # Test title label
        title = ttk.Label(main_frame, text="Widget Test", font=("Arial", 16, "bold"))
        title.pack(pady=(0, 20))
        print("✓ Title label created")
        
        # Test LabelFrame
        control_frame = ttk.LabelFrame(main_frame, text="Test Controls", padding=10)
        control_frame.pack(fill=tk.X, pady=(0, 10))
        print("✓ LabelFrame created")
        
        # Test labels and scales
        ttk.Label(control_frame, text="Test Slider:").grid(row=0, column=0, sticky=tk.W, pady=5)
        
        test_var = tk.DoubleVar(value=50)
        test_scale = ttk.Scale(control_frame, from_=0, to=100, 
                              orient=tk.HORIZONTAL, length=200)
        test_scale.set(50)
        test_scale.grid(row=0, column=1, sticky=tk.EW, padx=(10, 0), pady=5)
        
        value_label = ttk.Label(control_frame, text="50")
        value_label.grid(row=0, column=2, padx=(5, 0), pady=5)
        
        print("✓ Slider created")
        
        # Update function
        def update_value(val):
            value_label.config(text=str(int(float(val))))
            print(f"Slider value: {val}")
        
        test_scale.configure(command=update_value)
        
        # Test combobox
        ttk.Label(control_frame, text="Test Dropdown:").grid(row=1, column=0, sticky=tk.W, pady=5)
        
        combo = ttk.Combobox(control_frame, values=["Option 1", "Option 2", "Option 3"],
                            state="readonly", width=20)
        combo.set("Option 1")
        combo.grid(row=1, column=1, sticky=tk.EW, padx=(10, 0), pady=5)
        print("✓ Combobox created")
        
        # Test buttons
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=10)
        
        def test_button_click():
            print("✓ Button clicked!")
            result_label.config(text="Button clicked successfully!")
        
        test_btn = ttk.Button(button_frame, text="Test Button", command=test_button_click)
        test_btn.pack(side=tk.LEFT, padx=(0, 10))
        
        close_btn = ttk.Button(button_frame, text="Close", command=root.quit)
        close_btn.pack(side=tk.RIGHT)
        
        print("✓ Buttons created")
        
        # Test text widget
        text_frame = ttk.LabelFrame(main_frame, text="Test Text Area", padding=10)
        text_frame.pack(fill=tk.BOTH, expand=True, pady=(10, 0))
        
        text_widget = tk.Text(text_frame, height=10, wrap=tk.WORD)
        text_widget.pack(fill=tk.BOTH, expand=True)
        text_widget.insert(tk.END, "This is a test text area.\n\nIf you can see this, tkinter widgets are working properly!")
        print("✓ Text widget created")
        
        # Result label
        result_label = ttk.Label(main_frame, text="All widgets created successfully!", 
                                foreground="green", font=("Arial", 10, "bold"))
        result_label.pack(pady=10)
        
        # Configure grid weights
        control_frame.columnconfigure(1, weight=1)
        
        # Force window to appear
        root.lift()
        root.attributes('-topmost', True)
        root.after_idle(root.attributes, '-topmost', False)
        root.update()
        
        print("✅ All widgets created successfully!")
        print("🖼️ Check the Pi display for the test window")
        print("🎛️ Try moving the slider and clicking the button")
        
        # Run main loop
        root.mainloop()
        
        return True
        
    except Exception as e:
        print(f"❌ Widget test failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    if test_widgets():
        print("\n✅ Tkinter widgets are working!")
        print("The empty panel issue might be in the main app logic.")
    else:
        print("\n❌ Tkinter widgets are not working properly.")
        print("Use web panel instead: http://localhost:5000")