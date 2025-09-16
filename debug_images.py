#!/usr/bin/env python3
"""
Debug script to analyze captured images and diagnose thermal/RGB issues
"""

import os
import sys
import cv2
import numpy as np
import json
from datetime import datetime
from pathlib import Path

def analyze_session_data(session_path: str):
    """Analyze captured session data"""
    print(f"\n🔍 Analyzing session: {session_path}")
    print("=" * 60)
    
    if not os.path.exists(session_path):
        print(f"❌ Session path not found: {session_path}")
        return
    
    # Check session structure
    print("\n📁 Session Structure:")
    for root, dirs, files in os.walk(session_path):
        level = root.replace(session_path, '').count(os.sep)
        indent = ' ' * 2 * level
        print(f"{indent}{os.path.basename(root)}/")
        sub_indent = ' ' * 2 * (level + 1)
        for file in files:
            file_path = os.path.join(root, file)
            file_size = os.path.getsize(file_path)
            print(f"{sub_indent}{file} ({file_size} bytes)")
    
    # Analyze CSV log
    csv_file = os.path.join(session_path, "fruit_analysis_log.csv")
    if os.path.exists(csv_file):
        print(f"\n📊 CSV Log Analysis:")
        with open(csv_file, 'r') as f:
            lines = f.readlines()
        print(f"   Total lines: {len(lines)}")
        if len(lines) > 1:
            print("   Headers:", lines[0].strip())
            for i, line in enumerate(lines[1:], 1):
                print(f"   Row {i}: {line.strip()}")
        else:
            print("   No data rows (headers only)")
    
    # Analyze session summary
    summary_files = [f for f in os.listdir(session_path) if f.startswith("session_summary")]
    if summary_files:
        summary_file = os.path.join(session_path, summary_files[0])
        print(f"\n📋 Session Summary ({summary_files[0]}):")
        with open(summary_file, 'r') as f:
            summary = json.load(f)
        
        for key, value in summary.items():
            if key != "configuration_used":
                print(f"   {key}: {value}")
    
    # Analyze images
    images_dir = os.path.join(session_path, "images")
    if os.path.exists(images_dir):
        print(f"\n🖼️  Image Analysis:")
        
        # RGB images
        rgb_dir = os.path.join(images_dir, "rgb_original")
        if os.path.exists(rgb_dir):
            rgb_files = [f for f in os.listdir(rgb_dir) if f.endswith('.jpg')]
            print(f"   RGB images: {len(rgb_files)}")
            for rgb_file in rgb_files[:3]:  # Show first 3
                rgb_path = os.path.join(rgb_dir, rgb_file)
                img = cv2.imread(rgb_path)
                if img is not None:
                    height, width, channels = img.shape
                    print(f"      {rgb_file}: {width}x{height}x{channels}")
                    
                    # Analyze color distribution
                    mean_bgr = np.mean(img, axis=(0, 1))
                    print(f"         Mean BGR: {mean_bgr}")
                else:
                    print(f"      {rgb_file}: Failed to load")
        
        # Thermal raw data
        thermal_dir = os.path.join(images_dir, "thermal_raw")
        if os.path.exists(thermal_dir):
            thermal_files = [f for f in os.listdir(thermal_dir) if f.endswith('.npy')]
            print(f"   Thermal raw files: {len(thermal_files)}")
            for thermal_file in thermal_files[:3]:  # Show first 3
                thermal_path = os.path.join(thermal_dir, thermal_file)
                try:
                    thermal_data = np.load(thermal_path)
                    print(f"      {thermal_file}: {thermal_data.shape}, dtype: {thermal_data.dtype}")
                    print(f"         Min: {np.min(thermal_data):.2f}, Max: {np.max(thermal_data):.2f}")
                    print(f"         Mean: {np.mean(thermal_data):.2f}, Std: {np.std(thermal_data):.2f}")
                    
                    # Check for NaN values
                    nan_count = np.sum(np.isnan(thermal_data))
                    if nan_count > 0:
                        print(f"         NaN values: {nan_count}/{thermal_data.size}")
                    
                except Exception as e:
                    print(f"      {thermal_file}: Error loading - {e}")
        
        # Thermal visualizations
        thermal_viz_dir = os.path.join(images_dir, "thermal_viz")
        if os.path.exists(thermal_viz_dir):
            thermal_viz_files = [f for f in os.listdir(thermal_viz_dir) if f.endswith('.jpg')]
            print(f"   Thermal viz images: {len(thermal_viz_files)}")
            for viz_file in thermal_viz_files[:3]:  # Show first 3
                viz_path = os.path.join(thermal_viz_dir, viz_file)
                img = cv2.imread(viz_path)
                if img is not None:
                    height, width, channels = img.shape
                    print(f"      {viz_file}: {width}x{height}x{channels}")
                    
                    # Check if it's mostly blue (indicates problem)
                    mean_bgr = np.mean(img, axis=(0, 1))
                    if mean_bgr[0] > mean_bgr[1] and mean_bgr[0] > mean_bgr[2]:  # More blue than red/green
                        print(f"         ⚠️  Appears mostly blue - BGR: {mean_bgr}")
                    else:
                        print(f"         ✓ Good color distribution - BGR: {mean_bgr}")
                else:
                    print(f"      {viz_file}: Failed to load")

def find_latest_session():
    """Find the latest session directory"""
    exports_dir = "data/exports"
    if not os.path.exists(exports_dir):
        print(f"❌ No exports directory found: {exports_dir}")
        return None
    
    session_dirs = [d for d in os.listdir(exports_dir) if d.startswith("session_")]
    if not session_dirs:
        print(f"❌ No session directories found in {exports_dir}")
        return None
    
    # Sort by name (which includes timestamp)
    latest_session = sorted(session_dirs)[-1]
    return os.path.join(exports_dir, latest_session)

def create_thermal_test_visualization(thermal_data: np.ndarray) -> np.ndarray:
    """Create a test thermal visualization to debug issues"""
    print("\n🧪 Creating test thermal visualization...")
    
    # Clean the data
    thermal_clean = thermal_data.copy().astype(np.float32)
    
    # Handle NaN values
    mask = np.isnan(thermal_clean)
    if np.any(mask):
        thermal_clean[mask] = np.nanmean(thermal_clean)
        print(f"   Replaced {np.sum(mask)} NaN values")
    
    # Get statistics
    min_temp = np.min(thermal_clean)
    max_temp = np.max(thermal_clean)
    mean_temp = np.mean(thermal_clean)
    temp_range = max_temp - min_temp
    
    print(f"   Temperature range: {min_temp:.2f} to {max_temp:.2f}°C (range: {temp_range:.2f}°C)")
    
    # Try different normalization strategies
    visualizations = {}
    
    # Strategy 1: Standard normalization
    if temp_range > 0:
        norm_standard = ((thermal_clean - min_temp) / temp_range * 255).astype(np.uint8)
        vis_standard = cv2.applyColorMap(norm_standard, cv2.COLORMAP_JET)
        visualizations['standard'] = vis_standard
    
    # Strategy 2: Histogram equalization
    thermal_uint = ((thermal_clean - min_temp) / max(temp_range, 0.1) * 255).astype(np.uint8)
    thermal_eq = cv2.equalizeHist(thermal_uint)
    vis_equalized = cv2.applyColorMap(thermal_eq, cv2.COLORMAP_INFERNO)
    visualizations['equalized'] = vis_equalized
    
    # Strategy 3: Percentile-based normalization
    p1, p99 = np.percentile(thermal_clean, [1, 99])
    thermal_clipped = np.clip(thermal_clean, p1, p99)
    if p99 - p1 > 0:
        norm_percentile = ((thermal_clipped - p1) / (p99 - p1) * 255).astype(np.uint8)
        vis_percentile = cv2.applyColorMap(norm_percentile, cv2.COLORMAP_VIRIDIS)
        visualizations['percentile'] = vis_percentile
    
    return visualizations

def main():
    """Main debug function"""
    print("🔧 Thermal/RGB Debug Analysis Tool")
    print("=" * 40)
    
    # Change to project directory
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    
    # Find latest session
    latest_session = find_latest_session()
    if latest_session:
        analyze_session_data(latest_session)
        
        # Try to create test visualizations from thermal data
        thermal_dir = os.path.join(latest_session, "images", "thermal_raw")
        if os.path.exists(thermal_dir):
            thermal_files = [f for f in os.listdir(thermal_dir) if f.endswith('.npy')]
            if thermal_files:
                thermal_path = os.path.join(thermal_dir, thermal_files[0])
                try:
                    thermal_data = np.load(thermal_path)
                    test_visualizations = create_thermal_test_visualization(thermal_data)
                    
                    # Save test visualizations
                    test_dir = os.path.join(latest_session, "debug_thermal_tests")
                    os.makedirs(test_dir, exist_ok=True)
                    
                    for method, vis in test_visualizations.items():
                        test_path = os.path.join(test_dir, f"thermal_test_{method}.jpg")
                        cv2.imwrite(test_path, vis)
                        print(f"   Saved test visualization: {test_path}")
                    
                    print(f"\n✓ Created {len(test_visualizations)} test thermal visualizations")
                    print(f"   Check {test_dir} for comparison")
                    
                except Exception as e:
                    print(f"❌ Failed to create test visualizations: {e}")
    else:
        print("❌ No session data found to analyze")
        print("\n💡 Run 'python main.py' first to capture some data")

if __name__ == "__main__":
    main()
