#!/usr/bin/env python3
"""
Session viewer utility for examining captured images and session data
"""

import os
import json
import sys
from datetime import datetime
from pathlib import Path

def list_sessions():
    """List available sessions"""
    exports_dir = "data/exports"
    if not os.path.exists(exports_dir):
        print("❌ No exports directory found")
        return []
    
    sessions = []
    for item in os.listdir(exports_dir):
        if item.startswith("session_"):
            session_path = os.path.join(exports_dir, item)
            if os.path.isdir(session_path):
                sessions.append(item)
    
    sessions.sort(reverse=True)  # Latest first
    return sessions

def show_session_info(session_id):
    """Show detailed information about a session"""
    session_path = os.path.join("data", "exports", session_id)
    
    if not os.path.exists(session_path):
        print(f"❌ Session not found: {session_id}")
        return
    
    print(f"\n📊 Session Details: {session_id}")
    print("=" * 60)
    
    # Check for session summary
    summary_file = os.path.join(session_path, f"session_summary_{session_id}.json")
    if os.path.exists(summary_file):
        try:
            with open(summary_file, 'r') as f:
                summary = json.load(f)
            
            print(f"📅 Start Time: {summary.get('start_time', 'Unknown')}")
            print(f"📅 End Time: {summary.get('end_time', 'Unknown')}")
            print(f"⏱️  Duration: {summary.get('duration_seconds', 0):.1f} seconds")
            print(f"📸 Captures Completed: {summary.get('captures_completed', 0)}")
            print(f"📡 LoRa Success: {summary.get('successful_transmissions', 0)}")
            print(f"📡 LoRa Failed: {summary.get('failed_transmissions', 0)}")
            
            # Configuration details
            config = summary.get('configuration_used', {})
            capture_settings = config.get('capture_settings', {})
            print(f"🎯 Target Captures: {capture_settings.get('total_captures', 'Unknown')}")
            print(f"⏰ Interval: {capture_settings.get('interval_seconds', 'Unknown')} seconds")
            
        except Exception as e:
            print(f"⚠️  Could not read session summary: {e}")
    
    # Check for CSV log
    csv_file = os.path.join(session_path, "fruit_analysis_log.csv")
    if os.path.exists(csv_file):
        try:
            with open(csv_file, 'r') as f:
                lines = f.readlines()
            detection_count = len(lines) - 1  # Subtract header
            print(f"🍎 Fruit Detections: {detection_count}")
        except Exception as e:
            print(f"⚠️  Could not read CSV file: {e}")
    
    # Check for images
    images_dir = os.path.join(session_path, "images")
    if os.path.exists(images_dir):
        print(f"\n📁 Image Directories:")
        
        for subdir in ["rgb_original", "thermal_raw", "thermal_viz", "detections"]:
            subdir_path = os.path.join(images_dir, subdir)
            if os.path.exists(subdir_path):
                file_count = len([f for f in os.listdir(subdir_path) 
                                if os.path.isfile(os.path.join(subdir_path, f))])
                print(f"  📷 {subdir}: {file_count} files")
                
                # Show file examples
                if file_count > 0:
                    files = os.listdir(subdir_path)[:3]  # Show first 3
                    for file in files:
                        print(f"    - {file}")
                    if file_count > 3:
                        print(f"    ... and {file_count - 3} more files")
    
    print(f"\n📂 Session Directory: {session_path}")

def view_latest_session():
    """View the latest session"""
    sessions = list_sessions()
    if not sessions:
        print("❌ No sessions found")
        return
    
    latest_session = sessions[0]
    show_session_info(latest_session)

def view_session_files(session_id):
    """Show all files in a session"""
    session_path = os.path.join("data", "exports", session_id)
    
    if not os.path.exists(session_path):
        print(f"❌ Session not found: {session_id}")
        return
    
    print(f"\n📁 All Files in {session_id}:")
    print("=" * 60)
    
    def list_files_recursive(directory, prefix=""):
        items = []
        try:
            for item in os.listdir(directory):
                item_path = os.path.join(directory, item)
                if os.path.isdir(item_path):
                    items.append(f"{prefix}📁 {item}/")
                    items.extend(list_files_recursive(item_path, prefix + "  "))
                else:
                    # Get file size
                    try:
                        size = os.path.getsize(item_path)
                        if size > 1024*1024:
                            size_str = f"{size/(1024*1024):.1f}MB"
                        elif size > 1024:
                            size_str = f"{size/1024:.1f}KB"
                        else:
                            size_str = f"{size}B"
                        items.append(f"{prefix}📄 {item} ({size_str})")
                    except:
                        items.append(f"{prefix}📄 {item}")
        except Exception as e:
            items.append(f"{prefix}❌ Error reading directory: {e}")
        
        return items
    
    files = list_files_recursive(session_path)
    for file in files:
        print(file)

def main():
    """Main function"""
    print("🔍 Session Viewer - Fruit Analysis Data")
    print("=" * 50)
    
    sessions = list_sessions()
    
    if not sessions:
        print("❌ No sessions found in data/exports/")
        return
    
    print(f"📊 Found {len(sessions)} sessions:")
    for i, session in enumerate(sessions[:10]):  # Show latest 10
        print(f"  {i+1}. {session}")
    
    if len(sessions) > 10:
        print(f"  ... and {len(sessions) - 10} more sessions")
    
    # Check if specific session requested
    if len(sys.argv) > 1:
        session_id = sys.argv[1]
        if session_id.startswith("session_"):
            show_session_info(session_id)
            print("\n" + "="*60)
            view_session_files(session_id)
        else:
            print(f"❌ Invalid session ID format: {session_id}")
            print("Expected format: session_YYYYMMDD_HHMMSS")
    else:
        # Show latest session by default
        print(f"\n🕐 Latest Session Details:")
        view_latest_session()
        
        latest_session = sessions[0]
        print("\n" + "="*60)
        view_session_files(latest_session)
        
        print(f"\n💡 To view a specific session:")
        print(f"   python view_session.py {latest_session}")

if __name__ == "__main__":
    main()
