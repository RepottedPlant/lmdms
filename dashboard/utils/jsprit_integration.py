"""
jsprit Integration for Dashboard
Provides integration between Streamlit dashboard and jsprit VRP service
Based on working debug_jsprit.py pattern
"""
import streamlit as st
import json
import asyncio
import concurrent.futures
import sys
import os
import requests
from typing import Dict, Any, List, Optional, cast

# Add parent directory to path for imports  
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

try:
    from app.services.jsprit_client import (
        JspritClient, Order, Depot, VehicleType, 
        Location, TimeWindow, VRPConstraints, OptimizationConfig
    )
    JSPRIT_CLIENT_AVAILABLE = True
except ImportError as e:
    print(f"jsprit client import failed: {e}")
    JspritClient = cast(Any, None)
    Order = cast(Any, None)
    Depot = cast(Any, None)
    VehicleType = cast(Any, None)
    Location = cast(Any, None)
    TimeWindow = cast(Any, None)
    VRPConstraints = cast(Any, None)
    OptimizationConfig = cast(Any, None)
    JSPRIT_CLIENT_AVAILABLE = False


def check_jsprit_service_status(base_url: str = "http://localhost:8080/api/v1/vrp") -> bool:
    """Check if jsprit service is running and healthy"""
    if not JSPRIT_CLIENT_AVAILABLE:
        return False
    
    try:
        response = requests.get(f"{base_url}/health", timeout=5)
        return response.status_code == 200
    except Exception:
        return False


def run_jsprit_optimization(vrp_config):
    """
    Run jsprit optimization with the given VRP configuration
    Returns optimization results or error information
    """
    if not JSPRIT_CLIENT_AVAILABLE:
        return {
            "success": False,
            "error": "jsprit client not available",
            "total_cost": 0,
            "total_distance": 0,
            "route_count": 0,
            "routes": []
        }
    
    try:
        # Run async optimization in sync context
        try:
            loop = asyncio.get_running_loop()
            # We're in an async context, create a task
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, _run_jsprit_optimization_async(vrp_config))
                return future.result()
        except RuntimeError:
            # No running loop, we can use asyncio.run
            return asyncio.run(_run_jsprit_optimization_async(vrp_config))
            
    except Exception as e:
        return {
            "success": False,
            "error": f"Optimization failed: {str(e)}",
            "total_cost": 0,
            "total_distance": 0,
            "route_count": 0,
            "routes": []
        }


async def _run_jsprit_optimization_async(vrp_config):
    """Run jsprit optimization asynchronously - based on working debug pattern"""
    if not JSPRIT_CLIENT_AVAILABLE:
        return {
            "success": False,
            "error": "jsprit client not available - missing dependencies",
            "total_cost": 0,
            "total_distance": 0,
            "route_count": 0,
            "routes": []
        }
    
    try:
        async with JspritClient() as client:
            # Check service health
            is_healthy = await client.health_check()
            if not is_healthy:
                return {
                    "success": False,
                    "error": "jsprit service not healthy",
                    "total_cost": 0,
                    "total_distance": 0,
                    "route_count": 0,
                    "routes": []
                }
            
            # Get shift parameters from config or set defaults
            shift_start_hour = vrp_config.get('shift_start_hour', 8)  # 8 AM
            shift_end_hour = vrp_config.get('shift_end_hour', 18)    # 6 PM
            shift_start_minutes = shift_start_hour * 60
            shift_end_minutes = shift_end_hour * 60
            working_hours = max(1, int(shift_end_hour) - int(shift_start_hour))
            
            # Create orders with time windows
            orders = []
            daily_orders_count = min(20, vrp_config.get('daily_orders', 10))
            
            for i in range(daily_orders_count):
                orders.append(Order(
                    id=f"order_{i+1}",
                    location=Location(
                        lat=22.5726 + (i * 0.01),  # Spread around depot
                        lng=88.3639 + (i * 0.01)
                    ),
                    demand={"weight": 5.0 + (i % 10), "volume": 0.1 + (i * 0.02)},
                    time_windows=[TimeWindow(start=shift_start_minutes, end=shift_end_minutes)],
                    service_time=5.0
                ))
            
            # Create depot
            depots = [
                Depot(
                    id="main_depot",
                    location=Location(lat=22.5726, lng=88.3639)
                )
            ]
            
            # Create vehicle types from fleet configuration
            vehicle_types = []
            fleet_composition = vrp_config.get('fleet_composition', {})
            vehicle_specs = vrp_config.get('vehicle_specs', {})
            
            for vehicle_type, count in fleet_composition.items():
                if count > 0:
                    specs = vehicle_specs.get(vehicle_type, {})
                    vehicle_types.append(VehicleType(
                        type_id=vehicle_type,
                        capacity={
                            "weight": specs.get('capacity_kg', 100),
                            "volume": specs.get('capacity_m3', 1.0)
                        },
                        fixed_cost=specs.get('cost_per_day', 100),
                        variable_cost=0.5,
                        max_vehicles=count
                    ))
            
            # Fallback if no vehicle types specified
            if not vehicle_types:
                vehicle_types = [VehicleType(
                    type_id="default_vehicle",
                    capacity={"weight": 1000, "volume": 8.0},
                    fixed_cost=150.0,
                    variable_cost=0.5,
                    max_vehicles=2
                )]
            
            # Create VRP constraints - following debug pattern
            constraints = VRPConstraints(
                max_route_time=working_hours * 60,  # Convert hours to minutes
                fleet_size_type="FINITE"
            )
            
            # Create optimization config - following debug pattern
            optimization_config = OptimizationConfig(
                max_iterations=vrp_config.get('max_iterations', 100),  # Reduced like debug
                time_limit_seconds=vrp_config.get('time_limit_seconds', 30)  # Shorter timeout
            )
            
            # Run optimization - exactly like debug pattern
            result = await client.optimize_vrp_async(
                orders=orders,
                depots=depots,
                vehicle_types=vehicle_types,
                constraints=constraints,
                optimization_config=optimization_config
            )
            
            # If the endpoint returns a pending job first, wait for completion
            if result and result.get("status") in {"PENDING", "RUNNING"} and result.get("job_id"):
                result = await client.wait_for_completion(result["job_id"])

            # Process results
            if not result:
                return {
                    "success": False,
                    "error": "No result returned",
                    "total_cost": 0,
                    "total_distance": 0,
                    "route_count": 0,
                    "routes": []
                }

            status = result.get("status", "Unknown")
            if status == "FAILED":
                error_msg = result.get("error_message") or result.get("error") or "Unknown error"
                return {
                    "success": False,
                    "error": f"Optimization failed: {error_msg}",
                    "total_cost": 0,
                    "total_distance": 0,
                    "route_count": 0,
                    "routes": []
                }

            # small helper to coerce possibly-null values to float 0.0
            def f(x, default=0.0):
                try:
                    return float(x)
                except (TypeError, ValueError):
                    return float(default)
                
            def safe_div(num, den, default=0.0):
                """Divide with full None/0 safety and float coercion."""
                try:
                    n = float(num)
                    d = float(den)
                    return n / d if d != 0.0 else float(default)
                except (TypeError, ValueError):
                    return float(default)

            def as_int(x, default=0):
                try:
                    return int(x)
                except (TypeError, ValueError):
                    return int(default)

            solution = result.get("solution") or {}
            routes = solution.get("routes") or []

            total_cost = f(solution.get("total_cost"))
            total_distance = f(solution.get("total_distance"))

            # comp time may be at top level or under metrics and may be null
            comp_ms = result.get("computation_time_ms")
            if comp_ms is None:
                comp_ms = (result.get("metrics") or {}).get("computation_time_ms")
            computation_time = safe_div(comp_ms, 1000.0)

            # robust stop counting (handles either 'stops' or 'activities')
            def route_stop_count(r: dict) -> int:
                stops = r.get("stops")
                if isinstance(stops, list):
                    return len(stops)
                acts = r.get("activities") or []
                return sum(1 for a in acts if (a.get("type") or "").lower() == "delivery")

            orders_assigned = sum(route_stop_count(r) for r in routes)

            metrics = result.get("metrics") or {}
            served_orders = int(metrics.get("served_orders_count") or orders_assigned or 0)
            total_orders = int(metrics.get("total_orders_count") or (vrp_config.get("daily_orders") or 0))
            vehicle_count = int(metrics.get("vehicle_count") or len(routes))

            success_rate_pct = safe_div(served_orders, total_orders) * 100.0
            cost_per_order = safe_div(total_cost, served_orders)

            return {
                "success": True,
                "total_cost": total_cost,
                "total_distance": total_distance,
                "route_count": len(routes),
                "routes": routes,
                "orders_assigned": orders_assigned,
                "utilization": 85.0,  # placeholder until your service returns a value
                "solve_time": computation_time,
                "status": status,
                "vehicle_count": vehicle_count,
                "served_orders": served_orders,
                "total_orders": total_orders,
                "success_rate_pct": success_rate_pct,   # <- optional, guarded
                "cost_per_order": cost_per_order,  
            }
        
    except Exception as e:
        import traceback
        error_details = traceback.format_exc()
        print(f"jsprit optimization failed: {e}")
        print(error_details)
        return {
            "success": False,
            "error": f"jsprit optimization failed: {str(e)}",
            "total_cost": 0,
            "total_distance": 0,
            "route_count": 0,
            "routes": []
        }


def show_jsprit_integration_section(
    fleet_composition, optimal, orders_per_day, service_area_type, strategy, *,
    key_prefix: str = "jsprit"
):
    st.markdown("---")
    st.subheader("🚀 jsprit VRP Optimization")

    col1, col2 = st.columns(2)
    with col1:
        st.info("**Fleet Size and Mix Problem Solved!**")
        st.write("• Optimal vehicle types determined")
        st.write("• Capacity constraints satisfied")
        st.write("• Cost optimization completed")
    
    with col2:
        st.markdown("**⏰ Shift Configuration**")
        col_time1, col_time2 = st.columns(2)
        with col_time1:
            shift_start = st.selectbox(
                "Shift Start", list(range(6, 12)), index=2,
                format_func=lambda x: f"{x:02d}:00",
                key=f"{key_prefix}_shift_start"
            )
        with col_time2:
            shift_end = st.selectbox(
                "Shift End", list(range(14, 22)), index=4,
                format_func=lambda x: f"{x:02d}:00",
                key=f"{key_prefix}_shift_end"
            )

        st.markdown("---")
        if st.button("🔧 Run Route Optimization", type="secondary", key=f"{key_prefix}_run_vrp"):
            with st.spinner("🔄 Running jsprit VRP optimization..."):
                try:
                    # Prepare VRP parameters from fleet recommendations
                    vehicle_specs_dict = {}
                    for vehicle_type, count in fleet_composition.items():
                        if count > 0:
                            if strategy and hasattr(strategy, 'vehicle_specs') and vehicle_type in strategy.vehicle_specs:
                                spec = strategy.vehicle_specs[vehicle_type]
                                vehicle_specs_dict[vehicle_type] = {
                                    "count": count,
                                    "capacity_kg": spec.weight_capacity,
                                    "capacity_m3": spec.volume_capacity,
                                    "max_stops": spec.max_stops_per_route,
                                    "cost_per_day": spec.cost_per_day
                                }
                            else:
                                # Default specifications if strategy not available
                                default_specs = {
                                    "motorcycle": {"capacity_kg": 50, "capacity_m3": 0.2, "max_stops": 15, "cost_per_day": 120},
                                    "van": {"capacity_kg": 1500, "capacity_m3": 8.0, "max_stops": 25, "cost_per_day": 170},
                                    "truck": {"capacity_kg": 5000, "capacity_m3": 25.0, "max_stops": 20, "cost_per_day": 220}
                                }
                                default_spec = default_specs.get(vehicle_type, default_specs["van"])
                                vehicle_specs_dict[vehicle_type] = {
                                    "count": count,
                                    **default_spec
                                }
                    
                    vrp_config = {
                        "fleet_composition": fleet_composition,
                        "total_vehicles": optimal.get('total_vehicles', 0),
                        "daily_orders": orders_per_day,
                        "service_area": service_area_type,
                        "shift_start_hour": shift_start,
                        "shift_end_hour": shift_end,
                        "vehicle_specs": vehicle_specs_dict
                    }
                    
                    # Run the jsprit optimization
                    result = run_jsprit_optimization(vrp_config)
                    
                    if result.get('success'):
                        st.success("🎉 **jsprit Optimization Complete!**")
                        
                        # Display optimization results
                        st.markdown("**📊 Optimization Results:**")
                        col_a, col_b, col_c = st.columns(3)
                        
                        with col_a:
                            st.metric("Total Cost", f"${result.get('total_cost', 0):,.2f}")
                            st.metric("Total Distance", f"{result.get('total_distance', 0):,.2f} km")
                        
                        with col_b:
                            st.metric("Routes Generated", result.get('route_count', 0))
                            st.metric("Orders Assigned", result.get('orders_assigned', 0))
                        
                        with col_c:
                            st.metric("Vehicle Count", result.get('vehicle_count', 0))
                            st.metric("Optimization Time", f"{result.get('solve_time', 0):.2f}s")
                        
                        # Show route details if available
                        if 'routes' in result and result['routes']:
                            st.markdown("**🗺️ Route Details:**")
                            for i, route in enumerate(result['routes'][:3]):  # Show first 3 routes
                                with st.expander(f"Route {i+1} - {route.get('vehicle_type', 'Vehicle').title()} ({route.get('vehicle_driver_id', 'N/A')})"):
                                    stops = route.get('stops', [])
                                    st.write(f"• **Stops**: {len(stops)}")
                                    st.write(f"• **Route Cost**: ${route.get('route_cost', 0):,.2f}")
                                    st.write(f"• **Route Distance**: {route.get('route_distance', 0):,.2f} km")
                                    st.write(f"• **Route Time**: {route.get('route_time', 0):,.1f} minutes")
                                    
                                    if stops:
                                        st.write("**Stop Sequence:**")
                                        for j, stop in enumerate(stops[:5]):  # Show first 5 stops
                                            order_id = stop.get('order_id', f'Stop {j+1}')
                                            arrival_time = stop.get('arrival_time', 0)
                                            service_time = stop.get('service_time', 0)
                                            st.write(f"  {j+1}. {order_id} (Arrival: {arrival_time:.1f}min, Service: {service_time:.1f}min)")
                                        if len(stops) > 5:
                                            st.write(f"  ... and {len(stops) - 5} more stops")
                            
                            if len(result['routes']) > 3:
                                st.info(f"Showing first 3 routes. Total routes generated: {len(result['routes'])}")
                        
                        # Performance metrics
                        st.markdown("**⚡ Performance Metrics:**")
                        col_perf1, col_perf2 = st.columns(2)
                        
                        with col_perf1:
                            served_orders = result.get('served_orders', result.get('orders_assigned', 0))
                            total_orders = result.get('total_orders', orders_per_day)
                            success_rate = (served_orders / total_orders * 100) if total_orders > 0 else 0
                            st.metric("Service Success Rate", f"{success_rate:.1f}%")
                        
                        with col_perf2:
                            cost_per_order = result.get('total_cost', 0) / served_orders if served_orders > 0 else 0
                            st.metric("Cost per Order", f"${cost_per_order:.2f}")
                        
                    else:
                        st.error(f"❌ jsprit Optimization failed: {result.get('error', 'Unknown error')}")
                        
                        # Show configuration for debugging
                        with st.expander("🔍 Debug Information"):
                            st.write("**Configuration used:**")
                            st.json(vrp_config)
                        
                except Exception as e:
                    st.error(f"❌ Error running jsprit optimization: {str(e)}")
                    st.info("Make sure the jsprit service is running on port 8080")
            
        # Option to download fleet config (always available)
        st.markdown("### 📥 Download Configuration")
        
        # Create default config for download  
        vehicle_specs_dict_download = {}
        for vehicle_type, count in fleet_composition.items():
            if count > 0:
                if strategy and hasattr(strategy, 'vehicle_specs') and vehicle_type in strategy.vehicle_specs:
                    spec = strategy.vehicle_specs[vehicle_type]
                    vehicle_specs_dict_download[vehicle_type] = {
                        "count": count,
                        "capacity_kg": spec.weight_capacity,
                        "capacity_m3": spec.volume_capacity,
                        "max_stops": spec.max_stops_per_route,
                        "cost_per_day": spec.cost_per_day
                    }
                else:
                    # Default specifications
                    default_specs = {
                        "motorcycle": {"capacity_kg": 50, "capacity_m3": 0.2, "max_stops": 15, "cost_per_day": 120},
                        "van": {"capacity_kg": 1500, "capacity_m3": 8.0, "max_stops": 25, "cost_per_day": 170},
                        "truck": {"capacity_kg": 5000, "capacity_m3": 25.0, "max_stops": 20, "cost_per_day": 220}
                    }
                    default_spec = default_specs.get(vehicle_type, default_specs["van"])
                    vehicle_specs_dict_download[vehicle_type] = {
                        "count": count,
                        **default_spec
                    }
        
        download_config = {
            "fleet_composition": fleet_composition,
            "total_vehicles": optimal.get('total_vehicles', 0),
            "daily_orders": orders_per_day,
            "service_area": service_area_type,
            "shift_start_hour": 8,  # Default values
            "shift_end_hour": 18,
            "vehicle_specs": vehicle_specs_dict_download
        }
        
        config_json = json.dumps(download_config, indent=2)
        st.download_button(
            label="📥 Download Fleet Configuration",
            data=config_json,
            file_name="fleet_configuration.json",
            mime="application/json",
            help="Download fleet setup for VRP solver integration",
            key=f"{key_prefix}_download_cfg"
        )
