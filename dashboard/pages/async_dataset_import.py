"""
Async Dataset Import Page for Streamlit Dashboard
"""

import streamlit as st
import requests
import pandas as pd
import time
import asyncio
from dashboard.utils.api_client import DeliveryOptimizationAPI

def show_async_dataset_import():
    """Show the async dataset import interface"""
    st.header("🚀 Async Dataset Import")
    st.markdown("Import large CSV datasets with background processing and real-time progress tracking.")
    
    # Initialize API client
    api_client = DeliveryOptimizationAPI()
    
    # Create two columns
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("📁 Upload Dataset")
        
        # File upload
        uploaded_file = st.file_uploader(
            "Choose a CSV file",
            type=['csv'],
            help="Upload processed delivery data with lat/lng coordinates"
        )
        
        # Import options
        with st.expander("🛠️ Import Options"):
            clear_existing = st.checkbox(
                "Clear existing data before import",
                value=True,
                help="Remove all existing orders before importing new data"
            )
            
            batch_size = st.slider(
                "Batch size",
                min_value=100,
                max_value=2000,
                value=500,
                step=100,
                help="Number of records to process per batch"
            )
    
    with col2:
        st.subheader("📊 Database Status")
        
        # Get database status
        if st.button("🔄 Refresh Status"):
            with st.spinner("Getting database status..."):
                try:
                    response = requests.get(f"{api_client.base_url}/api/v1/async/database-status")
                    if response.status_code == 200:
                        status = response.json()
                        st.success("✅ Database Connected")
                        st.metric("Total Orders", f"{status['total_orders']:,}")
                        st.metric("Recent Orders", f"{status['recent_orders']:,}")
                    else:
                        st.error(f"❌ Status Error: {response.status_code}")
                except Exception as e:
                    st.error(f"❌ Connection Error: {e}")
    
    # Process uploaded file
    if uploaded_file is not None:
        st.subheader("📋 File Preview")
        
        # Show file info
        file_details = {
            "Filename": uploaded_file.name,
            "File size": f"{uploaded_file.size / 1024 / 1024:.2f} MB",
            "File type": uploaded_file.type
        }
        
        for key, value in file_details.items():
            st.write(f"**{key}:** {value}")
        
        # Preview data
        try:
            df = pd.read_csv(uploaded_file)
            st.write(f"**Total records:** {len(df):,}")
            st.write("**Sample data:**")
            st.dataframe(df.head(5))
            
            # Validate required columns
            required_cols = ['lat', 'lng']
            missing_cols = [col for col in required_cols if col not in df.columns]
            
            if missing_cols:
                st.error(f"❌ Missing required columns: {missing_cols}")
                st.info("Required columns: lat, lng")
                return
            else:
                st.success("✅ All required columns present")
            
            # Reset file pointer for upload
            uploaded_file.seek(0)
            
        except Exception as e:
            st.error(f"❌ Error reading file: {e}")
            return
        
        # Import button
        st.subheader("🚀 Start Import")
        
        if st.button("🎯 Start Async Import", type="primary"):
            with st.spinner("Starting import job..."):
                try:
                    # Start async import
                    files = {"file": uploaded_file}
                    data = {
                        "clear_existing": clear_existing,
                        "batch_size": batch_size
                    }
                    
                    response = requests.post(
                        f"{api_client.base_url}/api/v1/async/import-csv-async",
                        files=files,
                        data=data
                    )
                    
                    if response.status_code == 200:
                        result = response.json()
                        job_id = result["job_id"]
                        
                        st.success(f"✅ Import job started!")
                        st.info(f"Job ID: `{job_id}`")
                        
                        # Store job ID in session state for tracking
                        if "import_jobs" not in st.session_state:
                            st.session_state.import_jobs = []
                        
                        st.session_state.import_jobs.append({
                            "job_id": job_id,
                            "filename": uploaded_file.name,
                            "start_time": time.time()
                        })
                        
                        st.rerun()
                        
                    else:
                        st.error(f"❌ Import failed: {response.text}")
                        
                except Exception as e:
                    st.error(f"❌ Error starting import: {e}")
    
    # Show active jobs
    if "import_jobs" in st.session_state and st.session_state.import_jobs:
        st.subheader("📊 Active Import Jobs")
        
        # Auto-refresh toggle
        auto_refresh = st.checkbox("🔄 Auto-refresh (5s)", value=True)
        
        jobs_to_remove = []
        
        for i, job in enumerate(st.session_state.import_jobs):
            job_id = job["job_id"]
            
            # Create container for this job
            job_container = st.container()
            
            with job_container:
                st.write(f"**Job:** `{job_id[:8]}...` | **File:** {job['filename']}")
                
                try:
                    # Get job status
                    response = requests.get(f"{api_client.base_url}/api/v1/async/import-status/{job_id}")
                    
                    if response.status_code == 200:
                        status = response.json()
                        
                        # Show status
                        status_text = status.get("status", "unknown")
                        if status_text == "running":
                            st.info(f"🏃 Running - {status.get('progress', 0):.1f}% complete")
                        elif status_text == "completed":
                            st.success(f"✅ Completed - {status.get('imported', 0):,} records imported")
                            jobs_to_remove.append(i)
                        elif status_text == "failed":
                            st.error(f"❌ Failed - {status.get('error', 'Unknown error')}")
                            jobs_to_remove.append(i)
                        else:
                            st.warning(f"⏳ {status_text.title()}")
                        
                        # Show progress bar for running jobs
                        if status_text == "running" and "progress" in status:
                            progress = status["progress"] / 100
                            st.progress(progress)
                            
                            # Show detailed metrics
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Imported", f"{status.get('imported', 0):,}")
                            with col2:
                                st.metric("Batch", f"{status.get('current_batch', 0)}/{status.get('total_batches', 0)}")
                            with col3:
                                if "elapsed_seconds" in status:
                                    st.metric("Time", f"{status['elapsed_seconds']:.1f}s")
                        
                        # Show completion summary
                        elif status_text == "completed":
                            col1, col2, col3, col4 = st.columns(4)
                            with col1:
                                st.metric("Imported", f"{status.get('imported', 0):,}")
                            with col2:
                                st.metric("Skipped", f"{status.get('skipped', 0):,}")
                            with col3:
                                st.metric("Success Rate", f"{status.get('success_rate', 0):.1f}%")
                            with col4:
                                if "elapsed_seconds" in status:
                                    st.metric("Time", f"{status['elapsed_seconds']:.1f}s")
                    
                    else:
                        st.error(f"❌ Cannot get status for job {job_id[:8]}...")
                        
                except Exception as e:
                    st.error(f"❌ Error checking job status: {e}")
                
                st.divider()
        
        # Remove completed jobs
        for i in reversed(jobs_to_remove):
            st.session_state.import_jobs.pop(i)
        
        # Auto-refresh
        if auto_refresh and any(
            requests.get(f"{api_client.base_url}/api/v1/async/import-status/{job['job_id']}").json().get("status") == "running"
            for job in st.session_state.import_jobs
            if requests.get(f"{api_client.base_url}/api/v1/async/import-status/{job['job_id']}").status_code == 200
        ):
            time.sleep(5)
            st.rerun()
    
    # Job management
    if "import_jobs" in st.session_state and st.session_state.import_jobs:
        st.subheader("🧹 Job Management")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("🗑️ Clear Completed Jobs"):
                try:
                    response = requests.delete(f"{api_client.base_url}/api/v1/async/clear-jobs")
                    if response.status_code == 200:
                        result = response.json()
                        st.success(f"✅ {result['message']}")
                    else:
                        st.error("❌ Failed to clear jobs")
                except Exception as e:
                    st.error(f"❌ Error: {e}")
        
        with col2:
            if st.button("🔄 Clear Local Jobs"):
                st.session_state.import_jobs = []
                st.success("✅ Local job list cleared")
                st.rerun()

if __name__ == "__main__":
    show_async_dataset_import()
