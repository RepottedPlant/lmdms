"""
System Configuration Page
Configure API settings, optimization parameters, and system preferences
"""
import streamlit as st
import requests
import json
from datetime import datetime

st.set_page_config(
    page_title="System Configuration",
    page_icon="⚙️",
    layout="wide"
)

# Import API client
import sys
sys.path.append("..")
from utils.api_client import get_api_client

st.title("⚙️ System Configuration")
st.markdown("**Configure optimization parameters and system settings**")

api = get_api_client()

# API Configuration
st.header("🔌 API Configuration")

col1, col2 = st.columns(2)

with col1:
    st.subheader("Connection Settings")
    
    api_url = st.text_input(
        "API Base URL",
        value="http://localhost:8001",
        help="Base URL for the FastAPI backend"
    )
    
    # Test connection
    if st.button("🔍 Test Connection"):
        try:
            response = requests.get(f"{api_url}/health", timeout=5)
            if response.status_code == 200:
                st.success("✅ Connection successful!")
            else:
                st.error(f"❌ Connection failed: {response.status_code}")
        except Exception as e:
            st.error(f"❌ Connection error: {str(e)}")

with col2:
    st.subheader("API Status")
    
    if api.health_check():
        st.success("✅ API Server Online")
        
        # Get API info
        try:
            response = requests.get(f"{api.base_url}/api/v1/")
            if response.status_code == 200:
                api_info = response.json()
                st.json(api_info)
        except:
            st.warning("Could not retrieve API information")
    else:
        st.error("❌ API Server Offline")

# Optimization Configuration
st.header("🎯 Optimization Parameters")

st.subheader("Default Cost Parameters")

col1, col2, col3 = st.columns(3)

with col1:
    default_cost_per_km = st.number_input(
        "Default Cost per KM ($)",
        min_value=0.1,
        max_value=5.0,
        value=0.5,
        step=0.1,
        help="Default delivery cost per kilometer"
    )

with col2:
    default_depot_cost = st.number_input(
        "Default Annual Depot Cost ($)",
        min_value=1000,
        max_value=100000,
        value=10000,
        step=1000,
        help="Default fixed annual cost per depot"
    )

with col3:
    default_time_per_km = st.number_input(
        "Default Time per KM (minutes)",
        min_value=0.5,
        max_value=10.0,
        value=1.5,
        step=0.1,
        help="Default travel time per kilometer"
    )

st.subheader("Algorithm Settings")

col1, col2 = st.columns(2)

with col1:
    max_iterations = st.slider(
        "Maximum K-means Iterations",
        min_value=10,
        max_value=1000,
        value=100,
        help="Maximum iterations for k-means clustering algorithm"
    )

with col2:
    max_depots = st.slider(
        "Maximum Number of Depots",
        min_value=5,
        max_value=20,
        value=10,
        help="Maximum number of depots allowed in optimization"
    )

# Performance Settings
st.header("⚡ Performance Settings")

col1, col2 = st.columns(2)

with col1:
    st.subheader("Cache Settings")
    
    cache_ttl = st.slider(
        "Cache TTL (seconds)",
        min_value=60,
        max_value=3600,
        value=300,
        help="Time-to-live for cached API responses"
    )
    
    if st.button("🗑️ Clear Cache"):
        st.cache_data.clear()
        st.success("Cache cleared successfully!")

with col2:
    st.subheader("Display Settings")
    
    max_orders_map = st.slider(
        "Max Orders on Map",
        min_value=50,
        max_value=1000,
        value=200,
        help="Maximum number of orders to display on map for performance"
    )
    
    auto_refresh = st.checkbox(
        "Auto-refresh Data",
        value=False,
        help="Automatically refresh data every 5 minutes"
    )

# Data Management
st.header("💾 Data Management")

col1, col2 = st.columns(2)

with col1:
    st.subheader("Export Settings")
    
    export_format = st.selectbox(
        "Default Export Format",
        ["JSON", "CSV", "Excel"],
        help="Default format for data exports"
    )
    
    include_metadata = st.checkbox(
        "Include Metadata in Exports",
        value=True,
        help="Include timestamps and configuration in exports"
    )

with col2:
    st.subheader("Data Validation")
    
    validate_coordinates = st.checkbox(
        "Validate Coordinates",
        value=True,
        help="Validate latitude/longitude ranges"
    )
    
    check_data_quality = st.checkbox(
        "Check Data Quality",
        value=True,
        help="Perform data quality checks before optimization"
    )

# Save Configuration
st.header("💾 Save Configuration")

if st.button("💾 Save Settings", type="primary"):
    config = {
        "api_url": api_url,
        "optimization": {
            "default_cost_per_km": default_cost_per_km,
            "default_depot_cost": default_depot_cost,
            "default_time_per_km": default_time_per_km,
            "max_iterations": max_iterations,
            "max_depots": max_depots
        },
        "performance": {
            "cache_ttl": cache_ttl,
            "max_orders_map": max_orders_map,
            "auto_refresh": auto_refresh
        },
        "data": {
            "export_format": export_format,
            "include_metadata": include_metadata,
            "validate_coordinates": validate_coordinates,
            "check_data_quality": check_data_quality
        },
        "saved_at": datetime.now().isoformat()
    }
    
    # In a real application, you would save this to a config file or database
    st.session_state['system_config'] = config
    st.success("✅ Configuration saved successfully!")
    
    # Show saved config
    with st.expander("📄 View Saved Configuration"):
        st.json(config)

# System Information
st.header("ℹ️ System Information")

col1, col2 = st.columns(2)

with col1:
    st.subheader("Environment Info")
    st.code(f"""
Dashboard: Streamlit
API: FastAPI
Database: PostgreSQL + PostGIS
ML Libraries: scikit-learn, geopy
Visualization: Plotly, Folium
    """)

with col2:
    st.subheader("Current Session")
    
    if 'optimization_result' in st.session_state:
        result = st.session_state['optimization_result']
        st.success(f"✅ Last optimization: {result.get('num_depots')} depots")
        st.info(f"Total cost: ${result.get('total_cost', 0):,.2f}")
    else:
        st.info("No optimization results in current session")

# Debug Information
with st.expander("🔧 Debug Information"):
    st.subheader("Session State")
    st.write("Current session state keys:")
    st.write(list(st.session_state.keys()))
    
    if st.checkbox("Show full session state"):
        st.json(dict(st.session_state))

st.markdown("---")
st.markdown("*Configuration changes will apply to the current session. For persistent settings, consider implementing a configuration file or database storage.*")
