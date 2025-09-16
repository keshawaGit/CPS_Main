#!/usr/bin/env python3
"""
Thermal Data Debugging Script
Analyzes thermal data and creates better visualizations
"""

import os
import sys
import numpy as np
import cv2
import matplotlib.pyplot as plt
from pathlib import Path

def analyze_thermal_file(thermal_file_path):
    """Analyze a single thermal numpy file"""
    if not os.path.exists(thermal_file_path):
        print(f"❌ File not found: {thermal_file_path}")
        return
    
    try:
        # Load thermal data
        thermal_data = np.load(thermal_file_path)
        print(f"\n📊 Analyzing: {os.path.basename(thermal_file_path)}")
        print(f"   Shape: {thermal_data.shape}")
        print(f"   Data type: {thermal_data.dtype}")
        
        # Basic statistics
        print(f"   Min temperature: {np.min(thermal_data):.2f}")
        print(f"   Max temperature: {np.max(thermal_data):.2f}")
        print(f"   Mean temperature: {np.mean(thermal_data):.2f}")
        print(f"   Std deviation: {np.std(thermal_data):.2f}")
        print(f"   Temperature range: {np.max(thermal_data) - np.min(thermal_data):.2f}°C")
        
        # Check for NaN values
        nan_count = np.sum(np.isnan(thermal_data))
        print(f"   NaN values: {nan_count} ({nan_count/thermal_data.size*100:.1f}%)")
        
        # Check for invalid values
        inf_count = np.sum(np.isinf(thermal_data))
        print(f"   Infinite values: {inf_count}")
        
        return thermal_data
        
    except Exception as e:
        print(f"❌ Error loading thermal file: {e}")
        return None

def create_improved_thermal_visualization(thermal_data, output_path):
    """Create improved thermal visualization"""
    try:
        # Clean data
        thermal_clean = thermal_data.copy()
        
        # Handle NaN and infinite values
        mask_nan = np.isnan(thermal_clean)
        mask_inf = np.isinf(thermal_clean)
        mask_invalid = mask_nan | mask_inf
        
        if np.any(mask_invalid):
            print(f"   Replacing {np.sum(mask_invalid)} invalid values with mean")
            valid_data = thermal_clean[~mask_invalid]
            if len(valid_data) > 0:
                thermal_clean[mask_invalid] = np.mean(valid_data)
            else:
                thermal_clean.fill(20.0)  # Default room temperature
        
        min_temp = np.min(thermal_clean)
        max_temp = np.max(thermal_clean)
        temp_range = max_temp - min_temp
        
        print(f"   Creating visualization with range: {min_temp:.2f} to {max_temp:.2f}°C")
        
        # Create multiple visualizations
        fig, axes = plt.subplots(2, 3, figsize=(15, 10))
        fig.suptitle(f'Thermal Analysis: {os.path.basename(output_path)}')
        
        # 1. Raw thermal data
        im1 = axes[0,0].imshow(thermal_clean, cmap='gray')
        axes[0,0].set_title('Raw Thermal Data')
        plt.colorbar(im1, ax=axes[0,0], label='Temperature (°C)')
        
        # 2. Jet colormap
        im2 = axes[0,1].imshow(thermal_clean, cmap='jet')
        axes[0,1].set_title('Jet Colormap')
        plt.colorbar(im2, ax=axes[0,1], label='Temperature (°C)')
        
        # 3. Hot colormap
        im3 = axes[0,2].imshow(thermal_clean, cmap='hot')
        axes[0,2].set_title('Hot Colormap')
        plt.colorbar(im3, ax=axes[0,2], label='Temperature (°C)')
        
        # 4. Thermal with auto contrast
        if temp_range > 0:
            thermal_normalized = (thermal_clean - min_temp) / temp_range
        else:
            thermal_normalized = np.zeros_like(thermal_clean)
        
        im4 = axes[1,0].imshow(thermal_normalized, cmap='viridis')
        axes[1,0].set_title('Normalized (Viridis)')
        plt.colorbar(im4, ax=axes[1,0], label='Normalized')
        
        # 5. Temperature histogram
        axes[1,1].hist(thermal_clean.flatten(), bins=50, alpha=0.7)
        axes[1,1].set_title('Temperature Distribution')
        axes[1,1].set_xlabel('Temperature (°C)')
        axes[1,1].set_ylabel('Frequency')
        
        # 6. Enhanced thermal (for OpenCV)
        if temp_range > 0.1:
            thermal_8bit = ((thermal_clean - min_temp) / temp_range * 255).astype(np.uint8)
        else:
            # Very small range - enhance artificially
            thermal_8bit = np.clip((thermal_clean - min_temp) * 50, 0, 255).astype(np.uint8)
        
        thermal_colored = cv2.applyColorMap(thermal_8bit, cv2.COLORMAP_JET)
        thermal_rgb = cv2.cvtColor(thermal_colored, cv2.COLOR_BGR2RGB)
        
        axes[1,2].imshow(thermal_rgb)
        axes[1,2].set_title('OpenCV Enhanced')
        
        # Save the matplotlib figure
        plt.tight_layout()
        analysis_path = output_path.replace('.jpg', '_analysis.png')
        plt.savefig(analysis_path, dpi=150, bbox_inches='tight')
        print(f"   ✓ Analysis saved: {analysis_path}")
        
        # Save enhanced OpenCV version
        enhanced_path = output_path.replace('.jpg', '_enhanced.jpg')
        
        # Add temperature info to the enhanced image
        height, width = thermal_rgb.shape[:2]
        thermal_with_info = thermal_rgb.copy()
        
        # Convert back to BGR for OpenCV text
        thermal_bgr = cv2.cvtColor(thermal_with_info, cv2.COLOR_RGB2BGR)
        
        cv2.putText(thermal_bgr, f"Min: {min_temp:.1f}C", (10, height-60), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(thermal_bgr, f"Max: {max_temp:.1f}C", (10, height-40), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(thermal_bgr, f"Range: {temp_range:.2f}C", (10, height-20), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        cv2.imwrite(enhanced_path, thermal_bgr)
        print(f"   ✓ Enhanced thermal saved: {enhanced_path}")
        
        plt.close()
        return True
        
    except Exception as e:
        print(f"❌ Error creating thermal visualization: {e}")
        return False

def process_session_thermals(session_dir):
    """Process all thermal files in a session"""
    thermal_dir = os.path.join(session_dir, "images", "thermal_raw")
    
    if not os.path.exists(thermal_dir):
        print(f"❌ Thermal directory not found: {thermal_dir}")
        return
    
    print(f"🔍 Processing thermal files in: {thermal_dir}")
    
    # Find all .npy files
    thermal_files = [f for f in os.listdir(thermal_dir) if f.endswith('.npy')]
    
    if not thermal_files:
        print("❌ No thermal files found")
        return
    
    print(f"Found {len(thermal_files)} thermal files")
    
    for thermal_file in thermal_files:
        thermal_path = os.path.join(thermal_dir, thermal_file)
        thermal_data = analyze_thermal_file(thermal_path)
        
        if thermal_data is not None:
            # Create enhanced visualization
            output_name = thermal_file.replace('.npy', '_debug.jpg')
            output_path = os.path.join(thermal_dir, output_name)
            create_improved_thermal_visualization(thermal_data, output_path)

def main():
    """Main function"""
    print("🌡️  Thermal Data Debugging Tool")
    print("=" * 40)
    
    # Find the most recent session
    exports_dir = "data/exports"
    if not os.path.exists(exports_dir):
        print(f"❌ Exports directory not found: {exports_dir}")
        return
    
    sessions = [d for d in os.listdir(exports_dir) if d.startswith("session_")]
    if not sessions:
        print("❌ No session directories found")
        return
    
    latest_session = sorted(sessions)[-1]
    session_path = os.path.join(exports_dir, latest_session)
    
    print(f"📁 Processing latest session: {latest_session}")
    process_session_thermals(session_path)
    
    print("\n✅ Thermal debugging complete!")
    print("Check the thermal_raw directory for:")
    print("  - *_analysis.png: Detailed analysis plots")
    print("  - *_enhanced.jpg: Enhanced thermal visualizations")

if __name__ == "__main__":
    main()
