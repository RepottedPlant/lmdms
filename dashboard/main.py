"""
Delivery Optimization System - Streamlit Dashboard
Main dashboard for depot location optimization and analytics
"""
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import folium
from streamlit_folium import st_folium
import pandas as pd
import sys
import os
import time
from datetime import datetime
from datetime import datetime
import time
import requests

# Configure page
st.set_page_config(
    page_title="Delivery Optimization Dashboard",
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Import our API client
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from utils.api_client import get_api_client, extract_order_coordinates, format_cost, format_distance, get_depot_colors, get_routing_api_client

# Initialize API client
api = get_api_client()
api_client = get_routing_api_client()

# Custom CSS for better styling
st.markdown("""
<style>
    .main > div {
        padding-top: 2rem;
    }
    .stMetric {
        background-color: #1c2331;;
        border: 1px solid #1c2331;;
        padding: 1rem;
        border-radius: 0.5rem;
        margin: 0.5rem 0;
    }
    .depot-info {
        background-color: #1c2331;;
        padding: 1rem;
        border-radius: 0.5rem;
        border-left: 4px solid #007bff;
        margin: 0.5rem 0;
    }
</style>
""", unsafe_allow_html=True)

# Header
st.title("🚚 Delivery Optimization Dashboard")
st.markdown("**AI-Powered Depot Location Optimization for Logistics**")

# Sidebar for controls
st.sidebar.header("🔧 Optimization Controls")

# API Health Check
if not api.health_check():
    st.error("⚠️ Cannot connect to API server. Please ensure the FastAPI server is running on http://localhost:8001")
    st.stop()

st.sidebar.success("✅ API Connected")

# Get optimization summary
@st.cache_data(ttl=300)  # Cache for 5 minutes
def load_summary():
    return api.get_optimization_summary()

@st.cache_data(ttl=300)
def load_order_stats():
    return api.get_order_stats()

summary_data = load_summary()
order_stats = load_order_stats()

# Main content tabs
tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8, tab9 = st.tabs(["📊 Overview", "🎯 Depot Optimization", "🗺️ Map View", "📈 Analytics", "🚛 Vehicle Recommendation", "⏱️ Task Monitor", "📁 Data Import", "🚀 Async Import", "🚚 Vehicles & Routing"])

with tab1:
    st.header("📊 System Overview")
    
    if summary_data:
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric(
                label="Total Orders",
                value=f"{summary_data.get('total_orders', 0):,}",
                help="Total delivery orders in the system"
            )
        
        with col2:
            recommended = summary_data.get('recommended_depots', 0)
            st.metric(
                label="Recommended Depots",
                value=recommended,
                help="AI-recommended number of depots for optimal coverage"
            )
        
        with col3:
            bounds = summary_data.get('geographic_bounds', {})
            # Use the properly calculated geographic area from the API
            area = bounds.get('geographic_area', 0)
            st.metric(
                label="Coverage Area",
                value=f"{area:.1f} km²",
                help="Geographic area covered by delivery orders"
            )
        
        with col4:
            potential = summary_data.get('optimization_potential', 'Unknown')
            color = {"high": "🟢", "medium": "🟡", "low": "🔴"}.get(potential, "⚪")
            st.metric(
                label="Optimization Potential", 
                value=f"{color} {potential.title()}",
                help="Potential for cost savings through optimization"
            )
    
    # Geographic bounds visualization
    if summary_data and summary_data.get('geographic_bounds'):
        st.subheader("📍 Geographic Coverage")
        bounds = summary_data['geographic_bounds']
        
        col1, col2 = st.columns(2)
        with col1:
            min_lat = bounds.get('min_lat') or 0
            max_lat = bounds.get('max_lat') or 0
            min_lon = bounds.get('min_lon') or 0
            max_lon = bounds.get('max_lon') or 0
            lat_range = bounds.get('lat_range') or 0
            lon_range = bounds.get('lon_range') or 0
            
            st.markdown(f"""
            **Geographic Bounds:**
            - **Latitude**: {min_lat:.4f}° to {max_lat:.4f}°
            - **Longitude**: {min_lon:.4f}° to {max_lon:.4f}°
            - **Range**: {lat_range:.4f}° × {lon_range:.4f}°
            """)
        
        with col2:
            if order_stats:
                avg_distance = order_stats.get('avg_distance_from_center', 0)
                max_distance = order_stats.get('max_distance_from_center', 0)
                st.markdown(f"""
                **Order Distribution:**
                - **Average Distance from Center**: {format_distance(avg_distance)}
                - **Maximum Distance**: {format_distance(max_distance)}
                - **Total Orders**: {order_stats.get('total_orders', 0):,}
                """)

with tab2:
    st.header("🎯 Depot Location Optimization")
    
    # Warehouse Recommendation Section
    st.subheader("🤖 AI Warehouse Recommendation v2.0")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.markdown("""
        **Enhanced with Adaptive Silhouette Analysis**
        
        Get AI-powered recommendations using our improved algorithm that:
        - ✅ Uses proper geographic measurements (km² instead of degree²)
        - ✅ Eliminates sampling bias with spatial sampling
        - ✅ Employs adaptive silhouette scoring for all dataset sizes
        - ✅ Transforms coordinates to metric space for accuracy
        """)
        
        recommendation_method = st.selectbox(
            "Recommendation Method",
            options=["auto", "adaptive_silhouette", "hybrid", "elbow", "density", "coverage"],
            index=0,
            help="Auto now prioritizes adaptive silhouette for most datasets. Adaptive silhouette provides the most accurate clustering analysis."
        )
    
    with col2:
        if st.button("🧠 Get AI Recommendation", type="primary"):
            with st.spinner("Analyzing your data..."):
                try:
                    recommendation = api.get_warehouse_recommendation(method=recommendation_method)
                    
                    if recommendation:
                        st.session_state['warehouse_recommendation'] = recommendation
                        
                        # Display recommendation
                        recommended_num = recommendation.get('recommended_warehouses', 2)
                        confidence = recommendation.get('confidence', 0.0)
                        method_used = recommendation.get('method_used', 'unknown')
                        
                        # Color code confidence
                        if confidence > 0.8:
                            confidence_color = "🟢"
                        elif confidence > 0.6:
                            confidence_color = "🟡"
                        else:
                            confidence_color = "🔴"
                        
                        st.success(f"✅ Recommended: **{recommended_num} warehouses**")
                        st.info(f"{confidence_color} Confidence: {confidence:.1%} (Method: {method_used})")
                        
                        # Store recommendation for use in optimization
                        st.session_state['recommended_warehouses'] = recommended_num
                        
                    else:
                        st.error("Failed to get warehouse recommendation")
                        
                except Exception as e:
                    st.error(f"Error getting recommendation: {e}")
    
    # Display recommendation details if available
    if 'warehouse_recommendation' in st.session_state:
        rec = st.session_state['warehouse_recommendation']
        analysis = rec.get('analysis', {})
        method_details = rec.get('method_details', {})
        
        with st.expander("📊 Enhanced Recommendation Analysis Details"):
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.metric("Total Orders", f"{analysis.get('total_orders', 0):,}")
                # Show geographic area in km² now
                area = analysis.get('geographic_area', 0)
                st.metric("Geographic Area", f"{area:.1f} km²")
            
            with col2:
                # Show density per km² now
                density = analysis.get('density', 0)
                st.metric("Order Density", f"{density:.1f} orders/km²")
                st.metric("Avg Distance from Center", f"{analysis.get('avg_distance_from_center', 0):.2f} km")
            
            with col3:
                optimization_potential = analysis.get('optimization_potential', 'unknown')
                complexity_level = analysis.get('complexity_level', 'unknown')
                
                potential_colors = {"high": "🟢", "medium": "🟡", "low": "🔴"}
                complexity_colors = {"simple": "🟢", "moderate": "🟡", "complex": "🟠", "very_complex": "🔴"}
                
                st.metric(
                    "Optimization Potential", 
                    f"{potential_colors.get(optimization_potential, '⚪')} {optimization_potential.title()}"
                )
                st.metric(
                    "Complexity Level",
                    f"{complexity_colors.get(complexity_level, '⚪')} {complexity_level.replace('_', ' ').title()}"
                )
            
            # Show method-specific details
            if method_details:
                st.markdown("### 🔬 Algorithm Details")
                
                # Show adaptive silhouette details if available
                if 'max_silhouette_score' in method_details:
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        score = method_details['max_silhouette_score']
                        score_color = "🟢" if score > 0.5 else "🟡" if score > 0.3 else "🔴"
                        st.metric("Silhouette Score", f"{score_color} {score:.3f}")
                    with col2:
                        st.metric("Sample Size", f"{method_details.get('sample_size', 0):,}")
                    with col3:
                        st.metric("Used Metric Coords", "✅" if method_details.get('used_metric_coordinates') else "❌")
                    
                    # Show silhouette scores for different k values
                    if 'silhouette_scores' in method_details and 'k_range' in method_details:
                        scores = method_details['silhouette_scores']
                        k_range = method_details['k_range']
                        
                        st.markdown("**Silhouette Scores by Number of Warehouses:**")
                        score_df = pd.DataFrame({
                            'Warehouses': k_range,
                            'Silhouette Score': scores
                        })
                        
                        fig = px.line(score_df, x='Warehouses', y='Silhouette Score',
                                    title='Adaptive Silhouette Analysis',
                                    markers=True)
                        fig.update_layout(height=300)
                        st.plotly_chart(fig, use_container_width=True)
    
    st.markdown("---")
    
    # Optimization parameters
    st.subheader("⚙️ Configuration")
    col1, col2, col3 = st.columns(3)
    
    with col1:
        # Use recommended number if available, otherwise use summary default
        default_warehouses = st.session_state.get('recommended_warehouses', summary_data.get('recommended_depots', 3))
        
        num_depots = st.slider(
            "Number of Depots",
            min_value=1,
            max_value=8,
            value=default_warehouses,
            help="Number of depot locations to optimize (AI recommended above)"
        )
        
        # Show if using AI recommendation
        if 'recommended_warehouses' in st.session_state:
            if num_depots == st.session_state['recommended_warehouses']:
                st.success("✅ Using AI recommendation")
            else:
                st.info(f"💡 AI suggests {st.session_state['recommended_warehouses']} warehouses")
    
    with col2:
        cost_per_km = st.number_input(
            "Cost per Kilometer ($)",
            min_value=0.1,
            max_value=2.0,
            value=0.5,
            step=0.1,
            help="Delivery cost per kilometer (fuel + vehicle)"
        )
    
    with col3:
        depot_fixed_cost = st.number_input(
            "Annual Depot Cost ($)",
            min_value=1000,
            max_value=50000,
            value=10000,
            step=1000,
            help="Fixed annual cost per depot (rent + operations)"
        )
    
    # Advanced options
    with st.expander("🔧 Advanced Options"):
        # Auto-select optimization mode based on dataset size
        total_orders = summary_data.get('total_orders', 0) if summary_data else 0
        
        if total_orders < 1000:
            default_mode_index = 0  # Fast Enhanced
            auto_recommendation = "Fast Enhanced (recommended for < 1K orders)"
        elif total_orders < 10000:
            default_mode_index = 1  # Scalable P-Median  
            auto_recommendation = "Scalable P-Median (recommended for 1K-10K orders)"
        else:
            default_mode_index = 2  # Async P-Median
            auto_recommendation = "Async P-Median (recommended for 10K+ orders)"
        
        st.info(f"🤖 **Auto-selected:** {auto_recommendation}")
        
        optimization_mode = st.selectbox(
            "Optimization Mode",
            options=["Fast Enhanced", "Scalable P-Median", "Async P-Median"],
            index=default_mode_index,
            help="Auto-selected based on your dataset size. Async is recommended for large datasets."
        )
        
        col1, col2 = st.columns(2)
        with col1:
            use_time_weighting = st.checkbox(
                "Time-Weighted Analysis",
                value=True,
                help="Weight recent orders more heavily"
            )
            remove_outliers = st.checkbox(
                "Remove Outliers",
                value=True,
                help="Remove spatial outliers"
            )
        with col2:
            contamination = st.slider(
                "Outlier Rate (%)",
                min_value=1,
                max_value=10,
                value=2,
                help="Percentage of data to treat as outliers",
                disabled=not remove_outliers
            ) / 100.0
            
            # Auto-select sampling size based on dataset size
            sampling_size = 10000  # Default for Fast Enhanced
            if optimization_mode in ["Scalable P-Median", "Async P-Median"]:
                if total_orders < 5000:
                    default_sampling_index = 0  # 5000
                elif total_orders < 15000:
                    default_sampling_index = 1  # 10000
                elif total_orders < 30000:
                    default_sampling_index = 2  # 20000
                else:
                    default_sampling_index = 3  # 50000
                
                sampling_size = st.selectbox(
                    "Sampling Size",
                    options=[5000, 10000, 20000, 50000],
                    index=default_sampling_index,
                    help="Auto-selected based on dataset size. Higher = more accurate but slower."
                )
        
        # Async optimization info
        if optimization_mode == "Async P-Median":
            st.success("✅ **Recommended:** Async optimization prevents timeouts and allows unlimited processing time.")
            st.info("💡 Large datasets will be processed in the background. Use the Task Monitor to track progress.")
        elif optimization_mode == "Scalable P-Median" and total_orders > 10000:
            st.warning("⚠️ **Consider Async:** For datasets over 10K orders, Async P-Median provides better reliability.")
        elif optimization_mode == "Fast Enhanced" and total_orders > 5000:
            st.warning("⚠️ **Consider upgrading:** Fast Enhanced may be slow for datasets over 5K orders.")
    
    # Run optimization
    if st.button("🚀 Run Optimization", type="primary"):
        result = None
        optimization_time = 0
        
        with st.spinner("🔄 Optimizing depot locations..."):
            start_time = time.time()
            
            if optimization_mode == "Fast Enhanced":
                # Use fast enhanced optimization for better performance
                result = api.analyze_depot_siting_fast(
                    num_depots=num_depots,
                    cost_per_km=cost_per_km,
                    depot_fixed_cost=depot_fixed_cost,
                    use_time_weighting=use_time_weighting,
                    remove_outliers=remove_outliers,
                    contamination=contamination
                )
                optimization_time = time.time() - start_time
                
            elif optimization_mode == "Scalable P-Median":
                result = api.analyze_depot_siting_scalable(
                    num_depots=num_depots,
                    cost_per_km=cost_per_km,
                    depot_fixed_cost=depot_fixed_cost,
                    use_time_weighting=use_time_weighting,
                    remove_outliers=remove_outliers,
                    contamination=contamination,
                    sampling_size=sampling_size
                )
                optimization_time = time.time() - start_time
                
            elif optimization_mode == "Async P-Median":
                # Start async optimization
                async_result = api.start_async_optimization(
                    num_depots=num_depots,
                    cost_per_km=cost_per_km,
                    depot_fixed_cost=depot_fixed_cost,
                    use_time_weighting=use_time_weighting,
                    remove_outliers=remove_outliers,
                    contamination=contamination,
                    sampling_size=sampling_size
                )
                
                if async_result and "task_id" in async_result:
                    st.success(f"🚀 Async optimization started! Task ID: {async_result['task_id']}")
                    st.info("💡 Use the 'Task Monitor' section below to track progress.")
                    
                    # Store task ID in session state
                    if "active_tasks" not in st.session_state:
                        st.session_state.active_tasks = []
                    st.session_state.active_tasks.append(async_result['task_id'])
                    
                else:
                    st.error("Failed to start async optimization")
                
                # Skip the normal result processing for async
                result = None
                optimization_time = 0
        
        if result:
            st.success(f"✅ Optimization completed in {optimization_time:.2f} seconds!")
            
            # Store result in session state for other tabs
            st.session_state['optimization_result'] = result
            
            # Display results
            st.subheader("📊 Optimization Results")
            
            # Key metrics
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                st.metric(
                    "Total Annual Cost",
                    format_cost(result.get('total_cost', 0)),
                    help="Total operational cost per year"
                )
            
            with col2:
                st.metric(
                    "Cost per Order",
                    format_cost(result.get('analysis_metrics', {}).get('cost_per_order', 0)),
                    help="Average cost per delivery order"
                )
            
            with col3:
                st.metric(
                    "Avg Delivery Distance",
                    format_distance(result.get('avg_delivery_distance', 0)),
                    help="Average distance per delivery"
                )
            
            with col4:
                utilization = result.get('analysis_metrics', {}).get('depot_utilization', 0)
                st.metric(
                    "Depot Utilization",
                    f"{utilization:.0f} orders/depot",
                    help="Average orders per depot"
                )
            
            # Depot details
            st.subheader("🏭 Depot Locations")
            depots = result.get('depots', [])
            clusters = result.get('clusters', [])
            
            depot_colors = get_depot_colors()
            
            for i, (depot, cluster) in enumerate(zip(depots, clusters)):
                color = depot_colors[i % len(depot_colors)]
                
                st.markdown(f"""
                <div class="depot-info">
                    <strong style="color: {color};">📍 Depot {depot['id'] + 1}</strong><br>
                    <strong>Location:</strong> {depot['lat']:.6f}°N, {depot['lon']:.6f}°E<br>
                    <strong>Orders Served:</strong> {cluster['order_count']} orders<br>
                    <strong>Average Distance:</strong> {format_distance(cluster['avg_distance_to_center'])}<br>
                    <strong>Coverage Efficiency:</strong> {(cluster['order_count'] / result.get('analysis_metrics', {}).get('total_orders', 1) * 100):.1f}%
                </div>
                """, unsafe_allow_html=True)
            
            # Cost breakdown chart
            st.subheader("💰 Cost Breakdown")
            metrics = result.get('analysis_metrics', {})
            
            cost_data = {
                'Cost Type': ['Delivery Costs', 'Fixed Depot Costs'],
                'Amount': [
                    metrics.get('delivery_cost', 0),
                    metrics.get('fixed_depot_cost', 0)
                ]
            }
            
            fig = px.pie(
                cost_data, 
                values='Amount', 
                names='Cost Type',
                title=f"Annual Cost Breakdown - Total: {format_cost(result.get('total_cost', 0))}"
            )
            st.plotly_chart(fig, use_container_width=True)
            
            # Add Save Scenario Section
            st.markdown("---")
            st.subheader("💾 Save Optimization Results")
            
            col1, col2 = st.columns([3, 1])
            
            with col1:
                scenario_name = st.text_input(
                    "Scenario Name",
                    value=f"Optimization {num_depots} depots - {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                    help="Give your optimization scenario a memorable name"
                )
                
                scenario_description = st.text_area(
                    "Description (Optional)",
                    placeholder="Add notes about this optimization scenario...",
                    help="Optional description to help you remember this scenario later"
                )
            
            with col2:
                st.markdown("#### 📊 Current Results")
                st.write(f"**Depots:** {num_depots}")
                st.write(f"**Cost:** {format_cost(result.get('total_cost', 0))}")
                st.write(f"**Distance:** {format_distance(result.get('avg_delivery_distance', 0))}")
                
                if st.button("💾 Save Scenario", type="primary"):
                    # Prepare analysis parameters
                    analysis_params = {
                        "num_depots": num_depots,
                        "cost_per_km": cost_per_km,
                        "depot_fixed_cost": depot_fixed_cost,
                        "max_iterations": 100,
                        "algorithm": "kmeans",
                        "time_per_km": 1.5
                    }
                    
                    with st.spinner("💾 Saving scenario to database..."):
                        try:
                            saved_scenario = api.create_and_analyze_scenario(
                                name=scenario_name,
                                description=scenario_description if scenario_description else None,
                                analysis_params=analysis_params
                            )
                            
                            if saved_scenario and "id" in saved_scenario:
                                st.success(f"✅ Scenario saved successfully!")
                                st.info(f"📋 Scenario ID: `{saved_scenario['id']}`")
                                
                                # Store the saved scenario ID for later reference
                                st.session_state['last_saved_scenario_id'] = saved_scenario['id']
                                
                                # Add to saved scenarios list in session
                                if 'saved_scenarios' not in st.session_state:
                                    st.session_state['saved_scenarios'] = []
                                st.session_state['saved_scenarios'].append({
                                    'id': saved_scenario['id'],
                                    'name': scenario_name,
                                    'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                                    'cost': result.get('total_cost', 0),
                                    'depots': num_depots
                                })
                                
                            else:
                                st.error("❌ Failed to save scenario. Please try again.")
                                
                        except Exception as e:
                            st.error(f"❌ Error saving scenario: {str(e)}")
    
    # Always show save option for session state results
    st.markdown("---")
    st.subheader("💾 Save Current Results")
    
    if 'optimization_result' in st.session_state:
        current_result = st.session_state['optimization_result']
        
        col1, col2 = st.columns([3, 1])
        
        with col1:
            save_scenario_name = st.text_input(
                "Scenario Name",
                value=f"Saved Optimization - {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                help="Give your saved optimization scenario a memorable name",
                key="save_session_scenario_name"
            )
            
            save_scenario_description = st.text_area(
                "Description (Optional)",
                placeholder="Add notes about this optimization scenario...",
                help="Optional description to help you remember this scenario later",
                key="save_session_scenario_description"
            )
        
        with col2:
            st.markdown("#### 📊 Current Results")
            st.write(f"**Depots:** {current_result.get('num_depots', 'N/A')}")
            st.write(f"**Cost:** {format_cost(current_result.get('total_cost', 0))}")
            st.write(f"**Distance:** {format_distance(current_result.get('avg_delivery_distance', 0))}")
            
            if st.button("💾 Save Current Results", type="primary", key="save_session_results"):
                # Extract analysis parameters from the current result
                analysis_params = {
                    "num_depots": current_result.get('num_depots', 2),
                    "cost_per_km": 0.5,  # Default values since they might not be in result
                    "depot_fixed_cost": 10000,
                    "max_iterations": 100,
                    "algorithm": "kmeans",
                    "time_per_km": 1.5
                }
                
                with st.spinner("💾 Saving current results to database..."):
                    try:
                        saved_scenario = api.create_and_analyze_scenario(
                            name=save_scenario_name,
                            description=save_scenario_description if save_scenario_description else None,
                            analysis_params=analysis_params
                        )
                        
                        if saved_scenario and "id" in saved_scenario:
                            st.success(f"✅ Current results saved successfully!")
                            st.info(f"📋 Scenario ID: `{saved_scenario['id']}`")
                        else:
                            st.error("❌ Failed to save current results. Please try again.")
                            
                    except Exception as e:
                        st.error(f"❌ Error saving current results: {str(e)}")
    else:
        st.info("📊 Run an optimization first to save results. Current optimization results will appear here.")

    # Saved Scenarios Section - Always visible
    st.markdown("---")
    st.subheader("📂 Saved Scenarios")
    
    # Show current loaded scenario status
    if 'loaded_scenario_result' in st.session_state:
        scenario_name = st.session_state.get('loaded_scenario_name', 'Unknown')
        st.success(f"🗺️ **Currently Loaded:** {scenario_name} (visible in Map & Analytics tabs)")
    
    # Load saved scenarios
    with st.spinner("Loading saved scenarios..."):
        try:
            saved_scenarios = api.list_scenarios(limit=50)
            
            if saved_scenarios:
                st.success(f"Found {len(saved_scenarios)} saved scenarios")
                
                # Display scenarios in a table
                scenario_data = []
                for scenario in saved_scenarios:
                    params = scenario.get('params', {})
                    scenario_data.append({
                        'Name': scenario['name'],
                        'Depots': params.get('num_depots', 'N/A'),
                        'Cost/km': f"${params.get('cost_per_km', 0):.2f}",
                        'Fixed Cost': f"${params.get('depot_fixed_cost', 0):,.0f}",
                        'Created': scenario['created_at'][:19].replace('T', ' '),
                        'ID': scenario['id']
                    })
                
                df = pd.DataFrame(scenario_data)
                
                # Display with selection
                selected_scenario = st.selectbox(
                    "Select a scenario to view details:",
                    options=range(len(saved_scenarios)),
                    format_func=lambda x: f"{saved_scenarios[x]['name']} ({saved_scenarios[x]['created_at'][:10]})",
                    help="Choose a saved scenario to view its details"
                )
                
                if selected_scenario is not None:
                    scenario = saved_scenarios[selected_scenario]
                    scenario_id = scenario['id']
                    
                    col1, col2, col3 = st.columns([2, 1, 1])
                    
                    with col1:
                        st.markdown(f"**📋 Scenario:** {scenario['name']}")
                        st.markdown(f"**🕒 Created:** {scenario['created_at'][:19].replace('T', ' ')}")
                        
                        params = scenario.get('params', {})
                        st.markdown(f"**⚙️ Parameters:**")
                        st.write(f"- Depots: {params.get('num_depots', 'N/A')}")
                        st.write(f"- Cost per km: ${params.get('cost_per_km', 0):.2f}")
                        st.write(f"- Fixed cost: ${params.get('depot_fixed_cost', 0):,}")
                    
                    with col2:
                        if st.button("🔍 View Depots", key=f"view_depots_{scenario_id}"):
                            with st.spinner("Loading depot locations..."):
                                depots = api.get_scenario_depots(scenario_id)
                                if depots:
                                    st.session_state[f'scenario_depots_{scenario_id}'] = depots
                                    expected_depots = params.get('num_depots', 'N/A')
                                    actual_depots = len(depots)
                                    
                                    if actual_depots == expected_depots:
                                        st.success(f"✅ Loaded {actual_depots} depots (as expected)")
                                    else:
                                        st.warning(f"⚠️ Loaded {actual_depots} depots (expected {expected_depots})")
                                        if actual_depots < expected_depots:
                                            st.info("💡 **Why fewer depots?** The optimization algorithm found that fewer depots provide better cost efficiency for this dataset. This is normal when:")
                                            st.markdown("""
                                            - Orders are highly clustered in fewer areas
                                            - Fixed depot costs outweigh delivery distance savings
                                            - The algorithm optimized for total cost rather than depot count
                                            """)
                                else:
                                    st.warning("No depot data found for this scenario")
                    
                    with col3:
                        if st.button("�️ Load to Map", key=f"load_map_{scenario_id}"):
                            with st.spinner("Loading scenario data for map view..."):
                                try:
                                    # Get full scenario data
                                    analysis_result = api.analyze_existing_scenario(scenario_id)
                                    if analysis_result:
                                        st.session_state['loaded_scenario_result'] = analysis_result
                                        st.session_state['loaded_scenario_name'] = scenario['name']
                                        st.success("✅ Scenario loaded to Map & Analytics tabs!")
                                        st.info("🗺️ Switch to the 'Interactive Map View' or 'Advanced Analytics' tabs to see this scenario's data.")
                                    else:
                                        st.error("Failed to load scenario data")
                                except Exception as e:
                                    st.error(f"Error loading scenario: {str(e)}")
                    
                    # Additional action buttons row
                    col1_extra, col2_extra, col3_extra = st.columns(3)
                    
                    with col1_extra:
                        if st.button("�🔄 Re-analyze", key=f"reanalyze_{scenario_id}"):
                            with st.spinner("Re-running analysis..."):
                                try:
                                    analysis_result = api.analyze_existing_scenario(scenario_id)
                                    if analysis_result:
                                        st.session_state['optimization_result'] = analysis_result
                                        st.success("✅ Analysis completed! Results updated above.")
                                        st.rerun()
                                    else:
                                        st.error("Failed to re-analyze scenario")
                                except Exception as e:
                                    st.error(f"Error re-analyzing: {str(e)}")
                    
                    with col2_extra:
                        if st.button("📊 Quick Analytics", key=f"analytics_{scenario_id}"):
                            # Get scenario results and show quick metrics
                            depot_key = f'scenario_depots_{scenario_id}'
                            if depot_key in st.session_state:
                                depots = st.session_state[depot_key]
                                st.info(f"📈 **Quick Stats:** {len(depots)} depots | Scenario: {scenario['name']}")
                            else:
                                st.info("Click 'View Depots' first to load depot data for analytics")
                    
                    # Show depot details if loaded
                    depot_key = f'scenario_depots_{scenario_id}'
                    if depot_key in st.session_state:
                        depots = st.session_state[depot_key]
                        with st.expander(f"📍 Depot Details ({len(depots)} depots)", expanded=False):
                            for i, depot in enumerate(depots):
                                col_a, col_b, col_c = st.columns([2, 2, 1])
                                with col_a:
                                    st.write(f"**{depot['label']}**")
                                with col_b:
                                    lat = depot.get('lat') or 0
                                    lon = depot.get('lon') or 0
                                    if lat == 0 and lon == 0:
                                        st.write("📍 Coordinates unavailable")
                                    else:
                                        st.write(f"📍 {lat:.4f}°, {lon:.4f}°")
                                with col_c:
                                    st.write(f"ID: {depot['id'][:8]}...")
                
            else:
                st.info("📋 No saved scenarios found. Run an optimization and save it to see scenarios here.")
                
        except Exception as e:
            st.error(f"❌ Error loading saved scenarios: {str(e)}")

with tab3:
    st.header("🗺️ Interactive Map View")
    
    # Check for loaded scenario data
    current_data_source = None
    current_result = None
    
    if 'loaded_scenario_result' in st.session_state:
        current_result = st.session_state['loaded_scenario_result']
        current_data_source = f"📋 Loaded Scenario: {st.session_state.get('loaded_scenario_name', 'Unknown')}"
    elif 'optimization_result' in st.session_state:
        current_result = st.session_state['optimization_result']
        current_data_source = "🔬 Current Optimization Result"
    
    if current_data_source:
        st.info(f"**Data Source:** {current_data_source}")
        
        # Add clear button for loaded scenarios
        if 'loaded_scenario_result' in st.session_state:
            if st.button("🗑️ Clear Loaded Scenario", help="Switch back to current optimization result"):
                del st.session_state['loaded_scenario_result']
                if 'loaded_scenario_name' in st.session_state:
                    del st.session_state['loaded_scenario_name']
                st.rerun()
    
    # Load orders for mapping
    @st.cache_data(ttl=300)
    def load_orders_for_map():
        return api.get_orders(page=1, size=1000)  # Get more orders for mapping
    
    orders_data = load_orders_for_map()
    
    if orders_data and orders_data.get('orders'):
        # Create base map
        orders = extract_order_coordinates(orders_data)
        
        if orders:
            # Calculate map center
            center_lat = sum(order['lat'] for order in orders) / len(orders)
            center_lon = sum(order['lon'] for order in orders) / len(orders)
            
            # Create folium map
            m = folium.Map(
                location=[center_lat, center_lon],
                zoom_start=12,
                control_scale=True,
                tiles='OpenStreetMap'
            )
            
            # Add order points
            for order in orders[:200]:  # Limit to 200 for performance
                folium.CircleMarker(
                    location=[order['lat'], order['lon']],
                    radius=3,
                    popup=f"Order: {order['id'][:8]}...<br>Address: {order['address']}",
                    color='blue',
                    fillColor='lightblue',
                    fillOpacity=0.7
                ).add_to(m)
            
            # Add depot locations from current result (optimization or loaded scenario)
            if current_result:
                depots = current_result.get('depots', [])
                clusters = current_result.get('clusters', [])
                depot_colors = get_depot_colors()
                
                for i, depot in enumerate(depots):
                    color = depot_colors[i % len(depot_colors)]
                    cluster = clusters[i] if i < len(clusters) else {}
                    
                    # Add scenario source to popup if it's a loaded scenario
                    source_info = ""
                    if 'loaded_scenario_result' in st.session_state:
                        source_info = f"<br><i>Source: {st.session_state.get('loaded_scenario_name', 'Loaded Scenario')}</i>"
                    
                    folium.Marker(
                        location=[depot['lat'], depot['lon']],
                        popup=f"""
                        <b>Depot {depot['id'] + 1}</b><br>
                        Orders: {cluster.get('order_count', 0)}<br>
                        Avg Distance: {format_distance(cluster.get('avg_distance_to_center', 0))}{source_info}
                        """,
                        icon=folium.Icon(color='red', icon='warehouse', prefix='fa')
                    ).add_to(m)
                    
                    # Add coverage circle
                    if cluster.get('avg_distance_to_center'):
                        folium.Circle(
                            location=[depot['lat'], depot['lon']],
                            radius=cluster['avg_distance_to_center'] * 1000,  # Convert to meters
                            color=color,
                            fillColor=color,
                            fillOpacity=0.1,
                            opacity=0.5
                        ).add_to(m)
            
            # Display map
            map_data = st_folium(m, width=None, height=500)
            
            # Map statistics
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Orders Displayed", len(orders[:200]))
            with col2:
                if current_result:
                    depots_count = len(current_result.get('depots', []))
                    st.metric("Depots Shown", depots_count)
                else:
                    st.metric("Depots Shown", 0)
            with col3:
                st.metric("Map Center", f"{center_lat:.4f}°, {center_lon:.4f}°")
    
    else:
        st.warning("No order data available for mapping")

with tab4:
    st.header("📈 Advanced Analytics")
    
    # Check for data source (same logic as map view)
    current_analytics_source = None
    current_analytics_result = None
    
    if 'loaded_scenario_result' in st.session_state:
        current_analytics_result = st.session_state['loaded_scenario_result']
        current_analytics_source = f"📋 Loaded Scenario: {st.session_state.get('loaded_scenario_name', 'Unknown')}"
    elif 'optimization_result' in st.session_state:
        current_analytics_result = st.session_state['optimization_result']
        current_analytics_source = "🔬 Current Optimization Result"
    
    if current_analytics_result:
        if current_analytics_source:
            st.info(f"**Analytics Source:** {current_analytics_source}")
            
            # Add clear button for loaded scenarios
            if 'loaded_scenario_result' in st.session_state:
                if st.button("🗑️ Clear Loaded Scenario Analytics", help="Switch back to current optimization analytics"):
                    del st.session_state['loaded_scenario_result']
                    if 'loaded_scenario_name' in st.session_state:
                        del st.session_state['loaded_scenario_name']
                    st.rerun()
        
        result = current_analytics_result
        metrics = result.get('analysis_metrics', {})
        
        # Performance metrics comparison
        st.subheader("📊 Performance Metrics")
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Depot efficiency chart
            clusters = result.get('clusters', [])
            if clusters:
                cluster_data = {
                    'Depot': [f"Depot {i+1}" for i in range(len(clusters))],
                    'Orders': [cluster['order_count'] for cluster in clusters],
                    'Avg Distance (km)': [cluster['avg_distance_to_center'] for cluster in clusters]
                }
                
                df_clusters = pd.DataFrame(cluster_data)
                
                fig = px.bar(
                    df_clusters, 
                    x='Depot', 
                    y='Orders',
                    title="Orders per Depot",
                    color='Avg Distance (km)',
                    color_continuous_scale='Viridis'
                )
                st.plotly_chart(fig, use_container_width=True)
        
        with col2:
            # Cost efficiency scatter plot
            if clusters:
                efficiency_data = []
                for i, cluster in enumerate(clusters):
                    efficiency_data.append({
                        'Depot': f"Depot {i+1}",
                        'Orders': cluster['order_count'],
                        'Avg Distance': cluster['avg_distance_to_center'],
                        'Efficiency Score': cluster['order_count'] / (cluster['avg_distance_to_center'] + 0.1)
                    })
                
                df_efficiency = pd.DataFrame(efficiency_data)
                
                fig = px.scatter(
                    df_efficiency,
                    x='Avg Distance',
                    y='Orders',
                    size='Efficiency Score',
                    color='Depot',
                    title="Depot Efficiency Analysis",
                    labels={'Avg Distance': 'Average Distance (km)', 'Orders': 'Number of Orders'}
                )
                st.plotly_chart(fig, use_container_width=True)
        
        # Detailed metrics table
        st.subheader("📋 Detailed Metrics")
        
        metrics_data = {
            'Metric': [
                'Total Distance',
                'Delivery Cost', 
                'Fixed Depot Cost',
                'Total Annual Cost',
                'Average Delivery Distance',
                'Cost per Order',
                'Depot Utilization'
            ],
            'Value': [
                f"{metrics.get('total_distance_km', 0):.2f} km",
                format_cost(metrics.get('delivery_cost', 0)),
                format_cost(metrics.get('fixed_depot_cost', 0)),
                format_cost(metrics.get('total_annual_cost', 0)),
                f"{metrics.get('avg_delivery_distance_km', 0):.2f} km",
                format_cost(metrics.get('cost_per_order', 0)),
                f"{metrics.get('depot_utilization', 0):.0f} orders/depot"
            ]
        }
        
        st.table(pd.DataFrame(metrics_data))
        
        # Export functionality
        st.subheader("📤 Export Results")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("📄 Download Optimization Report"):
                # Create report data
                report = {
                    'timestamp': datetime.now().isoformat(),
                    'configuration': {
                        'num_depots': result.get('num_depots'),
                        'cost_per_km': cost_per_km,
                        'depot_fixed_cost': depot_fixed_cost
                    },
                    'results': result
                }
                
                st.download_button(
                    label="📥 Download JSON Report",
                    data=pd.Series(report).to_json(indent=2),
                    file_name=f"depot_optimization_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
                    mime="application/json"
                )
        
        with col2:
            if st.button("📊 Export to CSV"):
                # Create CSV data
                csv_data = []
                for i, (depot, cluster) in enumerate(zip(result.get('depots', []), result.get('clusters', []))):
                    csv_data.append({
                        'depot_id': depot['id'],
                        'depot_lat': depot['lat'],
                        'depot_lon': depot['lon'],
                        'orders_served': cluster['order_count'],
                        'avg_distance_km': cluster['avg_distance_to_center'],
                        'coverage_percentage': (cluster['order_count'] / metrics.get('total_orders', 1) * 100)
                    })
                
                df_export = pd.DataFrame(csv_data)
                
                st.download_button(
                    label="📥 Download CSV",
                    data=df_export.to_csv(index=False),
                    file_name=f"depot_locations_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                    mime="text/csv"
                )
    
    else:
        st.info("💡 **No analytics data available**")
        st.markdown("""
        To view advanced analytics, either:
        - **Run an optimization** in the 'Depot Optimization' tab, or  
        - **Load a saved scenario** from the 'Saved Scenarios' tab using the '🗺️ Load to Map' button
        """)

with tab5:
    # Enhanced Vehicle Routing Tab with Automatic Recommendations
    st.header("🚛 Enhanced Vehicle Routing")
    st.write("AI-powered vehicle recommendations using operational constraints and enhanced strategy")

    # Import the enhanced strategy (ensure module path is correct for your project)
    import sys
    import os
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from app.services.enhanced_vehicle_strategy import (
        EnhancedVehicleRecommendationStrategy,
        OrderProfile,
        ServiceArea,
    )

    # Initialize strategy
    strategy = EnhancedVehicleRecommendationStrategy()

    # Get current order statistics for automatic calculation
    try:
        order_stats = api.get_order_stats()

        if order_stats and order_stats.get("total_orders", 0) > 0:
            # Get additional data for enhanced statistics
            volume_data = api.get_daily_volume_data()

            # --- Current System Data ---
            st.subheader("📊 Current System Data")
            col1, col2, col3, col4 = st.columns(4)

            total_orders = order_stats.get("total_orders", 0)
            avg_weight = order_stats.get("avg_weight_kg", 8.5)
            weight_std = order_stats.get("weight_std_dev", avg_weight * 0.4)
            avg_volume = order_stats.get("avg_volume_m3", 0.08)
            volume_std = order_stats.get("volume_std_dev", avg_volume * 0.5)
            orders_per_day = order_stats.get("orders_per_day", 150)

            with col1:
                st.metric("Total Orders", f"{total_orders:,}")
            with col2:
                st.metric("Avg Weight", f"{avg_weight:.1f} kg", delta=f"±{weight_std:.1f} kg")
            with col3:
                st.metric("Avg Volume", f"{avg_volume:.3f} m³", delta=f"±{volume_std:.3f} m³")
            with col4:
                st.metric("Orders/Day", f"{orders_per_day:.0f}")

            # --- Analysis Tabs ---
            st.subheader("📈 Order Analysis & Vehicle Planning")
            analysis_tab1, analysis_tab2, analysis_tab3 = st.tabs(
                ["📊 Volume Trends", "⚖️ Weight Distribution", "📦 Volume Distribution"]
            )

            with analysis_tab1:
                if volume_data and volume_data.get("summary"):
                    summary = volume_data["summary"]
                    daily_volumes = volume_data.get("daily_volumes", [])

                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        peak_day = summary.get("peak_day", {})
                        st.metric(
                            "Peak Day Orders",
                            f"{peak_day.get('order_count', 0):,}",
                            help=f"Peak day: {peak_day.get('date', 'N/A')}",
                        )
                    with col2:
                        slowest_day = summary.get("slowest_day", {})
                        st.metric(
                            "Min Day Orders",
                            f"{slowest_day.get('order_count', 0):,}",
                            help=f"Slowest day: {slowest_day.get('date', 'N/A')}",
                        )
                    with col3:
                        total_days = summary.get("total_days", 0)
                        st.metric("Active Days", f"{total_days}")
                    with col4:
                        if daily_volumes:
                            volumes = [day["order_count"] for day in daily_volumes]
                            avg_vol = sum(volumes) / len(volumes)
                            variance = sum((v - avg_vol) ** 2 for v in volumes) / len(volumes)
                            std_dev = variance ** 0.5
                            cv = (std_dev / avg_vol) * 100 if avg_vol > 0 else 0
                            st.metric("Volume Variability", f"{cv:.1f}%", help="Coefficient of variation")

                    # Volume trend visualization
                    if daily_volumes and len(daily_volumes) > 10:
                        st.subheader("📊 Daily Order Volume Trend")
                        df_volume = pd.DataFrame(daily_volumes)
                        df_volume["date"] = pd.to_datetime(df_volume["date"])
                        df_volume = df_volume.sort_values("date")
                        df_volume["ma_7"] = df_volume["order_count"].rolling(window=7, center=True).mean()
                        df_volume["ma_30"] = df_volume["order_count"].rolling(window=30, center=True).mean()

                        fig = px.line(
                            df_volume,
                            x="date",
                            y="order_count",
                            title="Daily Order Volume with Trend Lines",
                            labels={"date": "Date", "order_count": "Orders per Day"},
                        )
                        fig.add_scatter(x=df_volume["date"], y=df_volume["ma_7"], name="7-day MA")
                        fig.add_scatter(x=df_volume["date"], y=df_volume["ma_30"], name="30-day MA")
                        st.plotly_chart(fig, use_container_width=True)

                        # Distribution + DOW
                        col1, col2 = st.columns(2)
                        with col1:
                            fig_hist = px.histogram(
                                df_volume,
                                x="order_count",
                                nbins=30,
                                title="Distribution of Daily Order Volumes",
                                labels={"order_count": "Orders per Day", "count": "Days"},
                            )
                            st.plotly_chart(fig_hist, use_container_width=True)
                        with col2:
                            df_volume["day_of_week"] = df_volume["date"].dt.day_name()
                            df_dow = (
                                df_volume.groupby("day_of_week")["order_count"]
                                .mean()
                                .reindex(
                                    ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
                                )
                                .reset_index()
                            )
                            fig_dow = px.bar(
                                df_dow,
                                x="day_of_week",
                                y="order_count",
                                title="Average Orders by Day of Week",
                                labels={"day_of_week": "Day", "order_count": "Avg Orders"},
                            )
                            st.plotly_chart(fig_dow, use_container_width=True)

            with analysis_tab2:
                weight_dist = order_stats.get("weight_distribution", {})
                if weight_dist and weight_dist.get("bins"):
                    st.subheader("⚖️ Weight Distribution Analysis")
                    col1, col2 = st.columns(2)

                    with col1:
                        bins = weight_dist.get("bins", {})
                        percentages = weight_dist.get("percentages", {})
                        df_weight = pd.DataFrame(
                            [{"Weight Range": k, "Orders": v, "Percentage": percentages.get(k, 0)} for k, v in bins.items()]
                        )
                        fig_weight = px.bar(
                            df_weight,
                            x="Weight Range",
                            y="Orders",
                            title="Order Count by Weight Range",
                            labels={"Orders": "Orders"},
                        )
                        fig_weight.update_layout(xaxis={"tickangle": 45})
                        st.plotly_chart(fig_weight, use_container_width=True)

                    with col2:
                        percentiles = weight_dist.get("percentiles", {})
                        if percentiles:
                            st.markdown("**📊 Weight Percentiles for Vehicle Sizing**")
                            for percentile, value in percentiles.items():
                                pct_num = percentile.replace("p", "")
                                if value is not None:
                                    st.write(f"• **{pct_num}th percentile**: {value:.2f} kg")

                            p90_weight = percentiles.get("p90", 15)
                            p95_weight = percentiles.get("p95", 25)
                            st.markdown("**🚛 Vehicle Capacity Recommendations**")
                            st.write(f"• **Motorcycle** (90% coverage): Up to {p90_weight:.1f} kg")
                            st.write(f"• **Van** (95% coverage): Up to {p95_weight:.1f} kg")
                            st.write(f"• **Truck** (100% coverage): {p95_weight:.1f}+ kg")

                        total_orders_w = weight_dist.get("total_orders", 0)
                        st.metric("Orders with Weight Data", f"{total_orders_w:,}")
                else:
                    st.info("Weight distribution data not available")

            with analysis_tab3:
                volume_dist = order_stats.get("volume_distribution", {})
                if volume_dist and volume_dist.get("bins"):
                    st.subheader("📦 Volume Distribution Analysis")
                    col1, col2 = st.columns(2)

                    with col1:
                        bins = volume_dist.get("bins", {})
                        percentages = volume_dist.get("percentages", {})
                        df_volume_dist = pd.DataFrame(
                            [{"Volume Range": k, "Orders": v, "Percentage": percentages.get(k, 0)} for k, v in bins.items()]
                        )
                        fig_volume = px.bar(
                            df_volume_dist,
                            x="Volume Range",
                            y="Orders",
                            title="Order Count by Volume Range",
                            labels={"Orders": "Orders"},
                        )
                        fig_volume.update_layout(xaxis={"tickangle": 45})
                        st.plotly_chart(fig_volume, use_container_width=True)

                    with col2:
                        percentiles = volume_dist.get("percentiles", {})
                        if percentiles:
                            st.markdown("**📊 Volume Percentiles for Vehicle Sizing**")
                            for percentile, value in percentiles.items():
                                pct_num = percentile.replace("p", "")
                                if value is not None:
                                    st.write(f"• **{pct_num}th percentile**: {value:.3f} m³")

                            p90_volume = percentiles.get("p90", 0.15)
                            p95_volume = percentiles.get("p95", 0.3)
                            st.markdown("**🚛 Vehicle Volume Capacity Recommendations**")
                            st.write(f"• **Motorcycle** (90% coverage): Up to {p90_volume:.3f} m³")
                            st.write(f"• **Van** (95% coverage): Up to {p95_volume:.3f} m³")
                            st.write(f"• **Truck** (100% coverage): {p95_volume:.3f}+ m³")

                        total_orders_v = volume_dist.get("total_orders", 0)
                        st.metric("Orders with Volume Data", f"{total_orders_v:,}")
                else:
                    st.info("Volume distribution data not available")

            # --- Operational Insights ---
            st.subheader("🎯 Operational Insights")
            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**📦 Capacity Requirements**")
                total_weight_per_day = orders_per_day * avg_weight
                total_volume_per_day = orders_per_day * avg_volume
                st.write(f"• **Daily Weight Load**: {total_weight_per_day:.0f} kg")
                st.write(f"• **Daily Volume Load**: {total_volume_per_day:.1f} m³")

                if volume_data and volume_data.get("summary"):
                    peak_orders = volume_data["summary"]["peak_day"]["order_count"]
                    peak_weight = peak_orders * avg_weight
                    peak_volume = peak_orders * avg_volume
                    st.write(f"• **Peak Day Weight**: {peak_weight:.0f} kg")
                    st.write(f"• **Peak Day Volume**: {peak_volume:.1f} m³")

            with col2:
                st.markdown("**🚛 Fleet Sizing Indicators**")
                van_capacity_orders = 25
                truck_capacity_orders = 40
                min_vans_needed = max(1, int(orders_per_day / van_capacity_orders))
                min_trucks_needed = max(1, int(orders_per_day / truck_capacity_orders))
                st.write(f"• **Est. Vans Needed**: {min_vans_needed}-{min_vans_needed+2}")
                st.write(f"• **Est. Trucks Needed**: {min_trucks_needed}-{min_trucks_needed+1}")
                st.write("• **Mixed Fleet**: Recommended ✅")
                if volume_data and volume_data.get("summary"):
                    peak_orders = volume_data["summary"]["peak_day"]["order_count"]
                    peak_factor = peak_orders / orders_per_day if orders_per_day > 0 else 1
                    st.write(f"• **Peak Factor**: {peak_factor:.1f}x normal")

            # --- Service Area Configuration ---
            st.subheader("🗺️ Service Area Configuration")
            col1, col2, col3 = st.columns(3)
            with col1:
                service_area_type = st.selectbox(
                    "Primary Service Area",
                    ["urban", "suburban", "rural"],
                    index=0,
                    help="Select the primary type of delivery area",
                    key="veh_service_area_type",
                )
            with col2:
                peak_multiplier = st.slider(
                    "Peak Day Factor",
                    min_value=1.0,
                    max_value=3.0,
                    value=1.8,
                    step=0.1,
                    help="How much higher are peak days vs average",
                    key="veh_peak_multiplier",
                )
            with col3:
                planning_type = st.selectbox(
                    "Planning Strategy",
                    ["Peak Day Planning", "Average Day Planning"],
                    index=0,
                    help="Plan for peak demand or average demand",
                    key="veh_planning_strategy",
                )

            # --- Generate Enhanced Recommendations (store in session_state) ---
            if st.button("🧠 Generate Enhanced Recommendations", type="primary", key="generate_recs_btn"):
                with st.spinner("Calculating enhanced vehicle recommendations..."):
                    try:
                        weight_percentiles = order_stats.get("weight_distribution", {}).get("percentiles", {})
                        volume_percentiles = order_stats.get("volume_distribution", {}).get("percentiles", {})
                        actual_weight_std = order_stats.get("weight_std_dev", avg_weight * 0.4)
                        actual_volume_std = order_stats.get("volume_std_dev", avg_volume * 0.5)

                        order_profile = OrderProfile(
                            avg_daily_orders=orders_per_day,
                            avg_weight_kg=avg_weight,
                            avg_volume_m3=avg_volume,
                            weight_std_dev=actual_weight_std,
                            volume_std_dev=actual_volume_std,
                            peak_factor=peak_multiplier,
                            time_distribution={
                                8: 0.05,
                                9: 0.15,
                                10: 0.20,
                                11: 0.15,
                                12: 0.10,
                                13: 0.08,
                                14: 0.12,
                                15: 0.08,
                                16: 0.05,
                                17: 0.02,
                            },
                        )

                        area_configs = {
                            "urban": ServiceArea(
                                avg_distance_to_orders_km=8.0,
                                order_density_per_km2=15.0,
                                traffic_factor=0.6,
                                urban_factor=1.3,
                            ),
                            "suburban": ServiceArea(
                                avg_distance_to_orders_km=12.0,
                                order_density_per_km2=8.5,
                                traffic_factor=0.7,
                                urban_factor=1.0,
                            ),
                            "rural": ServiceArea(
                                avg_distance_to_orders_km=18.0,
                                order_density_per_km2=3.0,
                                traffic_factor=0.9,
                                urban_factor=0.7,
                            ),
                        }
                        service_area = area_configs[service_area_type]

                        recommendations = strategy.calculate_distribution_based_recommendations(
                            order_profile=order_profile,
                            service_area=service_area,
                            weight_percentiles=weight_percentiles,
                            volume_percentiles=volume_percentiles,
                            peak_day_planning=(planning_type == "Peak Day Planning"),
                        )

                        # Persist for subsequent reruns
                        st.session_state.vehicle_recs = recommendations
                        st.session_state.vehicle_recs_optimal = recommendations["optimal_fleet_mix"]
                        st.session_state.vehicle_recs_constraints = recommendations.get("constraints_considered", [])
                        st.success("✅ Enhanced recommendations generated! See results below.")

                    except Exception as e:
                        st.error(f"Error generating enhanced recommendations: {e}")
                        import traceback

                        st.code(traceback.format_exc())

            # --- Render Results & Save (outside the Generate button) ---
            if "vehicle_recs" in st.session_state:
                recommendations = st.session_state.vehicle_recs
                optimal = st.session_state.vehicle_recs_optimal
                constraints = st.session_state.vehicle_recs_constraints

                st.markdown("---")
                st.subheader("🎯 Enhanced Recommendations")

                # Planning basis
                st.info(f"**{recommendations.get('analysis_type','Enhanced Analysis')}** | **{recommendations.get('planning_horizon','Planning')}**")

                # Constraints considered
                with st.expander("🔍 Constraints Considered", expanded=False):
                    for constraint in constraints:
                        st.write(f"• {constraint}")

                # Optimal fleet mix
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Total Vehicles", optimal["total_vehicles"])
                with col2:
                    st.metric("Daily Cost", f"${optimal['total_daily_cost']:,.0f}")
                with col3:
                    st.metric("Cost per Delivery", f"${optimal['cost_per_delivery']:.2f}")
                with col4:
                    st.metric("Coverage", f"{optimal['coverage']:.1f}%")

                # Fleet breakdown
                st.subheader("🚛 Fleet Breakdown")
                vehicle_type_mapping = {
                    "motorcycle": {"name": "🏍️ Motorcycle", "icon": "🏍️"},
                    "van": {"name": "🚐 Van", "icon": "🚐"},
                    "truck": {"name": "🚛 Truck", "icon": "🚛"},
                }
                fleet_composition = optimal["fleet_composition"]
                fleet_data = []
                for vehicle_type, count in fleet_composition.items():
                    if count > 0:
                        mapping = vehicle_type_mapping.get(vehicle_type, {"name": vehicle_type.title(), "icon": "🚗"})
                        spec = strategy.vehicle_specs[vehicle_type]
                        cost = count * spec.cost_per_day
                        fleet_data.append(
                            {
                                "Vehicle Type": mapping["name"],
                                "Count": count,
                                "Daily Cost": f"${cost:,.0f}",
                                "Weight Capacity": f"{spec.weight_capacity:,.0f} kg",
                                "Volume Capacity": f"{spec.volume_capacity:.1f} m³",
                                "Max Daily Stops": spec.max_stops_per_route,
                            }
                        )
                if fleet_data:
                    fleet_df = pd.DataFrame(fleet_data)
                    st.dataframe(fleet_df, use_container_width=True)
                    if len(fleet_data) > 1:
                        fig = px.pie(fleet_df, values="Count", names="Vehicle Type", title="Fleet Composition Distribution")
                        st.plotly_chart(fig, use_container_width=True)

                # Vehicle coverage / individual analysis sections
                if "vehicle_coverage_analysis" in recommendations:
                    st.subheader("📊 Vehicle Coverage Analysis")
                    coverage_analysis = recommendations["vehicle_coverage_analysis"]
                    for vehicle_type, coverage_data in coverage_analysis.items():
                        vehicle_count = fleet_composition.get(vehicle_type, 0)
                        if vehicle_count > 0:
                            mapping = vehicle_type_mapping.get(vehicle_type, {"name": vehicle_type.title(), "icon": "🚗"})
                            with st.expander(f"{mapping['icon']} {mapping['name']} Coverage Analysis"):
                                col1, col2, col3 = st.columns(3)
                                with col1:
                                    st.metric("Vehicles in Fleet", vehicle_count)
                                    st.metric("Effective Capacity", f"{coverage_data['effective_capacity']:.0f} orders/vehicle")
                                with col2:
                                    spec = strategy.vehicle_specs[vehicle_type]
                                    daily_cost = vehicle_count * spec.cost_per_day
                                    st.metric("Daily Cost", f"${daily_cost:,.0f}")
                                    denom = max(vehicle_count * coverage_data["effective_capacity"], 1)
                                    st.metric("Cost per Delivery", f"${daily_cost/denom:.2f}")
                                with col3:
                                    st.metric("Weight Coverage", f"{coverage_data['weight_coverage_pct']:.1f}%")
                                    st.metric("Volume Coverage", f"{coverage_data['volume_coverage_pct']:.1f}%")
                                st.write(f"**Coverage Explanation:** {coverage_data['coverage_explanation']}")
                elif "individual_vehicle_analysis" in recommendations:
                    st.subheader("📊 Vehicle Analysis")
                    individual_analysis = recommendations["individual_vehicle_analysis"]
                    for vehicle_type, analysis in individual_analysis.items():
                        if analysis["vehicles_needed"] > 0:
                            mapping = vehicle_type_mapping.get(vehicle_type, {"name": vehicle_type.title(), "icon": "🚗"})
                            with st.expander(f"{mapping['icon']} {mapping['name']} Analysis"):
                                col1, col2, col3 = st.columns(3)
                                with col1:
                                    st.metric("Vehicles Needed", analysis["vehicles_needed"])
                                    st.metric("Capacity per Vehicle", f"{analysis['capacity_per_vehicle']:.0f} orders")
                                with col2:
                                    st.metric("Daily Cost", f"${analysis['daily_cost']:,.0f}")
                                    st.metric("Cost per Delivery", f"${analysis['cost_per_delivery']:.2f}")
                                with col3:
                                    eff = analysis["efficiency_metrics"]
                                    st.metric("Weight Utilization", f"{eff['weight_utilization_pct']:.1f}%")
                                    st.metric("Time Utilization", f"{eff['time_utilization_pct']:.1f}%")
                                st.write(f"**Limiting Factor:** {analysis['limiting_factor']}")

                # Key insights
                insights = recommendations.get("key_insights", [])
                if insights:
                    st.subheader("💡 Key Insights")
                    for insight in insights:
                        st.write(f"• {insight}")

                # --- Save Vehicle Recommendations (FORM) ---
                st.markdown("---")
                st.subheader("💾 Save Vehicle Recommendations")

                with st.form("save_vehicle_recs_form"):
                    # Load scenarios *during render*, not inside a button
                    try:
                        scenarios = api_client.get_scenarios()
                        scenario_options = {
                            f"{s.get('name','Scenario')} ({s.get('id','')[:8]}...)": s.get("id")
                            for s in scenarios
                            if s.get("id")
                        }
                    except Exception as e:
                        st.error(f"Error loading scenarios: {e}")
                        scenario_options = {}

                    if not scenario_options:
                        st.warning("No scenarios available. Please create a scenario in the Depot Siting page first.")
                        submitted = st.form_submit_button("💾 Save Vehicle Recommendations", disabled=True)
                    else:
                        selected_scenario_name = st.selectbox(
                            "Select Scenario to Save Vehicles",
                            options=list(scenario_options.keys()),
                            key="vehicle_recs_scenario_select",
                            help="Select a saved depot siting scenario to save vehicle recommendations",
                        )
                        submitted = st.form_submit_button("💾 Save Vehicle Recommendations")

                    if submitted and scenario_options:
                        scenario_id = scenario_options[selected_scenario_name]
                        recs_to_save = []
                        for vehicle_type, count in fleet_composition.items():
                            if count > 0:
                                spec = strategy.vehicle_specs[vehicle_type]
                                recs_to_save.append(
                                    {
                                        "vehicle_type": vehicle_type,
                                        "recommended_count": count,
                                        "capacity_weight": spec.weight_capacity,
                                        "capacity_volume": spec.volume_capacity,
                                        "reasoning": f"Recommended by enhanced strategy for {vehicle_type}",
                                        "scenario_id": scenario_id,
                                    }
                                )
                        with st.spinner("Saving vehicle recommendations..."):
                            result = api.auto_generate_vehicles(scenario_id, recs_to_save)
                            if result and result.get("created_count", 0) > 0:
                                st.success(
                                    f"Successfully saved {result['created_count']} vehicles for scenario {result['scenario_id']}"
                                )
                            else:
                                st.error("Failed to save vehicle recommendations.")

                # --- Distribution-Based Insights (recomputed from order_stats) ---
                st.subheader("📊 Distribution-Based Analysis")
                st.write("Enhanced recommendations using actual order weight and volume distributions:")

                weight_percentiles = order_stats.get("weight_distribution", {}).get("percentiles", {})
                volume_percentiles = order_stats.get("volume_distribution", {}).get("percentiles", {})

                col1, col2 = st.columns(2)
                with col1:
                    st.markdown("**🏋️ Weight Distribution Insights**")
                    if weight_percentiles:
                        p90_weight = weight_percentiles.get("p90", avg_weight + 2 * weight_std)
                        p95_weight = weight_percentiles.get("p95", avg_weight + 3 * weight_std)
                        st.write(f"• **90% of orders**: ≤ {p90_weight:.1f} kg")
                        st.write(f"• **95% of orders**: ≤ {p95_weight:.1f} kg")
                    else:
                        st.write("Weight distribution analysis not available")

                with col2:
                    st.markdown("**📦 Volume Distribution Insights**")
                    if volume_percentiles:
                        p90_volume = volume_percentiles.get("p90", avg_volume + 2 * volume_std)
                        p95_volume = volume_percentiles.get("p95", avg_volume + 3 * volume_std)
                        st.write(f"• **90% of orders**: ≤ {p90_volume:.3f} m³")
                        st.write(f"• **95% of orders**: ≤ {p95_volume:.3f} m³")
                    else:
                        st.write("Volume distribution analysis not available")

                with st.expander("🔍 How Distribution Data Enhances Recommendations", expanded=False):
                    st.markdown(
                        f"""
                        **Distribution-Based Vehicle Sizing:**
                        1. **Percentile Analysis**: Uses P90/P95 to size vehicles for optimal coverage  
                        2. **Real Constraints**: Actual data shows capacity requirements vs. theoretical averages  
                        3. **Coverage Optimization**: Balances fleet size with delivery coverage percentage  
                        4. **Cost Efficiency**: Reduces over-capacity costs via real distribution patterns

                        **Traditional vs Enhanced Approach**
                        - **Traditional**: Uses averages + rough std dev  
                        - **Enhanced**: Uses real percentile distributions from {total_orders:,} orders  
                        - **Result**: More accurate fleet sizing and cost optimization
                        """
                    )

        else:
            st.warning("⚠️ No order data available for enhanced recommendations")
            st.info("Please import order data first in the 'Data Import' tab")

            # Demo (optional)
            st.subheader("🎯 Enhanced Strategy Demo")
            demo_profile = OrderProfile(
                avg_daily_orders=150,
                avg_weight_kg=8.5,
                avg_volume_m3=0.08,
                weight_std_dev=3.4,
                volume_std_dev=0.04,
                peak_factor=1.8,
                time_distribution={8: 0.05, 9: 0.15, 10: 0.20, 11: 0.15, 12: 0.10, 13: 0.08, 14: 0.12, 15: 0.08, 16: 0.05, 17: 0.02},
            )
            demo_area = ServiceArea(
                avg_distance_to_orders_km=12.0,
                order_density_per_km2=8.5,
                traffic_factor=0.7,
                urban_factor=1.0,
            )
            demo_recommendations = strategy.calculate_enhanced_recommendations(
                order_profile=demo_profile, service_area=demo_area, peak_day_planning=True
            )
            st.json(demo_recommendations["optimal_fleet_mix"])

    except requests.exceptions.RequestException as e:
        st.error(f"API error: {e}")
        st.info("Please ensure the FastAPI backend is running on http://localhost:8001")
    except Exception as e:
        st.error(f"Unexpected error: {e}")

with tab6:
    st.header("⏱️ Async Task Monitor")
    
    # Task management controls
    col1, col2, col3 = st.columns([2, 1, 1])
    
    with col1:
        task_id_input = st.text_input(
            "Task ID",
            placeholder="Enter task ID to monitor...",
            help="Enter the task ID from an async optimization"
        )
    
    with col2:
        if st.button("📊 Check Status"):
            if task_id_input:
                try:
                    task_status = api.get_task_status(task_id_input.strip())
                    if task_status:
                        st.session_state.current_task_status = task_status
                    else:
                        st.error("Task not found")
                except Exception as e:
                    st.error(f"Error checking task: {e}")
    
    with col3:
        if st.button("🛑 Cancel Task"):
            if task_id_input:
                try:
                    cancel_result = api.cancel_task(task_id_input.strip())
                    if cancel_result:
                        st.success("✅ Task cancelled successfully")
                    else:
                        st.error("❌ Failed to cancel task")
                except requests.exceptions.HTTPError as e:
                    # Handle specific HTTP errors
                    if e.response.status_code == 400:
                        try:
                            error_detail = e.response.json().get('detail', 'Unknown error')
                            st.error(f"❌ {error_detail}")
                        except:
                            st.error("❌ Task cannot be cancelled or does not exist")
                    else:
                        st.error(f"❌ HTTP Error {e.response.status_code}: {str(e)}")
                except Exception as e:
                    st.error(f"❌ Error cancelling task: {e}")
    
    # Display current task status
    if hasattr(st.session_state, 'current_task_status'):
        task_status = st.session_state.current_task_status
        
        # Status display
        status_color = {
            "pending": "🟡",
            "running": "🔵", 
            "completed": "🟢",
            "failed": "🔴",
            "cancelled": "⚫"
        }
        
        st.subheader(f"{status_color.get(task_status['status'], '⚪')} Task Status")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Status", task_status['status'].title())
            st.metric("Progress", f"{task_status['progress']:.1%}")
        
        with col2:
            if task_status['start_time']:
                start_time = datetime.fromisoformat(task_status['start_time'].replace('Z', '+00:00'))
                st.metric("Started", start_time.strftime("%H:%M:%S"))
            
            if task_status['elapsed_time']:
                st.metric("Elapsed", f"{task_status['elapsed_time']:.1f}s")
        
        with col3:
            if task_status['estimated_completion']:
                est_completion = datetime.fromisoformat(task_status['estimated_completion'].replace('Z', '+00:00'))
                st.metric("Est. Completion", est_completion.strftime("%H:%M:%S"))
            
            if task_status.get('dataset_size'):
                st.metric("Dataset Size", f"{task_status['dataset_size']:,}")
        
        # Progress bar
        progress = task_status['progress']
        if progress > 0:
            st.progress(progress)
        
        # Error message
        if task_status['status'] == 'failed' and task_status.get('error_message'):
            st.error(f"Error: {task_status['error_message']}")
        
        # Get result if completed
        if task_status['status'] == 'completed':
            st.success("✅ Task completed successfully!")
            
            col1, col2 = st.columns(2)
            
            with col1:
                if st.button("📥 Get Results"):
                    try:
                        result = api.get_task_result(task_status['task_id'])
                        if result:
                            st.session_state.optimization_result = result
                            st.success("Results loaded! Check the Map View and Analytics tabs.")
                            st.rerun()
                        else:
                            st.error("Failed to retrieve results")
                    except Exception as e:
                        st.error(f"Error retrieving results: {e}")
            
            with col2:
                if st.button("💾 Save Task to Scenario"):
                    # Show save form
                    st.session_state['show_save_task_form'] = task_status['task_id']
                    st.rerun()
            
            # Save task form
            if hasattr(st.session_state, 'show_save_task_form') and st.session_state.show_save_task_form == task_status['task_id']:
                st.markdown("---")
                st.subheader("💾 Save Async Task Results")
                
                task_scenario_name = st.text_input(
                    "Scenario Name for Task",
                    value=f"Async Task {task_status['task_id'][:8]} - {datetime.now().strftime('%Y-%m-%d %H:%M')}",
                    key="task_scenario_name"
                )
                
                task_scenario_description = st.text_area(
                    "Description",
                    placeholder="Description for this async optimization task...",
                    key="task_scenario_description"
                )
                
                col1, col2 = st.columns(2)
                
                with col1:
                    if st.button("💾 Save Now", type="primary"):
                        # Get default parameters for the task
                        analysis_params = {
                            "num_depots": 3,  # Default values since we don't have the original params
                            "cost_per_km": 0.5,
                            "depot_fixed_cost": 10000,
                            "max_iterations": 100,
                            "algorithm": "scalable_pmedian",
                            "time_per_km": 1.5
                        }
                        
                        with st.spinner("💾 Saving async task results..."):
                            try:
                                saved_scenario = api.save_task_to_scenario(
                                    task_id=task_status['task_id'],
                                    name=task_scenario_name,
                                    description=task_scenario_description if task_scenario_description else None,
                                    analysis_params=analysis_params
                                )
                                
                                if saved_scenario:
                                    st.success(f"✅ Task results saved as scenario!")
                                    st.info(f"📋 Scenario ID: `{saved_scenario.get('scenario_id')}`")
                                    # Clear the form
                                    if 'show_save_task_form' in st.session_state:
                                        del st.session_state.show_save_task_form
                                    st.rerun()
                                else:
                                    st.error("❌ Failed to save task results")
                            except Exception as e:
                                st.error(f"❌ Error saving task: {str(e)}")
                
                with col2:
                    if st.button("❌ Cancel"):
                        if 'show_save_task_form' in st.session_state:
                            del st.session_state.show_save_task_form
                        st.rerun()
    
    # List recent tasks
    st.subheader("📋 Recent Tasks")
    
    if st.button("🔄 Refresh Task List"):
        try:
            tasks_data = api.list_tasks(limit=10)
            if tasks_data and isinstance(tasks_data, list):
                st.session_state.recent_tasks = tasks_data
            else:
                st.session_state.recent_tasks = []
        except Exception as e:
            st.error(f"Error loading tasks: {e}")
            st.session_state.recent_tasks = []
    
    # Display recent tasks
    if hasattr(st.session_state, 'recent_tasks') and st.session_state.recent_tasks:
        tasks_df = pd.DataFrame(st.session_state.recent_tasks)
        
        # Format the dataframe for display
        if not tasks_df.empty:
            display_df = tasks_df[['task_id', 'status', 'progress', 'start_time', 'num_depots']].copy()
            display_df['task_id'] = display_df['task_id'].str[:8] + "..."
            display_df['progress'] = display_df['progress'].apply(lambda x: f"{x:.1%}")
            
            if 'start_time' in display_df.columns:
                display_df['start_time'] = pd.to_datetime(display_df['start_time'], errors='coerce')
                display_df['start_time'] = display_df['start_time'].dt.strftime("%m/%d %H:%M")
            
            st.dataframe(
                display_df,
                column_config={
                    "task_id": "Task ID",
                    "status": "Status",
                    "progress": "Progress",
                    "start_time": "Started",
                    "num_depots": "Depots"
                },
                use_container_width=True
            )
    else:
        st.info("No recent tasks found. Start an async optimization to see tasks here.")
    
    # Active tasks from session
    if hasattr(st.session_state, 'active_tasks') and st.session_state.active_tasks:
        st.subheader("🔥 Your Active Tasks")
        for task_id in st.session_state.active_tasks:
            col1, col2 = st.columns([3, 1])
            with col1:
                st.code(task_id)
            with col2:
                if st.button(f"Monitor", key=f"monitor_{task_id}"):
                    st.session_state.current_task_id = task_id
                    try:
                        task_status = api.get_task_status(task_id)
                        if task_status:
                            st.session_state.current_task_status = task_status
                    except Exception as e:
                        st.error(f"Error: {e}")

with tab7:
    st.header("📁 Dataset Import & Management")
    
    # Current database status
    st.subheader("📊 Current Database Status")
    
    if st.button("🔄 Refresh Status"):
        try:
            import_status = api.get_import_status()
            st.session_state['import_status'] = import_status
        except Exception as e:
            st.error(f"Error getting import status: {e}")
    
    # Display current status
    if 'import_status' in st.session_state:
        status = st.session_state['import_status']
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            total_orders = status.get('total_orders', 0)
            st.metric("Total Orders", f"{total_orders:,}")
        
        with col2:
            has_data = status.get('has_data', False)
            status_icon = "✅" if has_data else "❌"
            st.metric("Database Status", f"{status_icon} {'Active' if has_data else 'Empty'}")
        
        with col3:
            bounds = status.get('geographic_bounds', {})
            if bounds.get('lat_min') is not None:
                # Use the properly calculated geographic area from the API
                area = bounds.get('geographic_area', 0)
                st.metric("Coverage Area", f"{area:.1f} km²")
            else:
                st.metric("Coverage Area", "N/A")
        
        with col4:
            date_range = status.get('date_range', {})
            if date_range.get('earliest') and date_range.get('latest'):
                st.metric("Data Range", "Available")
            else:
                st.metric("Data Range", "N/A")
        
        # Show sample data if available
        if status.get('sample_data'):
            with st.expander("📋 Sample Data Preview"):
                import pandas as pd
                sample_df = pd.DataFrame(status['sample_data'])
                st.dataframe(sample_df, use_container_width=True)
    
    st.markdown("---")
    
    # CSV File Upload Section
    st.subheader("📤 Import New Dataset")
    
    st.markdown("""
    **Supported Format:** CSV files with delivery order data
    
    **Required Columns:**
    - `order_id`: Unique identifier for each order
    - `lat`: Latitude coordinate (-90 to 90)
    - `lng`: Longitude coordinate (-180 to 180)
    
    **Optional Columns:** `region_id`, `city`, `courier_id`, `aoi_id`, `aoi_type`, `delivery_timestamp`, `pickup_timestamp`
    """)
    
    # File uploader
    uploaded_file = st.file_uploader(
        "Choose CSV file",
        type=['csv'],
        help="Upload a CSV file containing delivery order data"
    )
    
    col1, col2 = st.columns(2)
    
    with col1:
        clear_existing = st.checkbox(
            "Clear existing data",
            value=True,
            help="Remove all existing orders before importing new data"
        )
    
    with col2:
        batch_size = st.selectbox(
            "Batch Size",
            options=[500, 1000, 2000, 5000],
            index=1,
            help="Number of records to process per batch (larger = faster but more memory)"
        )
    
    # Validation and Import
    if uploaded_file is not None:
        # Read and display file info
        file_details = {
            "Filename": uploaded_file.name,
            "File size": f"{uploaded_file.size:,} bytes",
            "File type": uploaded_file.type
        }
        
        st.write("**File Details:**")
        for key, value in file_details.items():
            st.write(f"- **{key}:** {value}")
        
        # Read CSV content
        try:
            file_content = uploaded_file.read().decode('utf-8')
            
            # Reset file pointer for re-reading
            uploaded_file.seek(0)
            
            # Preview data
            import pandas as pd
            import io
            df_preview = pd.read_csv(io.StringIO(file_content))
            
            st.subheader("📋 Data Preview")
            st.write(f"**Rows:** {len(df_preview):,} | **Columns:** {len(df_preview.columns)}")
            st.dataframe(df_preview.head(10), use_container_width=True)
            
            # Validation section
            st.subheader("✅ Validation")
            
            if st.button("🔍 Validate CSV Structure", type="secondary"):
                with st.spinner("Validating CSV structure..."):
                    try:
                        validation_result = api.validate_csv_content(file_content)
                        st.session_state['validation_result'] = validation_result
                    except Exception as e:
                        st.error(f"Validation error: {e}")
            
            # Display validation results
            if 'validation_result' in st.session_state:
                validation = st.session_state['validation_result']
                
                if validation.get('valid'):
                    st.success("✅ CSV structure is valid!")
                    
                    # Show validation info
                    info = validation.get('info', {})
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.metric("Total Rows", f"{info.get('total_rows', 0):,}")
                    with col2:
                        st.metric("Total Columns", info.get('total_columns', 0))
                    with col3:
                        bounds = info.get('geographic_bounds', {})
                        if bounds:
                            # Use the properly calculated geographic area from the API
                            area = bounds.get('geographic_area', 0)
                            st.metric("Geographic Area", f"{area:.1f} km²")
                    
                    # Show warnings if any
                    warnings = validation.get('warnings', [])
                    if warnings:
                        st.warning("⚠️ **Warnings:**")
                        for warning in warnings:
                            st.write(f"- {warning}")
                    
                    # Import button
                    st.subheader("🚀 Import Data")
                    
                    if clear_existing:
                        st.warning("⚠️ **Warning:** This will delete all existing data!")
                    
                    if st.button("📥 Import Dataset", type="primary"):
                        with st.spinner("Importing dataset... This may take several minutes for large files."):
                            try:
                                import_result = api.import_csv_dataset(
                                    csv_content=file_content,
                                    clear_existing=clear_existing,
                                    batch_size=batch_size
                                )
                                
                                if import_result.get('success'):
                                    st.success("✅ Import completed successfully!")
                                    
                                    # Show import statistics
                                    col1, col2, col3 = st.columns(3)
                                    
                                    with col1:
                                        st.metric("Records Imported", f"{import_result.get('records_imported', 0):,}")
                                    with col2:
                                        st.metric("Records Skipped", f"{import_result.get('records_skipped', 0):,}")
                                    with col3:
                                        if clear_existing:
                                            st.metric("Records Cleared", f"{import_result.get('records_cleared', 0):,}")
                                    
                                    # Show warnings if any
                                    warnings = import_result.get('warnings', [])
                                    if warnings:
                                        st.warning("⚠️ **Import Warnings:**")
                                        for warning in warnings[:5]:  # Show max 5 warnings
                                            st.write(f"- {warning}")
                                        if len(warnings) > 5:
                                            st.write(f"... and {len(warnings) - 5} more warnings")
                                    
                                    # Clear cached data to refresh dashboard
                                    st.cache_data.clear()
                                    st.success("🔄 Dashboard data refreshed!")
                                    
                                else:
                                    st.error("❌ Import failed!")
                                    errors = import_result.get('errors', [])
                                    for error in errors:
                                        st.error(f"Error: {error}")
                                
                            except Exception as e:
                                st.error(f"Import error: {e}")
                
                else:
                    st.error("❌ CSV validation failed!")
                    errors = validation.get('errors', [])
                    for error in errors:
                        st.error(f"Error: {error}")
        
        except Exception as e:
            st.error(f"Error reading file: {e}")
    
    else:
        st.info("👆 Upload a CSV file to start the import process")
    
    st.markdown("---")
    
    # Quick Actions
    st.subheader("⚡ Quick Actions")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        if st.button("📥 Load Jilin Dataset", type="secondary"):
            st.info("Loading full Jilin dataset with 31K+ orders...")
            # This would trigger loading the Jilin dataset
            with st.spinner("Loading Jilin dataset..."):
                try:
                    # Read the Jilin CSV file
                    jilin_file_path = "data/datasets/LaDe-D processed/jilin_processed.csv"
                    
                    st.warning("⚠️ Feature not yet implemented. Use file upload instead.")
                    st.info("💡 Navigate to the file upload section above and select the jilin_processed.csv file.")
                    
                except Exception as e:
                    st.error(f"Error loading Jilin dataset: {e}")
    
    with col2:
        if st.button("🗑️ Clear All Data", type="secondary"):
            if st.session_state.get('confirm_clear_data', False):
                try:
                    with st.spinner("Clearing all data..."):
                        result = api.clear_all_data(confirm=True)
                        if result.get('success'):
                            st.success(f"✅ Cleared {result.get('records_cleared', 0):,} records")
                            st.cache_data.clear()
                            st.session_state['confirm_clear_data'] = False
                        else:
                            st.error(f"Failed to clear data: {result.get('error')}")
                except Exception as e:
                    st.error(f"Error clearing data: {e}")
            else:
                st.session_state['confirm_clear_data'] = True
                st.warning("⚠️ Click again to confirm data deletion")
    
    with col3:
        if st.button("📊 Refresh All Cache", type="secondary"):
            st.cache_data.clear()
            st.success("✅ Cache cleared! Dashboard will refresh with latest data.")
            st.rerun()

with tab8:
    """🚀 Async Dataset Import Tab"""
    st.header("🚀 Async Dataset Import")
    st.markdown("Import large CSV datasets with background processing and real-time progress tracking.")
    
    # Check API connection
    try:
        import requests
        response = requests.get(f"{api.base_url}/api/v1/async/database-status", timeout=5)
        if response.status_code == 200:
            st.success("✅ Async API Connected")
        else:
            st.error("❌ Async API Connection Failed")
            st.stop()
    except Exception as e:
        st.error(f"❌ Cannot connect to async API: {e}")
        st.stop()
    
    # Create two columns
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("📁 Upload Dataset")
        
        # File upload
        uploaded_file = st.file_uploader(
            "Choose a CSV file for async processing",
            type=['csv'],
            help="Upload processed delivery data with lat/lng coordinates",
            key="async_file_upload"
        )
        
        # Import options
        with st.expander("🛠️ Import Options"):
            clear_existing = st.checkbox(
                "Clear existing data before import",
                value=True,
                help="Remove all existing orders before importing new data",
                key="async_clear_existing"
            )
            
            batch_size = st.slider(
                "Batch size",
                min_value=100,
                max_value=2000,
                value=500,
                step=100,
                help="Number of records to process per batch",
                key="async_batch_size"
            )
    
    with col2:
        st.subheader("📊 Database Status")
        
        # Get database status
        if st.button("🔄 Refresh Status", key="async_refresh_status"):
            with st.spinner("Getting database status..."):
                try:
                    response = requests.get(f"{api.base_url}/api/v1/async/database-status")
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
            else:
                st.success("✅ All required columns present")
                
                # Reset file pointer for upload
                uploaded_file.seek(0)
                
                # Import button
                st.subheader("🚀 Start Import")
                
                if st.button("🎯 Start Async Import", type="primary", key="start_async_import"):
                    with st.spinner("Starting import job..."):
                        try:
                            # Start async import
                            files = {"file": uploaded_file}
                            data = {
                                "clear_existing": clear_existing,
                                "batch_size": batch_size
                            }
                            
                            response = requests.post(
                                f"{api.base_url}/api/v1/async/import-csv-async",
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
            
        except Exception as e:
            st.error(f"❌ Error reading file: {e}")
    
    # Show active jobs
    if "import_jobs" in st.session_state and st.session_state.import_jobs:
        st.subheader("📊 Active Import Jobs")
        
        # Auto-refresh toggle
        auto_refresh = st.checkbox("🔄 Auto-refresh (5s)", value=True, key="async_auto_refresh")
        
        jobs_to_remove = []
        
        for i, job in enumerate(st.session_state.import_jobs):
            job_id = job["job_id"]
            
            # Create container for this job
            with st.container():
                st.write(f"**Job:** `{job_id[:8]}...` | **File:** {job['filename']}")
                
                try:
                    # Get job status
                    response = requests.get(f"{api.base_url}/api/v1/async/import-status/{job_id}")
                    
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
        
        # Auto-refresh logic
        if auto_refresh:
            # Check if any jobs are still running
            running_jobs = []
            for job in st.session_state.import_jobs:
                try:
                    response = requests.get(f"{api.base_url}/api/v1/async/import-status/{job['job_id']}")
                    if response.status_code == 200:
                        status = response.json()
                        if status.get("status") == "running":
                            running_jobs.append(job)
                except:
                    pass
            
            if running_jobs:
                time.sleep(5)
                st.rerun()
    
    # Job management
    if "import_jobs" in st.session_state and st.session_state.import_jobs:
        st.subheader("🧹 Job Management")
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("🗑️ Clear Completed Jobs", key="clear_completed_jobs"):
                try:
                    response = requests.delete(f"{api.base_url}/api/v1/async/clear-jobs")
                    if response.status_code == 200:
                        result = response.json()
                        st.success(f"✅ {result['message']}")
                    else:
                        st.error("❌ Failed to clear jobs")
                except Exception as e:
                    st.error(f"❌ Error: {e}")
        
        with col2:
            if st.button("🔄 Clear Local Jobs", key="clear_local_jobs"):
                st.session_state.import_jobs = []
                st.success("✅ Local job list cleared")
                st.rerun()


with tab9:
    st.header("🚚 Vehicles & Routing")

    # Create a single API client instance and dashboard
    vrp_api_client = get_routing_api_client()
    from dashboard.components.vehicle_routing import VehicleRoutingDashboard
    vrp_dashboard = VehicleRoutingDashboard(vrp_api_client)

    # Three inner tabs for the section
    t1, t2, t3 = st.tabs(["Vehicle Management", "Route Optimization", "Optimization Results"])

    with t1:
        try:
            vrp_dashboard.show_vehicles()
        except requests.exceptions.RequestException as e:
            st.error(f"API error: {e}")
        except Exception as e:
            st.error(f"Unexpected error: {e}")

    with t2:
        try:
            vrp_dashboard.show_route_optimization()
        except requests.exceptions.RequestException as e:
            st.error(f"API error: {e}")
        except Exception as e:
            st.error(f"Unexpected error: {e}")

    with t3:
        try:
            vrp_dashboard.show_optimization_results()
        except requests.exceptions.RequestException as e:
            st.error(f"API error: {e}")
        except Exception as e:
            st.error(f"Unexpected error: {e}")
# Footer
st.markdown("---")
st.markdown("""
<div style='text-align: center; color: #666;'>
    <p>🚚 Delivery Optimization Dashboard | Built with Streamlit & FastAPI</p>
    <p>Real-time AI-powered logistics optimization</p>
</div>
""", unsafe_allow_html=True)
