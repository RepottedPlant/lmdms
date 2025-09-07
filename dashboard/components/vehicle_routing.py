"""
Vehicle Routing Dashboard Components
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional
import requests
import sys
import os
from typing_extensions import override
import time
import pydeck as pdk

# Add parent directory to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from utils.api_client import APIClient, get_routing_api_client


class VehicleRoutingDashboard:
    """Vehicle routing dashboard component"""
    
    def __init__(self, api_client: APIClient):
        self.api_client = api_client
    
    def show_vehicles(self):
        """Show vehicles management"""
        st.header("🚚 Vehicle Management")
        
        try:
            # Use the new unified vehicle-drivers endpoint
            vehicles = self.api_client.get_vehicle_drivers()
            
            if vehicles:
                # Convert to DataFrame
                df = pd.DataFrame(vehicles)
                
                # Summary metrics
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Total Vehicles", len(df))
                with col2:
                    active_vehicles = len(df[df['is_active'] == True]) if 'is_active' in df.columns else len(df)
                    st.metric("Active Vehicles", active_vehicles)
                with col3:
                    total_capacity = df['capacity_weight'].sum() if 'capacity_weight' in df.columns else 0
                    st.metric("Total Capacity (kg)", f"{total_capacity:,.0f}")
                with col4:
                    avg_capacity = df['capacity_weight'].mean() if 'capacity_weight' in df.columns else 0
                    st.metric("Avg Capacity (kg)", f"{avg_capacity:,.0f}")
                
                # Vehicles table
                st.subheader("Vehicle Fleet")
                
                # Format display columns
                display_df = df.copy()
                display_df['Status'] = display_df['is_active'].apply(
                    lambda x: "🟢 Active" if x else "🔴 Inactive"
                )
                display_df['Capacity (kg)'] = display_df['capacity_weight'].apply(
                    lambda x: f"{x:,.0f}"
                )
                if 'capacity_volume' in display_df.columns:
                    display_df['Volume (m³)'] = display_df['capacity_volume'].apply(
                        lambda x: f"{x:.1f}" if pd.notna(x) else "N/A"
                    )
                
                # Display enhanced table with driver info
                preferred = [
                    'vehicle_name','vehicle_type','license_plate',
                    'driver_name','driver_phone','Capacity (kg)',
                    'Volume (m³)','Status'
                ]
                columns_to_show = [c for c in preferred if c in display_df.columns]

                st.dataframe(display_df[columns_to_show], use_container_width=True)
                
                # Vehicle type distribution
                st.subheader("Fleet Composition")
                col1, col2 = st.columns(2)
                
                with col1:
                    # Vehicle type pie chart
                    type_counts = df['vehicle_type'].value_counts()
                    fig_pie = px.pie(
                        values=type_counts.values,
                        names=type_counts.index,
                        title="Vehicle Types Distribution"
                    )
                    st.plotly_chart(fig_pie, use_container_width=True)
                
                with col2:
                    # Capacity by type
                    capacity_by_type = df.groupby('vehicle_type')['capacity_weight'].sum().reset_index()
                    fig_bar = px.bar(
                        capacity_by_type,
                        x='vehicle_type',
                        y='capacity_weight',
                        title="Total Capacity by Vehicle Type",
                        labels={'capacity_weight': 'Total Capacity (kg)', 'vehicle_type': 'Vehicle Type'}
                    )
                    st.plotly_chart(fig_bar, use_container_width=True)
                
                # Fleet summary from API
                try:
                    fleet_summary = self.api_client.get_vehicle_types_summary()
                    if fleet_summary:
                        st.subheader("Fleet Summary")
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.metric("Total Fleet Size", fleet_summary.get('total_vehicle_drivers', 0))
                        with col2:
                            total_weight_capacity = sum(item.get('total_weight_capacity', 0) for item in fleet_summary.get('by_type', []))
                            st.metric("Total Weight Capacity", f"{total_weight_capacity:,.0f} kg")
                        with col3:
                            total_volume_capacity = sum(item.get('total_volume_capacity', 0) for item in fleet_summary.get('by_type', []))
                            st.metric("Total Volume Capacity", f"{total_volume_capacity:.1f} m³")
                        
                        # Detailed breakdown by type
                        if 'by_type' in fleet_summary:
                            st.subheader("Capacity Breakdown by Type")
                            breakdown_df = pd.DataFrame(fleet_summary['by_type'])
                            st.dataframe(breakdown_df, use_container_width=True)
                except Exception as e:
                    st.info("Fleet summary data not available")
                
            else:
                st.warning("No vehicles found in the system")
                
        except Exception as e:
            st.error(f"Error loading vehicles: {e}")
    
    def show_daily_orders(self):
        """Show daily orders analysis"""
        st.header("📦 Daily Orders Analysis")
        
        # Date and city selection
        col1, col2 = st.columns(2)
        with col1:
            selected_date = st.date_input(
                "Select Date",
                value=date.today(),
                max_value=date.today()
            )
        with col2:
            city_id = st.selectbox(
                "Select City",
                options=[1, 2, 3, 4, 5],  # You might want to get this from API
                format_func=lambda x: f"City {x}"
            )
        
        if st.button("Load Orders", type="primary"):
            try:
                # Get daily orders
                orders_data = self.api_client.get_daily_orders(city_id, selected_date.isoformat())
                
                if orders_data and orders_data['total_orders'] > 0:
                    # Summary metrics
                    col1, col2, col3, col4 = st.columns(4)
                    with col1:
                        st.metric("Total Orders", orders_data['total_orders'])
                    with col2:
                        st.metric("Total Weight (kg)", f"{orders_data['total_weight']:,.1f}")
                    with col3:
                        st.metric("Total Volume (m³)", f"{orders_data['total_volume']:,.1f}")
                    with col4:
                        avg_weight = orders_data['total_weight'] / orders_data['total_orders']
                        st.metric("Avg Weight (kg)", f"{avg_weight:.1f}")
                    
                    # Orders map
                    if orders_data['orders']:
                        orders_df = pd.DataFrame(orders_data['orders'])
                        
                        st.subheader("Order Locations")
                        st.map(orders_df[['lat', 'lon']], use_container_width=True)
                        
                        # Time distribution
                        if 'ts' in orders_df.columns:
                            orders_df['hour'] = pd.to_datetime(orders_df['ts']).dt.hour
                            
                            st.subheader("Order Time Distribution")
                            hourly_counts = orders_df['hour'].value_counts().sort_index()
                            
                            fig = px.bar(
                                x=hourly_counts.index,
                                y=hourly_counts.values,
                                title="Orders by Hour of Day",
                                labels={'x': 'Hour', 'y': 'Number of Orders'}
                            )
                            st.plotly_chart(fig, use_container_width=True)
                        
                        # Weight distribution
                        if 'weight' in orders_df.columns:
                            weight_data = orders_df['weight'].dropna()
                            if not weight_data.empty:
                                st.subheader("Weight Distribution")
                                fig = px.histogram(
                                    weight_data,
                                    title="Distribution of Order Weights",
                                    labels={'value': 'Weight (kg)', 'count': 'Number of Orders'}
                                )
                                st.plotly_chart(fig, use_container_width=True)
                    
                else:
                    st.info(f"No orders found for {selected_date} in City {city_id}")
                    
            except Exception as e:
                st.error(f"Error loading orders: {e}")
    
    def show_route_optimization(self):
        """Show route optimization interface using vehicles assigned to a scenario"""
        st.header("🗺️ Route Optimization")

        # Load available scenarios
        scenarios = []
        selected_scenario_id = None

        try:
            scenarios = self.api_client.get_scenarios()
            scenario_options = {
                f"{scenario['name']} ({scenario['id'][:8]}...)": scenario['id']
                for scenario in scenarios
            }
        except Exception as e:
            st.error(f"Error loading scenarios: {e}")
            scenario_options = {}

        if not scenario_options:
            st.warning("No scenarios available. Please create a scenario in the Depot Siting page first.")
            return

        # Scenario Selection
        st.subheader("📍 Scenario Selection")
        selected_scenario_name = st.selectbox(
            "Choose Depot Scenario",
            options=list(scenario_options.keys()),
            help="Select a saved depot siting scenario for optimization"
        )

        assigned_vehicles = []
        if selected_scenario_name:
            selected_scenario_id = scenario_options[selected_scenario_name]

            # Scenario details
            with st.expander("📋 Scenario Details", expanded=True):
                try:
                    scenario_details = next((s for s in scenarios if s['id'] == selected_scenario_id), None)
                    if scenario_details:
                        col1, col2, col3 = st.columns(3)
                        with col1:
                            st.metric("Scenario Name", scenario_details.get('name', 'N/A'))
                        with col2:
                            st.metric("Created", scenario_details.get('created_at', 'N/A')[:10])
                        with col3:
                            depot_count = len(scenario_details.get('depots', []))
                            st.metric("Depots", depot_count)

                    # Depots map/table
                    depots = self.api_client.get_depots_for_scenario(str(selected_scenario_id))
                    if depots:
                        st.write("**Depot Locations:**")
                        depot_data = []
                        for depot in depots:
                            if isinstance(depot, dict):
                                depot_data.append({
                                    'lat': depot.get('lat', 0),
                                    'lon': depot.get('lon', 0),
                                    'label': depot.get('label', 'Depot'),
                                    'capacity': depot.get('capacity', 'N/A')
                                })
                        if depot_data:
                            depot_df = pd.DataFrame(depot_data)
                            st.map(depot_df[['lat', 'lon']], use_container_width=True)
                            display_df = depot_df[['label', 'capacity', 'lat', 'lon']].copy()
                            display_df.columns = ['Label', 'Capacity', 'Latitude', 'Longitude']
                            st.dataframe(display_df, use_container_width=True)
                    else:
                        st.warning("⚠️ No depots found for this scenario. Please run depot analysis first in the Depot Siting page.")

                except Exception as e:
                    st.error(f"Error loading scenario details: {e}")

            # 🚛 Vehicles assigned to this scenario (active only)
            st.subheader("🚛 Vehicles Assigned to Scenario")
            try:
                # Preferred: new API signature
                try:
                    assigned_vehicles = self.api_client.get_vehicle_drivers(
                        scenario_id=str(selected_scenario_id),
                        active_only=True,
                        limit=500,
                    )
                except TypeError:
                    # Fallback for older clients: fetch all, then filter
                    all_vehicles = self.api_client.get_vehicle_drivers()
                    assigned_vehicles = [
                        v for v in (all_vehicles or [])
                        if isinstance(v, dict) and str(v.get("scenario_id", "")) == str(selected_scenario_id) and v.get("is_active", True)
                    ]

                if assigned_vehicles:
                    vdf = pd.DataFrame(assigned_vehicles)
                    total = len(vdf)
                    active = int(vdf['is_active'].sum()) if 'is_active' in vdf.columns else total
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Vehicles Available", active)
                    with col2:
                        if 'vehicle_type' in vdf.columns:
                            type_counts = vdf['vehicle_type'].str.lower().value_counts()
                            st.metric("Vehicle Types", ", ".join(f"{k}:{v}" for k, v in type_counts.items()))
                    with col3:
                        cap = float(vdf.get('capacity_weight', pd.Series(dtype=float)).sum()) if 'capacity_weight' in vdf.columns else 0
                        st.metric("Total Weight Capacity", f"{cap:,.0f} kg")

                    # Compact composition table
                    if 'vehicle_type' in vdf.columns:
                        comp = vdf['vehicle_type'].str.lower().value_counts().rename_axis('vehicle_type').reset_index(name='count')
                        st.dataframe(comp, use_container_width=True)

                else:
                    st.warning("No active vehicles assigned to this scenario.")

            except Exception as e:
                st.error(f"Error loading vehicles for scenario: {e}")

        # ⚙️ Optimization Parameters (uses assigned vehicles by default)
        with st.form("optimization_form"):
            st.subheader("⚙️ Optimization Parameters")

            col1, col2 = st.columns(2)
            with col1:
                city_id = st.selectbox(
                    "City",
                    options=[1, 2, 3, 4, 5],
                    format_func=lambda x: f"City {x}"
                )
                opt_date = st.date_input(
                    "Optimization Date",
                    value=date(2023, 9, 15),
                    min_value=date(2023, 1, 1),
                    max_value=date(2023, 12, 31),
                    help="Date must be from 2023 when order data is available. September 2023 recommended."
                )

            with col2:
                service_time = st.number_input(
                    "Service Time (seconds)",
                    min_value=60, max_value=1800, value=300, step=60
                )
                vehicle_selection = st.selectbox(
                    "Vehicle Selection",
                    options=["All Assigned", "Custom"],
                    help="Use vehicles assigned to this scenario, or pick specific ones"
                )

            # Advanced options
            with st.expander("🔧 Advanced Options"):
                max_distance = st.number_input(
                    "Max Route Distance (km)",
                    min_value=1.0, value=100.0,
                    help="Maximum distance per route"
                )
                max_duration = st.number_input(
                    "Max Route Duration (hours)",
                    min_value=1.0, value=8.0,
                    help="Maximum duration per route"
                )

            # Custom selection UI (if chosen)
            custom_vehicle_driver_ids = None
            if vehicle_selection == "Custom" and assigned_vehicles:
                vdf = pd.DataFrame(assigned_vehicles)
                id_label = [
                    (v.get("id"), f"{v.get('vehicle_name') or v.get('license_plate') or v.get('id')[:8]} • {v.get('vehicle_type','')}")
                    for v in assigned_vehicles if isinstance(v, dict)
                ]
                labels = {vid: label for vid, label in id_label if vid}
                picked = st.multiselect(
                    "Pick vehicles",
                    options=[vid for vid, _ in id_label if vid],
                    format_func=lambda vid: labels.get(vid, str(vid)),
                )
                if picked:
                    custom_vehicle_driver_ids = picked

            submitted = st.form_submit_button("🚀 Run Optimization", type="primary")

            if submitted and selected_scenario_name:
                try:
                    # Determine vehicle IDs based on selection
                    if vehicle_selection == "Custom" and custom_vehicle_driver_ids:
                        vehicle_driver_ids = custom_vehicle_driver_ids
                        st.info(f"🚛 Using {len(vehicle_driver_ids)} custom-selected vehicles")
                    else:
                        # Default to all assigned active vehicles
                        vehicle_driver_ids = [
                            v["id"] for v in assigned_vehicles
                            if isinstance(v, dict) and v.get("is_active", True) and v.get("id")
                        ]
                        st.info(f"🚛 Using {len(vehicle_driver_ids)} assigned active vehicles")

                    # Build request and run
                    st.info("⏳ Starting route optimization... This may take a moment.")
                    with st.expander("ℹ️ Optimization Process", expanded=False):
                        st.write("**Steps being performed:**")
                        st.write("1. 🔍 Loading orders for the selected date and city")
                        st.write("2. 🚛 Using vehicles assigned to the scenario")
                        st.write("3. 📍 Getting depot coordinates from scenario")
                        st.write("4. 🧮 Running VRP optimization")
                        st.write("5. 📊 Calculating KPIs and saving results")

                    with st.spinner("Starting optimization job..."):
                        kickoff = self.api_client.optimize_routes(
                            scenario_id=str(selected_scenario_id),
                            city_id=city_id,
                            date=opt_date.isoformat(),
                            vehicle_driver_ids=vehicle_driver_ids if vehicle_driver_ids else None,
                            service_time=service_time,
                            max_distance=max_distance * 1000 if max_distance and max_distance > 0 else None,
                            max_duration=max_duration * 3600 if max_duration and max_duration > 0 else None,
                        )

                    job_id = (kickoff or {}).get("job_id")
                    if not job_id:
                        st.error("Failed to start optimization (no job_id returned).")
                        st.stop()

                    st.info(f"🧰 Job started: **{job_id}**")
                    progress = st.progress(0)
                    status_area = st.empty()

                    # You can make this configurable if you want
                    max_wait_seconds = 180
                    poll_interval = 1.5

                    start = time.time()
                    result = None
                    last_status = None

                    while time.time() - start < max_wait_seconds:
                        status_payload = self.api_client.get_routing_job_status(job_id)
                        if not status_payload:
                            status_area.warning("No status payload returned; retrying...")
                            time.sleep(poll_interval)
                            continue

                        # normalize status/state -> UPPER
                        status = (status_payload.get("status") or status_payload.get("state") or "PENDING").upper()
                        success = {"COMPLETED", "SUCCEEDED", "SUCCESS", "DONE"}
                        failure = {"FAILED", "ERROR", "CANCELLED", "CANCELED", "TIMED_OUT"}

                        if status != last_status:
                            status_area.info(f"Current status: **{status}**")
                            last_status = status

                        if status in success:
                            # accept multiple payload shapes: result/solution/data or top-level
                            result = (
                                status_payload.get("result")
                                or status_payload.get("solution")
                                or status_payload.get("data")
                                or (
                                    {k: status_payload[k] for k in ("routes","unassigned_orders","total_cost","total_distance","total_time")
                                    if k in status_payload}
                                )
                                or {}
                            )
                            break

                        if status in failure:
                            err = status_payload.get("error") or status_payload.get("error_message") or status_payload.get("detail") or "Unknown error"
                            st.error(f"❌ Optimization failed: {err}")
                            st.stop()

                    if result is None:
                        st.error("API timeout: job did not complete in time.")
                        st.stop()
                    if result:
                        raw = result
                        kpis = raw.get("kpis") or raw.get("metrics") or {}
                        if not kpis:
                            kpis = {
                                "total_cost": raw.get("total_cost", 0),
                                "total_distance_km": raw.get("total_distance") or raw.get("total_distance_km") or 0,
                                "total_duration_hours": raw.get("total_time") or raw.get("total_time_hours") or 0,
                                "total_routes": len(raw.get("routes") or []),
                                "unassigned_orders": len(raw.get("unassigned_orders") or []),
                                "solver": raw.get("solver", "vrp"),
                            }
                        st.success("✅ Optimization completed successfully!")

                        col1, col2, col3, col4 = st.columns(4)
                        with col1:
                            st.metric("Total Distance", f"{kpis.get('total_distance_km', 0):.1f} km")
                        with col2:
                            st.metric("Total Duration", f"{kpis.get('total_duration_hours', 0):.1f} hours")
                        with col3:
                            st.metric("Total Routes", kpis.get('total_routes', 0))
                        with col4:
                            utilization = (kpis.get('utilization_rate', 0) or 0) * 100
                            st.metric("Utilization Rate", f"{utilization:.1f}%")
                        

                        # Details
                        if kpis:
                            st.subheader("📊 Detailed Optimization Metrics")
                            col1, col2 = st.columns(2)
                            with col1:
                                st.metric("Solver Used", kpis.get('solver', 'Unknown'))
                                st.metric("Total Cost", f"${kpis.get('total_cost', 0):.2f}")
                                st.metric("Average Route Distance", f"{kpis.get('average_route_distance', 0):.1f} km")
                            with col2:
                                st.metric("Unassigned Orders", kpis.get('unassigned_orders', 0))
                                st.metric("Runtime", f"{result.get('runtime_ms', 0):.0f} ms")
                                if result.get('optimality_gap') is not None:
                                    st.metric("Optimality Gap", f"{result['optimality_gap']:.2%}")

                            with st.expander("🔍 Full KPI Details"):
                                kpi_data = []
                                for key, value in kpis.items():
                                    if isinstance(value, (int, float)):
                                        if key.endswith('_rate'):
                                            display = f"{value:.2%}" if value <= 1 else f"{value:.2f}"
                                        elif key.endswith('_km'):
                                            display = f"{value:.2f} km"
                                        elif key.endswith('_hours'):
                                            display = f"{value:.2f} hours"
                                        elif key.startswith('total_cost'):
                                            display = f"${value:.2f}"
                                        else:
                                            display = f"{value:,.2f}" if isinstance(value, float) else f"{value:,}"
                                    else:
                                        display = str(value)
                                    kpi_data.append({'Metric': key.replace('_', ' ').title(), 'Value': display})
                                if kpi_data:
                                    st.dataframe(pd.DataFrame(kpi_data), use_container_width=True)

                        # 🗺️ Route Visualization (pydeck polylines)
                        st.subheader("🗺️ Route Visualization")

                        import json, re

                        def _parse_geometry(geom: str) -> list[list[float]]:
                            """
                            Accepts GeoJSON LineString or WKT LINESTRING and returns [[lon, lat], ...].
                            Returns [] if not parseable.
                            """
                            if not geom or not isinstance(geom, str):
                                return []
                            # GeoJSON
                            if geom.strip().startswith("{"):
                                try:
                                    gj = json.loads(geom)
                                    if gj.get("type") == "LineString":
                                        return [[float(lon), float(lat)] for lon, lat in gj.get("coordinates", [])]
                                    if gj.get("type") == "Feature" and (gj.get("geometry") or {}).get("type") == "LineString":
                                        return [[float(lon), float(lat)] for lon, lat in gj["geometry"].get("coordinates", [])]
                                except Exception:
                                    return []
                            # WKT
                            m = re.match(r"\s*LINESTRING\s*\((.+)\)\s*", geom, flags=re.I)
                            if m:
                                coords = []
                                for pair in m.group(1).split(","):
                                    parts = pair.strip().split()
                                    if len(parts) >= 2:
                                        try:
                                            lon, lat = float(parts[0]), float(parts[1])
                                            coords.append([lon, lat])
                                        except Exception:
                                            pass
                                return coords
                            return []

                        def _avg(nums, default=0.0):
                            vals = [float(n) for n in nums if isinstance(n, (int, float))]
                            return sum(vals)/len(vals) if vals else default

                        if selected_scenario_id:
                            try:
                                routes = self.api_client.get_routes_for_scenario(str(selected_scenario_id)) or []
                                depots = self.api_client.get_depots_for_scenario(str(selected_scenario_id)) or []
                            except Exception as e:
                                routes, depots = [], []
                                st.info(f"Route visualization not available: {e}")

                            # depots -> scatter points + id->(lat, lon) lookup
                            depot_lookup: dict[str, tuple[float, float]] = {}
                            depot_rows = []
                            for d in depots:
                                lat, lon = d.get("lat"), d.get("lon")
                                if lat is None or lon is None:
                                    continue
                                depot_lookup[str(d.get("id") or "")] = (float(lat), float(lon))
                                depot_rows.append({"label": f"🏭 {d.get('label','Depot')}", "position": [float(lon), float(lat)]})

                            # build path rows (polylines) + stop points
                            path_rows = []   # [{name, path:[[lon,lat],...], color:[r,g,b]}]
                            stop_rows = []   # [{route, label, position:[lon,lat]}]

                            palette = [
                                [230, 25, 75], [60, 180, 75], [255, 225, 25], [0, 130, 200], [245, 130, 48],
                                [145, 30, 180], [70, 240, 240], [240, 50, 230], [210, 245, 60], [250, 190, 190]
                            ]

                            for i, route in enumerate(routes[:10]):  # limit to first 10 for clarity
                                name = f"Route {i+1}"
                                color = palette[i % len(palette)]

                                # Prefer a backend-supplied geometry if present
                                raw_geom = None
                                kpis = route.get("kpis") or route.get("metrics") or {}
                                for key in ("geometry", "geom", "line", "route_geometry"):
                                    if key in route:
                                        raw_geom = route.get(key); break
                                    if key in kpis:
                                        raw_geom = kpis.get(key); break
                                coords = _parse_geometry(raw_geom) if raw_geom else []

                                # Otherwise construct: depot -> ordered stops -> depot
                                if not coords:
                                    ordered = sorted(route.get("stops") or [], key=lambda s: s.get("seq", 0))
                                    pts = []
                                    dep_id = route.get("depot_id")
                                    if dep_id and str(dep_id) in depot_lookup:
                                        dlat, dlon = depot_lookup[str(dep_id)]
                                        pts.append([float(dlon), float(dlat)])

                                    for s in ordered:
                                        o = s.get("order") or {}
                                        lat, lon = o.get("lat"), o.get("lon")
                                        if lat is None or lon is None:
                                            continue
                                        stop_rows.append({
                                            "route": name,
                                            "label": f"📦 Stop {s.get('seq','?')}",
                                            "position": [float(lon), float(lat)],
                                        })
                                        pts.append([float(lon), float(lat)])

                                    if dep_id and str(dep_id) in depot_lookup and pts:
                                        dlat, dlon = depot_lookup[str(dep_id)]
                                        pts.append([float(dlon), float(dlat)])

                                    coords = pts

                                if len(coords) >= 2:
                                    path_rows.append({"name": name, "path": coords, "color": color})

                            if not path_rows and not depot_rows and not stop_rows:
                                st.info("No route visualization data available")
                            else:
                                # center view
                                lats, lons = [], []
                                for row in path_rows:
                                    for lon, lat in row["path"]:
                                        lats.append(lat); lons.append(lon)
                                for p in depot_rows:
                                    lon, lat = p["position"]; lats.append(lat); lons.append(lon)
                                for p in stop_rows:
                                    lon, lat = p["position"]; lats.append(lat); lons.append(lon)

                                view_state = pdk.ViewState(
                                    latitude=_avg(lats, 0.0),
                                    longitude=_avg(lons, 0.0),
                                    zoom=11, pitch=30, bearing=0
                                )

                                layers = []

                                # route lines
                                if path_rows:
                                    layers.append(pdk.Layer(
                                        "PathLayer",
                                        data=path_rows,
                                        get_path="path",
                                        get_color="color",
                                        width_scale=1,
                                        width_min_pixels=3,
                                        get_width=3,
                                        pickable=True,
                                    ))

                                # stop markers
                                if stop_rows:
                                    layers.append(pdk.Layer(
                                        "ScatterplotLayer",
                                        data=stop_rows,
                                        get_position="position",
                                        get_radius=50,
                                        pickable=True,
                                        stroked=True,
                                        filled=True,
                                        opacity=0.8,
                                    ))

                                # depot markers
                                if depot_rows:
                                    layers.append(pdk.Layer(
                                        "ScatterplotLayer",
                                        data=depot_rows,
                                        get_position="position",
                                        get_radius=120,
                                        pickable=True,
                                        stroked=True,
                                        filled=True,
                                        opacity=0.9,
                                    ))

                                tooltip = {"html": "<b>{name}</b><br/>{label}",
                                        "style": {"backgroundColor": "steelblue", "color": "white"}}

                                deck = pdk.Deck(
                                    layers=layers,
                                    initial_view_state=view_state,
                                    tooltip=tooltip,
                                    map_style=None,   # set a Mapbox style if you have a token
                                )
                                st.pydeck_chart(deck, use_container_width=True)

                                # summary
                                if path_rows:
                                    st.subheader("📋 Route Summary")
                                    counts = {}
                                    for s in stop_rows:
                                        counts[s["route"]] = counts.get(s["route"], 0) + 1
                                    st.dataframe(pd.DataFrame(
                                        [{"Route": r, "Stops": c} for r, c in counts.items()]
                                    ), use_container_width=True)
                    else:
                        st.error("❌ Optimization failed - no result returned")

                except Exception as e:
                    error_message = str(e)
                    st.error(f"❌ Optimization failed: {error_message}")

                    if "No depot found for scenario" in error_message:
                        st.warning("🏭 **Depot Analysis Required**")
                        st.write("This scenario doesn't have depot locations yet. Please run depot analysis on the Depot Siting page.")
                    elif "400" in error_message or "Bad Request" in error_message:
                        st.warning("📝 **Request Format Issue**")
                    elif "No orders found" in error_message:
                        st.warning("📦 **No Orders Available**")
                    else:
                        st.info("💡 **Troubleshooting Tips:** Verify depot analysis, data date (try September 2023), vehicles, and API health.")

            elif submitted and not selected_scenario_id:
                st.error("Please select a scenario")

    
    def show_optimization_results(self):
        """Show optimization results"""
        st.header("📊 Optimization Results")
        
        # Filter options
        col1, col2, col3 = st.columns(3)
        with col1:
            city_filter = st.selectbox(
                "Filter by City",
                options=[None] + list(range(1, 6)),
                format_func=lambda x: "All Cities" if x is None else f"City {x}"
            )
        with col2:
            limit = st.selectbox("Results Limit", options=[5, 10, 20, 50], index=1)
        with col3:
            if st.button("🔄 Refresh Results"):
                st.rerun()
        
        try:
            # Get optimization results from the routing endpoint
            results = self.api_client.get_optimization_results_list(
                optimization_type="routing",
                limit=limit,
                city_id=city_filter if city_filter is not None else None,
            )
            
            if results and isinstance(results, list) and len(results) > 0:
                # Convert to DataFrame
                df = pd.DataFrame(results)
                
                # Summary metrics
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Total Optimizations", len(df))
                with col2:
                    # Assume completed if there's a result
                    successful = len(df)
                    st.metric("Successful", successful)
                with col3:
                    # Calculate average metrics from KPIs
                    avg_distance = 0
                    if results and isinstance(results, list):
                        valid_kpis = [r.get('kpis', {}) for r in results if isinstance(r, dict) and r.get('kpis')]
                        if valid_kpis:
                            distances = [kpi.get('total_distance_km', 0) for kpi in valid_kpis if isinstance(kpi, dict) and kpi.get('total_distance_km')]
                            avg_distance = sum(distances) / len(distances) if distances else 0
                    st.metric("Avg Distance (km)", f"{avg_distance:.1f}")
                with col4:
                    avg_cost = 0
                    if results and isinstance(results, list):
                        valid_kpis = [r.get('kpis', {}) for r in results if isinstance(r, dict) and r.get('kpis')]
                        if valid_kpis:
                            costs = [kpi.get('total_cost', 0) for kpi in valid_kpis if isinstance(kpi, dict) and kpi.get('total_cost')]
                            avg_cost = sum(costs) / len(costs) if costs else 0
                    st.metric("Avg Cost", f"${avg_cost:.2f}")
                
                # Results table
                st.subheader("Recent Optimizations")
                
                # Format display columns
                display_data = []
                for result in results:
                    if isinstance(result, dict):
                        kpis = result.get('kpis', {}) if isinstance(result.get('kpis'), dict) else {}
                        row = {
                            'ID': str(result.get('id', ''))[:8] + '...' if result.get('id') else 'N/A',
                            'Model': result.get('model', 'routing'),
                            'Created': str(result.get('created_at', ''))[:16].replace('T', ' ') if result.get('created_at') else 'N/A',
                            'Runtime (ms)': f"{result.get('runtime_ms', 0):,}",
                            'Routes': kpis.get('total_routes', 'N/A') if kpis else 'N/A',
                            'Distance (km)': f"{kpis.get('total_distance_km', 0):.1f}" if kpis else 'N/A',
                            'Duration (hrs)': f"{kpis.get('total_duration_hours', 0):.1f}" if kpis else 'N/A',
                            'Cost ($)': f"{kpis.get('total_cost', 0):.2f}" if kpis else 'N/A',
                            'Utilization': f"{kpis.get('utilization_rate', 0):.1%}" if kpis and kpis.get('utilization_rate') else 'N/A'
                        }
                        display_data.append(row)
                
                if display_data:
                    st.dataframe(pd.DataFrame(display_data), use_container_width=True)
                
                # Performance visualization
                if len(results) > 1:
                    st.subheader("📈 Performance Trends")
                    
                    # Extract time series data
                    chart_data = []
                    for result in results:
                        if isinstance(result, dict):
                            kpis = result.get('kpis', {}) if isinstance(result.get('kpis'), dict) else {}
                            if kpis and result.get('created_at'):
                                created_at = result.get('created_at')
                                if created_at and isinstance(created_at, str):
                                    chart_data.append({
                                        'Date': pd.to_datetime(created_at),
                                        'Distance (km)': kpis.get('total_distance_km', 0),
                                        'Cost ($)': kpis.get('total_cost', 0),
                                        'Routes': kpis.get('total_routes', 0),
                                        'Utilization': kpis.get('utilization_rate', 0) * 100 if kpis.get('utilization_rate') else 0
                                    })
                    
                    if chart_data:
                        chart_df = pd.DataFrame(chart_data).sort_values('Date')
                        
                        # Create multiple metric charts
                        col1, col2 = st.columns(2)
                        
                        with col1:
                            # Distance and cost trend
                            fig = px.line(
                                chart_df, 
                                x='Date', 
                                y=['Distance (km)', 'Cost ($)'],
                                title="Distance and Cost Trends",
                                labels={'value': 'Value', 'variable': 'Metric'}
                            )
                            st.plotly_chart(fig, use_container_width=True)
                        
                        with col2:
                            # Utilization trend
                            fig = px.bar(
                                chart_df,
                                x='Date',
                                y='Utilization',
                                title="Vehicle Utilization Rate (%)",
                                labels={'Utilization': 'Utilization (%)'}
                            )
                            st.plotly_chart(fig, use_container_width=True)
                
            else:
                st.info("No optimization results found. Run some optimizations to see results here.")
                
        except Exception as e:
            st.error(f"Error loading optimization results: {e}")
            st.info("Make sure you have run some route optimizations first.")
    
    def show_daily_simulation(self):
        """Show daily simulation interface"""
        st.header("📅 Daily Operations Simulation")
        
        with st.form("simulation_form"):
            st.subheader("Simulation Parameters")
            
            col1, col2 = st.columns(2)
            with col1:
                scenario_id = st.text_input("Scenario ID")
                city_id = st.selectbox(
                    "City",
                    options=[1, 2, 3, 4, 5],
                    format_func=lambda x: f"City {x}"
                )
            
            with col2:
                start_date = st.date_input(
                    "Start Date",
                    value=date.today() - timedelta(days=7)
                )
                end_date = st.date_input(
                    "End Date",
                    value=date.today() - timedelta(days=1)
                )
            
            submitted = st.form_submit_button("🎯 Run Simulation", type="primary")
            
            if submitted and scenario_id:
                if end_date < start_date:
                    st.error("End date must be after start date")
                elif (end_date - start_date).days > 30:
                    st.error("Date range cannot exceed 30 days")
                else:
                    try:
                        with st.spinner("Running daily simulation..."):
                            result = self.api_client._make_request(
                                "POST",
                                "/routing/simulate-daily",
                                params={
                                    "scenario_id": scenario_id,
                                    "city_id": city_id,
                                    "start_date": start_date.isoformat(),
                                    "end_date": end_date.isoformat(),
                                },
                            )
                        
                        if result:
                            st.success("✅ Simulation completed successfully!")
                            
                            # Summary metrics
                            col1, col2, col3 = st.columns(3)
                            with col1:
                                st.metric("Total Days", result['total_days'])
                            with col2:
                                st.metric("Successful", result['successful_optimizations'])
                            with col3:
                                success_rate = (result['successful_optimizations'] / result['total_days']) * 100
                                st.metric("Success Rate", f"{success_rate:.1f}%")
                            
                            # Results table
                            if result.get('results'):
                                st.subheader("Daily Results")
                                results_df = pd.DataFrame(result['results'])
                                
                                # Format display
                                display_df = results_df.copy()
                                display_df['Status'] = display_df['status'].apply(
                                    lambda x: "✅ Success" if x != "failed" else "❌ Failed"
                                )
                                
                                # Handle KPI-based metrics from new format
                                if 'metrics' in display_df.columns:
                                    # Extract distance and cost from metrics
                                    for idx, row in display_df.iterrows():
                                        metrics = row.get('metrics', {})
                                        if isinstance(metrics, dict):
                                            display_df.at[idx, 'Distance (km)'] = metrics.get('total_distance_km', 0)
                                            display_df.at[idx, 'Cost ($)'] = metrics.get('total_cost', 0)
                                
                                st.dataframe(display_df, use_container_width=True)
                                
                                # Performance chart
                                successful_results = results_df[results_df['status'] != 'failed']
                                if not successful_results.empty:
                                    st.subheader("Performance Trends")
                                    
                                    # Extract metrics for visualization
                                    chart_data = []
                                    for _, row in successful_results.iterrows():
                                        metrics = row.get('metrics', {})
                                        if isinstance(metrics, dict) and metrics.get('total_distance_km'):
                                            chart_data.append({
                                                'date': row['date'],
                                                'distance_km': metrics.get('total_distance_km', 0)
                                            })
                                    
                                    if chart_data:
                                        chart_df = pd.DataFrame(chart_data)
                                        fig = px.line(
                                            chart_df,
                                            x='date',
                                            y='distance_km',
                                            title="Daily Distance Trends",
                                            labels={'distance_km': 'Distance (km)', 'date': 'Date'}
                                        )
                                        st.plotly_chart(fig, use_container_width=True)
                        
                        else:
                            st.error("Simulation failed - no result returned")
                            
                    except Exception as e:
                        st.error(f"Simulation failed: {e}")
            
            elif submitted and not scenario_id:
                st.error("Please provide a Scenario ID")

    def _display_enhanced_recommendations(
        self,
        recommendations: Dict[str, Any],
        use_jsprit: bool = False,
        scenario_id: Optional[str] = None,
    ) -> None:
        """Hook for subclasses; base provides a safe no-op/UI message."""
        st.info("Enhanced recommendations UI isn't available in this dashboard build.")


def show_vehicle_routing_dashboard():
    """Main function to show the vehicle routing dashboard"""
    api_client = get_routing_api_client()
    dashboard = VehicleRoutingDashboardEnhanced(api_client)
    
    # Sidebar navigation
    st.sidebar.header("🚚 Vehicle Routing")
    
    page = st.sidebar.selectbox(
        "Select Page",
        [
            "Vehicle Management",
            "Daily Orders",
            "Route Optimization", 
            "Results & Analytics",
            "Daily Simulation"
        ]
    )
    
    if page == "Vehicle Management":
        dashboard.show_vehicles()
    elif page == "Daily Orders":
        dashboard.show_daily_orders()
    elif page == "Route Optimization":
        dashboard.show_route_optimization()
    elif page == "Results & Analytics":
        dashboard.show_optimization_results()
    elif page == "Daily Simulation":
        dashboard.show_daily_simulation()


# Add enhanced recommendation display methods
class VehicleRoutingDashboardEnhanced(VehicleRoutingDashboard):
    """Enhanced vehicle routing dashboard with jsprit integration"""
    @override
    def _display_enhanced_recommendations(
        self,
        recommendations: Dict[str, Any],
        use_jsprit: bool = False,
        scenario_id: Optional[str] = None,
    ) -> None:
        # --- always-defined mapping (hoisted) ---
        vehicle_type_mapping: Dict[str, str] = {
            "motorcycle": "Motorcycle",
            "van": "Van",
            "truck": "Truck",
            "unknown": "Unknown",
        }

        # --- helper to coerce any input into a nice display name ---
        def normalize_vehicle_type(vt: Any) -> str:
            if isinstance(vt, str) and vt.strip():
                key = vt.strip().lower()
            else:
                key = "unknown"
            pretty = vehicle_type_mapping.get(key)
            if pretty:
                return pretty
            return key.replace("_", " ").title()

        st.success("✅ Enhanced recommendations generated successfully!")

        st.info(f"**Planning Type**: {recommendations.get('planning_horizon', 'Enhanced Strategy')}")

        with st.expander("🔍 Constraints Considered", expanded=False):
            for constraint in recommendations.get('constraints_considered', []):
                st.write(f"• {constraint}")

        optimal = recommendations.get('optimal_fleet_mix', {})
        if optimal:
            st.subheader("🎯 Optimal Fleet Composition")
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Total Vehicles", optimal.get('total_vehicles', 0))
            with col2:
                st.metric("Daily Cost", f"${optimal.get('total_daily_cost', 0):,.0f}")
            with col3:
                st.metric("Cost per Delivery", f"${optimal.get('cost_per_delivery', 0):.2f}")
            with col4:
                st.metric("Coverage", f"{optimal.get('coverage', 0):.1f}%")

            st.subheader("🚛 Fleet Breakdown")
            fleet_data = []
            fleet_composition = optimal.get('fleet_composition', {}) or {}
            for vehicle_type, count in fleet_composition.items():
                if not count:
                    continue
                display_name = normalize_vehicle_type(vehicle_type)
                unit_cost = self._get_vehicle_daily_cost(vehicle_type if isinstance(vehicle_type, str) else "")
                total_cost = count * unit_cost
                fleet_data.append({
                    "Vehicle Type": display_name,
                    "Count": count,
                    "Daily Cost": f"${total_cost:,.0f}",
                    "Unit Cost": f"${unit_cost:,.0f}",
                })

            if fleet_data:
                fleet_df = pd.DataFrame(fleet_data)
                st.dataframe(fleet_df, use_container_width=True)
                if len(fleet_data) > 1:
                    st.plotly_chart(
                        px.pie(fleet_df, values="Count", names="Vehicle Type", title="Fleet Composition Distribution"),
                        use_container_width=True,
                    )

        with st.expander("📊 Detailed Vehicle Analysis", expanded=False):
            individual = recommendations.get('individual_vehicle_analysis', {}) or {}
            for vehicle_type, analysis in individual.items():
                display_name = normalize_vehicle_type(vehicle_type)
                st.write(f"**{display_name.upper()}:**")
                col1, col2, col3 = st.columns(3)
                with col1:
                    st.write(f"- Vehicles needed: {analysis.get('vehicles_needed', 0)}")
                    st.write(f"- Capacity per vehicle: {analysis.get('capacity_per_vehicle', 0)} orders")
                with col2:
                    st.write(f"- Limiting factor: {analysis.get('limiting_factor', 'N/A')}")
                    st.write(f"- Cost per delivery: ${analysis.get('cost_per_delivery', 0):.2f}")
                with col3:
                    eff = analysis.get('efficiency_metrics', {}) or {}
                    st.write(f"- Weight utilization: {eff.get('weight_utilization_pct', 0):.1f}%")
                    st.write(f"- Time utilization: {eff.get('time_utilization_pct', 0):.1f}%")

        insights = recommendations.get('key_insights', []) or []
        if insights:
            st.subheader("💡 Key Insights")
            for insight in insights:
                st.write(f"• {insight}")

        if use_jsprit and scenario_id:
            st.subheader("🚀 jsprit Optimization")
            col1, col2 = st.columns(2)
            with col1:
                optimization_objective = st.selectbox(
                    "Optimization Objective",
                    ["MINIMIZE_COST", "MINIMIZE_VEHICLES", "MINIMIZE_TIME"],
                    help="Choose the primary optimization goal",
                )
            with col2:
                if st.button("🔧 Optimize with jsprit", type="primary"):
                    with st.spinner("Running jsprit optimization..."):
                        st.info("jsprit optimization integration in progress...")
    
    def _get_vehicle_daily_cost(self, vehicle_type: str) -> float:
        """Get daily cost for vehicle type"""
        costs = {
            "motorcycle": 120,
            "van": 170,
            "truck": 220
        }
        return costs.get(vehicle_type, 150)
    
    def _get_vehicle_weight_capacity(self, vehicle_type: str) -> float:
        """Get weight capacity for vehicle type"""
        capacities = {
            "motorcycle": 50,
            "van": 1500,
            "truck": 5000
        }
        return capacities.get(vehicle_type, 1000)
    
    def _get_vehicle_volume_capacity(self, vehicle_type: str) -> float:
        """Get volume capacity for vehicle type"""
        capacities = {
            "motorcycle": 0.2,
            "van": 8.0,
            "truck": 25.0
        }
        return capacities.get(vehicle_type, 5.0)
