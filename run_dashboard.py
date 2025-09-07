"""
Streamlit Dashboard Launcher
Quick script to start the Delivery Optimization Dashboard
"""
import subprocess
import sys
import os
from pathlib import Path

def main():
    """Launch the Streamlit dashboard"""
    
    # Get the dashboard directory
    dashboard_dir = Path(__file__).parent / "dashboard"
    main_file = dashboard_dir / "main.py"
    
    if not main_file.exists():
        print("❌ Dashboard main.py not found!")
        print(f"Expected location: {main_file}")
        return
    
    print("🚀 Starting Delivery Optimization Dashboard...")
    print("📍 Dashboard will be available at: http://localhost:8501")
    print("🔄 Starting Streamlit server...")
    
    try:
        # Change to dashboard directory and run streamlit
        os.chdir(dashboard_dir)
        subprocess.run([
            sys.executable, "-m", "streamlit", "run", "main.py",
            "--server.port", "8501",
            "--server.address", "localhost",
            "--browser.gatherUsageStats", "false"
        ])
    except KeyboardInterrupt:
        print("\n✋ Dashboard stopped by user")
    except Exception as e:
        print(f"❌ Error starting dashboard: {e}")

if __name__ == "__main__":
    main()
