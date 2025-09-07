"""
API Client for Delivery Optimization Dashboard
Handles communication with FastAPI backend
"""
import requests
import streamlit as st
from typing import Dict, List, Optional, Any
import json
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import asyncio
from datetime import datetime, date, timedelta



class APIClient:
    """Main API client for all dashboard operations including vehicle routing"""
    
    def __init__(self, base_url: str = "http://localhost:8001"):
        self.base_url = base_url
        self.api_base = f"{base_url}/api/v1"
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        url = f"{self.api_base}{endpoint}"
        try:
            resp = requests.request(method, url, timeout=30, **kwargs)
        except requests.RequestException as e:
            st.error(f"{method} {url} -> request failed: {e}")
            return {}

        # Show server-side error details instead of a generic 500/400
        if not resp.ok:
            detail = None
            try:
                payload = resp.json()
                detail = payload.get("detail", payload)
            except Exception:
                detail = resp.text

            st.error(f"{method} {url} -> {resp.status_code}")
            # Pretty-print JSON detail if available
            try:
                import json as _json
                st.code(_json.dumps(detail, indent=2) if isinstance(detail, (dict, list)) else str(detail), language="json")
            except Exception:
                st.code(str(detail))
            return {}

        # Normal success path
        if "application/json" in (resp.headers.get("content-type") or ""):
            return resp.json()
        return {"raw": resp.text}
    
    def health_check(self) -> bool:
        """Check if API is available"""
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    # Vehicle Routing API methods
    def get_vehicles(self) -> Dict[str, Any]:
        """Get all available vehicles from routing endpoint"""
        return self._make_request("GET", "/routing/vehicles")
    
    def get_vehicle_drivers(
        self,
        *,
        scenario_id: Optional[str] = None,
        active_only: bool = True,
        vehicle_type: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {
            "active_only": active_only,
            "skip": skip,
            "limit": limit,
        }
        if scenario_id:
            params["scenario_id"] = scenario_id
        if vehicle_type:
            params["vehicle_type"] = vehicle_type

        result = self._make_request("GET", "/vehicle-drivers/", params=params)
        return result if isinstance(result, list) else []

    
    def get_vehicle_types_summary(self) -> Dict[str, Any]:
        """Get summary of vehicle types and capacities"""
        return self._make_request("GET", "/vehicle-drivers/types/summary")
    
    def get_vehicle_driver(self, vehicle_driver_id: str) -> Dict[str, Any]:
        """Get specific vehicle-driver by ID"""
        return self._make_request("GET", f"/vehicle-drivers/{vehicle_driver_id}")
    
    def create_vehicle_driver(self, vehicle_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create a new vehicle-driver"""
        return self._make_request("POST", "/vehicle-drivers/", json=vehicle_data)
    
    def update_vehicle_driver(self, vehicle_driver_id: str, vehicle_data: Dict[str, Any]) -> Dict[str, Any]:
        """Update vehicle-driver"""
        return self._make_request("PUT", f"/vehicle-drivers/{vehicle_driver_id}", json=vehicle_data)
    
    def activate_vehicle_driver(self, vehicle_driver_id: str) -> Dict[str, Any]:
        """Activate a vehicle-driver"""
        return self._make_request("POST", f"/vehicle-drivers/{vehicle_driver_id}/activate")
    
    def deactivate_vehicle_driver(self, vehicle_driver_id: str) -> Dict[str, Any]:
        """Deactivate a vehicle-driver"""
        return self._make_request("POST", f"/vehicle-drivers/{vehicle_driver_id}/deactivate")
    
    def get_daily_orders(self, city_id: int, date: str) -> Dict[str, Any]:
        """Get orders for a specific city and date"""
        params = {"city_id": city_id, "date": date}
        return self._make_request("GET", "/routing/orders/daily", params=params)
    
    def optimize_routes(self, scenario_id: str, city_id: int, date: str, vehicle_driver_ids: Optional[List[str]] = None, 
                       service_time: int = 300, max_distance: Optional[float] = None, 
                       max_duration: Optional[float] = None) -> Dict[str, Any]:
        """Run VRP optimization"""
        data = {
            "scenario_id": scenario_id,
            "city_id": city_id, 
            "date": date,
            "service_time": service_time,
            "vehicle_driver_ids": vehicle_driver_ids
        }
        
        # Add optional parameters if provided
        if max_distance is not None:
            data["max_distance"] = max_distance
        if max_duration is not None:
            data["max_duration"] = max_duration
            
        return self._make_request("POST", f"/routing/optimize", json=data)
    
    def optimize_routes_async(self, scenario_id: str, city_id: int, date: str,
                              vehicle_driver_ids: Optional[List[str]] = None,
                              service_time: int = 300,
                              max_distance: Optional[float] = None,
                              max_duration: Optional[float] = None) -> Dict[str, Any]:
            data = {
                "scenario_id": scenario_id,
                "city_id": city_id,
                "date": date,
                "service_time": service_time,
                "vehicle_driver_ids": vehicle_driver_ids,
            }
            if max_distance is not None:
                data["max_distance"] = max_distance
            if max_duration is not None:
                data["max_duration"] = max_duration
            # returns: {"job_id": "...", "status": "PENDING"}
            return self._make_request("POST", "/routing/optimize", json=data)

    def get_routing_job_status(self, job_id: str) -> Dict[str, Any]:
        # returns: {"job_id","status","optimization_id"?,"error"?,"result"?}
        return self._make_request("GET", f"/routing/jobs/{job_id}")
    
    def get_optimization_results(self, scenario_id: str) -> List[Dict[str, Any]]:
        params = {"scenario_id": scenario_id, "optimization_type": "routing", "limit": 50}
        result = self._make_request("GET", "/routing/optimization-results", params=params)
        return result if isinstance(result, list) else []

    
    def get_route_details(self, route_id: str) -> Dict[str, Any]:
        """Get detailed route information"""
        return self._make_request("GET", f"/routing/routes/{route_id}/details")
    
    def simulate_multi_day(self, scenario_id: str, city_id: int, start_date: str, days: int, vehicle_driver_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        """Run multi-day VRP simulation"""
        data = {
            "scenario_id": scenario_id,
            "city_id": city_id,
            "start_date": start_date,
            "days": days,
            "vehicle_driver_ids": vehicle_driver_ids or []
        }
        return self._make_request("POST", "/routing/simulate-multi-day", json=data)
    
    def get_routing_analytics(self, scenario_id: str) -> Dict[str, Any]:
        """Get routing analytics and KPIs"""
        return self._make_request("GET", f"/routing/analytics/{scenario_id}")
    
    def get_optimization_results_list(self, scenario_id: Optional[str] = None, city_id: Optional[int] = None, 
                                    optimization_type: str = "routing", limit: int = 10) -> List[Dict[str, Any]]:
        """Get list of optimization results"""
        params = {
            "optimization_type": optimization_type,
            "limit": limit
        }
        if scenario_id:
            params["scenario_id"] = scenario_id
        if city_id:
            params["city_id"] = city_id
        
        result = self._make_request("GET", "/routing/optimization-results", params=params)
        return result if isinstance(result, list) else []
    
    def get_daily_analytics(self, city_id: int, date: str) -> Dict[str, Any]:
        """Get daily analytics summary"""
        params = {"city_id": city_id, "date": date}
        return self._make_request("GET", "/routing/analytics/daily-summary", params=params)
    
    def get_daily_volume_data(self) -> Dict[str, Any]:
        """Get daily order volume data with trend analysis"""
        return self._make_request("GET", "/orders/volume/daily")
    
    # Scenario and Depot Siting API methods
    def get_scenarios(self) -> List[Dict[str, Any]]:
        """Get all depot siting scenarios"""
        result = self._make_request("GET", "/depot/scenarios")
        return result if isinstance(result, list) else []
    
    def get_depots_for_scenario(self, scenario_id: str) -> List[Dict[str, Any]]:
        """Get all depots for a specific scenario"""
        result = self._make_request("GET", f"/depot/scenarios/{scenario_id}/depots")
        return result if isinstance(result, list) else []
    
    def get_vehicle_recommendations(self, scenario_id: str) -> Dict[str, Any]:
        """Get vehicle recommendations based on order volume for a scenario"""
        return self._make_request("GET", f"/vehicle-drivers/recommendations/{scenario_id}")
    
    def get_enhanced_vehicle_recommendations(self, daily_orders: int, avg_weight_kg: float = 8.5, 
                                           avg_volume_m3: float = 0.08, service_area_type: str = "urban",
                                           peak_factor: float = 1.8) -> Dict[str, Any]:
        """Get enhanced vehicle recommendations with operational constraints"""
        params = {
            "daily_orders": daily_orders,
            "avg_weight_kg": avg_weight_kg,
            "avg_volume_m3": avg_volume_m3,
            "service_area_type": service_area_type,
            "peak_factor": peak_factor
        }
        return self._make_request("GET", "/vehicle-recommendations/enhanced", params=params)
    
    def optimize_with_jsprit(self, orders: List[Dict], depot_id: int, vehicle_preferences: Optional[Dict] = None,
                           optimization_objective: str = "MINIMIZE_COST") -> Dict[str, Any]:
        """Optimize routes using jsprit service via backend API"""
        data = {
            "orders": orders,
            "depot_id": depot_id,
            "optimization_objective": optimization_objective
        }
        if vehicle_preferences:
            data["vehicle_preferences"] = vehicle_preferences
        
        return self._make_request("POST", "/routing/jsprit/optimize", json=data)
    
    def optimize_with_jsprit_direct(self, orders: List[Dict], depot_location: Dict, vehicle_types: List[Dict]) -> Dict[str, Any]:
        """Optimize routes using jsprit service directly (for demo purposes)"""
        # This would use the JspritClient directly in a real implementation
        # For now, return a simulated response
        return {
            "status": "COMPLETED",
            "solution": {
                "routes": [
                    {
                        "vehicle_type": "van",
                        "stops": orders[:len(orders)//2],
                        "total_distance": 45.2,
                        "total_time": 380
                    }
                ],
                "totalCost": 285.50,
                "unassigned_orders": []
            },
            "optimization_objective": "MINIMIZE_COST"
        }
    
    def auto_generate_vehicles(self, scenario_id: str, recommendations: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Auto-generate vehicles based on recommendations"""
        data = {
            "scenario_id": scenario_id,
            "recommendations": recommendations
        }
        return self._make_request("POST", "/vehicle-drivers/auto-generate", json=data)
    
    def _display_enhanced_recommendations(self, recommendations: Dict[str, Any], use_jsprit: bool = False, scenario_id: str = None):
        """Display enhanced vehicle recommendations with operational constraints"""

        st.success("✅ Enhanced recommendations generated successfully!")

        # ✅ Always define mapping up-front (in scope for all uses)
        vehicle_type_mapping: Dict[str, str] = {
            "motorcycle": "Motorcycle",
            "van": "Van",
            "truck": "Truck",
        }

        # ✅ Safe label helper that always returns a string
        def display_label(vt: Optional[str]) -> str:
            if isinstance(vt, str) and vt:
                return vehicle_type_mapping.get(vt, vt.title())
            return "Vehicle"

        # Show planning basis
        st.info(f"**Planning Type**: {recommendations.get('planning_horizon', 'Enhanced Strategy')}")

        # Show constraints considered
        with st.expander("🔍 Constraints Considered", expanded=False):
            for constraint in recommendations.get('constraints_considered', []):
                st.write(f"• {constraint}")

        # Show optimal fleet mix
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
                coverage = optimal.get('coverage', 0) or 0
                st.metric("Coverage", f"{float(coverage):.1f}%")

            # 🚛 Fleet Breakdown
            st.subheader("🚛 Fleet Breakdown")
            fleet_data = []

            fleet_composition = optimal.get('fleet_composition', {}) or {}
            for vehicle_type, count in fleet_composition.items():
                if count and count > 0:
                    name = display_label(vehicle_type)
                    cost = count * self._get_vehicle_daily_cost(vehicle_type)
                    fleet_data.append({
                        "Vehicle Type": name,
                        "Count": count,
                        "Daily Cost": f"${cost:,.0f}",
                        "Unit Cost": f"${(cost / count):,.0f}" if count > 0 else "$0",
                    })

            if fleet_data:
                fleet_df = pd.DataFrame(fleet_data)
                st.dataframe(fleet_df, use_container_width=True)

                if len(fleet_data) > 1:
                    fig = px.pie(fleet_df, values='Count', names='Vehicle Type', title="Fleet Composition Distribution")
                    st.plotly_chart(fig, use_container_width=True)

        # 📊 Detailed analysis — now safe even if `optimal` is falsy
        with st.expander("📊 Detailed Vehicle Analysis", expanded=False):
            individual_analysis = recommendations.get('individual_vehicle_analysis', {}) or {}
            for vehicle_type, analysis in individual_analysis.items():
                display_name: str = display_label(vehicle_type)
                st.write(f"**{display_name.upper()}:**")

                col1, col2, col3 = st.columns(3)
                with col1:
                    st.write(f"- Vehicles needed: {analysis.get('vehicles_needed', 0)}")
                    st.write(f"- Capacity per vehicle: {analysis.get('capacity_per_vehicle', 0)} orders")

                with col2:
                    st.write(f"- Limiting factor: {analysis.get('limiting_factor', 'N/A')}")
                    st.write(f"- Cost per delivery: ${float(analysis.get('cost_per_delivery', 0) or 0):.2f}")

                with col3:
                    efficiency = analysis.get('efficiency_metrics', {}) or {}
                    st.write(f"- Weight utilization: {float(efficiency.get('weight_utilization_pct', 0) or 0):.1f}%")
                    st.write(f"- Time utilization: {float(efficiency.get('time_utilization_pct', 0) or 0):.1f}%")
                st.write("")

        # 💡 Insights
        insights = recommendations.get('key_insights', []) or []
        if insights:
            st.subheader("💡 Key Insights")
            for insight in insights:
                st.write(f"• {insight}")

        # 🚀 jsprit optimization (unchanged)
        if use_jsprit and scenario_id:
            st.subheader("🚀 jsprit Optimization")
            col1, col2 = st.columns(2)
            with col1:
                optimization_objective = st.selectbox(
                    "Optimization Objective",
                    ["MINIMIZE_COST", "MINIMIZE_VEHICLES", "MINIMIZE_TIME"],
                    help="Choose the primary optimization goal"
                )
            with col2:
                if st.button("🔧 Optimize with jsprit", type="primary"):
                    with st.spinner("Running jsprit optimization..."):
                        try:
                            st.info("jsprit optimization integration in progress. This feature will use the enhanced recommendations to optimize actual routes.")
                        except Exception as e:
                            st.error(f"jsprit optimization failed: {e}")

    
    def _get_vehicle_daily_cost(self, vehicle_type: str) -> float:
            """Get daily cost for vehicle type"""
            costs = {
                "motorcycle": 120,
                "van": 170,
                "truck": 220,
                "small_van": 170,
                "medium_truck": 220,
                "large_truck": 250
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
    
    def get_routes_for_scenario(self, scenario_id: str) -> List[Dict[str, Any]]:
        """Get all routes produced for a scenario's latest optimization"""
        result = self._make_request("GET", f"/routing/routes/{scenario_id}")
        return result if isinstance(result, list) else []



class DeliveryOptimizationAPI:
    """Client for connecting to the Delivery Optimization API"""
    
    def __init__(self, base_url: str = "http://localhost:8001"):
        self.base_url = base_url
        self.api_base = f"{base_url}/api/v1"
    
    def _make_request(self, method: str, endpoint: str, **kwargs) -> Dict[str, Any]:
        url = f"{self.api_base}{endpoint}"
        try:
            resp = requests.request(method, url, timeout=30, **kwargs)
        except requests.RequestException as e:
            st.error(f"{method} {url} -> request failed: {e}")
            return {}

        # Show server-side error details instead of a generic 500/400
        if not resp.ok:
            detail = None
            try:
                payload = resp.json()
                detail = payload.get("detail", payload)
            except Exception:
                detail = resp.text

            st.error(f"{method} {url} -> {resp.status_code}")
            # Pretty-print JSON detail if available
            try:
                import json as _json
                st.code(_json.dumps(detail, indent=2) if isinstance(detail, (dict, list)) else str(detail), language="json")
            except Exception:
                st.code(str(detail))
            return {}

        # Normal success path
        if "application/json" in (resp.headers.get("content-type") or ""):
            return resp.json()
        return {"raw": resp.text}
    
    def health_check(self) -> bool:
        """Check if API is available"""
        try:
            response = requests.get(f"{self.base_url}/health", timeout=5)
            return response.status_code == 200
        except:
            return False
    
    # Orders API methods
    def get_orders(self, page: int = 1, size: int = 50, lat: Optional[float] = None, 
                   lon: Optional[float] = None, radius_km: Optional[float] = None) -> Dict[str, Any]:
        """Get orders with optional geospatial filtering"""
        params: Dict[str, Any] = {"page": page, "size": size}
        if lat is not None:
            params["lat"] = lat
        if lon is not None:
            params["lon"] = lon
        if radius_km is not None:
            params["radius_km"] = radius_km
        
        return self._make_request("GET", "/orders/", params=params)
    
    def get_order_stats(self) -> Dict[str, Any]:
        """Get order statistics"""
        return self._make_request("GET", "/orders/stats")
    
    def get_daily_volume_data(self) -> Dict[str, Any]:
        """Get daily order volume data with trend analysis"""
        return self._make_request("GET", "/orders/volume/daily")
    
    # Depot Siting API methods
    def get_optimization_summary(self) -> Dict[str, Any]:
        """Get optimization summary and recommendations"""
        return self._make_request("GET", "/depot/metrics/summary")
    
    def analyze_depot_siting(self, num_depots: int, cost_per_km: float = 0.5, 
                           depot_fixed_cost: float = 10000, max_iterations: int = 100) -> Dict[str, Any]:
        """Run full depot siting analysis"""
        data = {
            "num_depots": num_depots,
            "cost_per_km": cost_per_km,
            "depot_fixed_cost": depot_fixed_cost,
            "max_iterations": max_iterations,
            "algorithm": "kmeans",
            "time_per_km": 1.5
        }
        return self._make_request("POST", "/depot/analyze", json=data)
    
    def analyze_depot_siting_enhanced(self, num_depots: int, cost_per_km: float = 0.5, 
                                    depot_fixed_cost: float = 10000, max_iterations: int = 100,
                                    use_time_weighting: bool = True, remove_outliers: bool = True,
                                    contamination: float = 0.02, use_pmedian: bool = True) -> Dict[str, Any]:
        """Run enhanced depot siting analysis with advanced features"""
        data = {
            "num_depots": num_depots,
            "cost_per_km": cost_per_km,
            "depot_fixed_cost": depot_fixed_cost,
            "max_iterations": max_iterations,
            "algorithm": "enhanced",
            "time_per_km": 1.5
        }
        params = {
            "use_time_weighting": use_time_weighting,
            "remove_outliers": remove_outliers,
            "contamination": contamination,
            "use_pmedian": use_pmedian
        }
        return self._make_request("POST", "/depot/analyze-enhanced", json=data, params=params)
    
    def analyze_depot_siting_fast(self, num_depots: int, cost_per_km: float = 0.5, 
                                depot_fixed_cost: float = 10000, max_iterations: int = 100,
                                use_time_weighting: bool = True, remove_outliers: bool = True,
                                contamination: float = 0.02) -> Dict[str, Any]:
        """Run fast enhanced depot siting analysis optimized for production performance"""
        data = {
            "num_depots": num_depots,
            "cost_per_km": cost_per_km,
            "depot_fixed_cost": depot_fixed_cost,
            "max_iterations": max_iterations,
            "algorithm": "fast_enhanced",
            "time_per_km": 1.5
        }
        params = {
            "use_time_weighting": use_time_weighting,
            "remove_outliers": remove_outliers,
            "contamination": contamination
        }
        return self._make_request("POST", "/depot/analyze-fast", json=data, params=params)
    
    def analyze_depot_siting_scalable(self, num_depots: int, cost_per_km: float = 0.5, 
                                    depot_fixed_cost: float = 10000, max_iterations: int = 100,
                                    use_time_weighting: bool = True, remove_outliers: bool = True,
                                    contamination: float = 0.02, sampling_size: int = 10000) -> Dict[str, Any]:
        """Run scalable P-Median depot siting analysis for large datasets"""
        data = {
            "num_depots": num_depots,
            "cost_per_km": cost_per_km,
            "depot_fixed_cost": depot_fixed_cost,
            "max_iterations": max_iterations,
            "algorithm": "scalable_pmedian",
            "time_per_km": 1.5
        }
        params = {
            "use_time_weighting": use_time_weighting,
            "remove_outliers": remove_outliers,
            "contamination": contamination,
            "sampling_size": sampling_size
        }
        return self._make_request("POST", "/depot/analyze-scalable", json=data, params=params)
    
    def start_async_optimization(self, num_depots: int, cost_per_km: float = 0.5, 
                               depot_fixed_cost: float = 10000, max_iterations: int = 100,
                               use_time_weighting: bool = True, remove_outliers: bool = True,
                               contamination: float = 0.02, sampling_size: int = 10000) -> Dict[str, Any]:
        """Start asynchronous P-Median optimization for very large datasets"""
        data = {
            "num_depots": num_depots,
            "cost_per_km": cost_per_km,
            "depot_fixed_cost": depot_fixed_cost,
            "max_iterations": max_iterations,
            "algorithm": "async_pmedian",
            "time_per_km": 1.5
        }
        params = {
            "use_time_weighting": use_time_weighting,
            "remove_outliers": remove_outliers,
            "contamination": contamination,
            "sampling_size": sampling_size
        }
        return self._make_request("POST", "/depot/analyze-async", json=data, params=params)
    
    def get_task_status(self, task_id: str) -> Dict[str, Any]:
        """Get the status of an async optimization task"""
        return self._make_request("GET", f"/depot/tasks/{task_id}/status")
    
    def get_task_result(self, task_id: str) -> Dict[str, Any]:
        """Get the result of a completed async optimization task"""
        return self._make_request("GET", f"/depot/tasks/{task_id}/result")
    
    def cancel_task(self, task_id: str) -> Dict[str, Any]:
        """Cancel a running async optimization task"""
        return self._make_request("DELETE", f"/depot/tasks/{task_id}")
    
    def list_tasks(self, limit: int = 20) -> Dict[str, Any]:
        """List recent optimization tasks"""
        params = {"limit": limit}
        return self._make_request("GET", "/depot/tasks", params=params)
    
    def quick_depot_analysis(self, num_depots: int, cost_per_km: float = 0.5) -> Dict[str, Any]:
        """Run quick depot analysis"""
        params = {"num_depots": num_depots, "cost_per_km": cost_per_km}
        return self._make_request("GET", "/depot/quick-analysis", params=params)
    
    def analyze_depot_coverage(self, depot_coordinates: List[tuple]) -> Dict[str, Any]:
        """Analyze coverage for specific depot locations"""
        # Format coordinates as "lat1,lon1;lat2,lon2;..."
        coord_string = ";".join([f"{lat},{lon}" for lat, lon in depot_coordinates])
        params = {"depot_coordinates": coord_string}
        return self._make_request("GET", "/depot/coverage", params=params)
    
    # New warehouse recommendation methods
    def get_warehouse_recommendation(self, method: str = "auto") -> Dict[str, Any]:
        """Get recommended number of warehouses"""
        params = {"method": method}
        return self._make_request("GET", "/depot/warehouse-recommendation", params=params)
    
    # Dataset import methods
    def get_import_status(self) -> Dict[str, Any]:
        """Get current database import status"""
        return self._make_request("GET", "/depot/import-status")
    
    def validate_csv_content(self, csv_content: str) -> Dict[str, Any]:
        """Validate CSV file structure"""
        return self._make_request("POST", "/depot/validate-csv", json={"file_content": csv_content})
    
    def import_csv_dataset(self, csv_content: str, clear_existing: bool = True, batch_size: int = 1000) -> Dict[str, Any]:
        """Import CSV dataset into database"""
        request_data = {
            "file_content": csv_content,
            "clear_existing": clear_existing,
            "batch_size": batch_size
        }
        return self._make_request("POST", "/depot/import-csv", json=request_data)
    
    def clear_all_data(self, confirm: bool = False) -> Dict[str, Any]:
        """Clear all delivery order data"""
        params = {"confirm": confirm}
        return self._make_request("DELETE", "/depot/clear-data", params=params)
    
    # Cities API methods
    def get_cities_analytics(self) -> Dict[str, Any]:
        """Get analytics overview for all cities"""
        return self._make_request("GET", "/cities/analytics/overview")

    # Siting Database Methods
    def create_scenario(self, name: str, description: Optional[str] = None, analysis_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create a new siting scenario"""
        data = {
            "name": name,
            "analysis_params": analysis_params or {}
        }
        if description:
            data["description"] = description
            
        return self._make_request("POST", "/depot/scenarios", json=data)
    
    def create_and_analyze_scenario(self, name: str, description: Optional[str] = None, analysis_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create scenario and run analysis in one call"""
        data = {
            "name": name,
            "analysis_params": analysis_params or {}
        }
        if description:
            data["description"] = description
            
        return self._make_request("POST", "/depot/scenarios/analyze-and-save", json=data)
    
    def list_scenarios(self, limit: int = 100) -> List[Dict[str, Any]]:
        """List all saved scenarios"""
        params = {"limit": limit}
        result = self._make_request("GET", "/depot/scenarios", params=params)
        return result if isinstance(result, list) else []
    
    def get_scenario(self, scenario_id: str, include_results: bool = True) -> Dict[str, Any]:
        """Get a specific scenario by ID"""
        params = {"include_results": include_results}
        return self._make_request("GET", f"/depot/scenarios/{scenario_id}", params=params)
    
    def analyze_existing_scenario(self, scenario_id: str) -> Dict[str, Any]:
        """Run analysis on an existing scenario"""
        return self._make_request("POST", f"/depot/scenarios/{scenario_id}/analyze")
    
    def get_scenario_depots(self, scenario_id: str) -> List[Dict[str, Any]]:
        """Get depot locations for a scenario"""
        result = self._make_request("GET", f"/depot/scenarios/{scenario_id}/depots")
        return result if isinstance(result, list) else []
    
    # Async Optimization Methods
    def create_and_analyze_scenario_async(self, name: str, description: Optional[str] = None, analysis_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create scenario and start async analysis"""
        data = {
            "name": name,
            "analysis_params": analysis_params or {}
        }
        if description:
            data["description"] = description
            
        return self._make_request("POST", "/depot/scenarios/analyze-async", json=data)
    
    def analyze_existing_scenario_async(self, scenario_id: str) -> Dict[str, Any]:
        """Start async analysis on existing scenario"""
        return self._make_request("POST", f"/depot/scenarios/{scenario_id}/analyze-async")
    
    def save_task_to_scenario(self, task_id: str, name: str, description: Optional[str] = None, analysis_params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Save completed async task result to a new scenario"""
        data = {
            "name": name,
            "analysis_params": analysis_params or {}
        }
        if description:
            data["description"] = description
            
        return self._make_request("POST", f"/depot/tasks/{task_id}/save-to-scenario", json=data)

# Initialize API client
@st.cache_resource
def get_api_client():
    """Get cached API client instance - v4 with fixed CSV methods"""
    return DeliveryOptimizationAPI()

@st.cache_resource 
def get_routing_api_client():
    """Get cached routing API client instance"""
    return APIClient()

# Utility functions for data processing
def extract_order_coordinates(orders_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Extract coordinates from orders data for mapping"""
    if not orders_data or "orders" not in orders_data:
        return []
    
    coordinates = []
    for order in orders_data["orders"]:
        coordinates.append({
            "id": order["id"],
            "lat": order["lat"],
            "lon": order["lon"],
            "address": order.get("address", "Unknown"),
            "timestamp": order.get("ts", "Unknown"),
            "weight": order.get("weight"),
            "volume": order.get("volume")
        })
    
    return coordinates

def format_cost(cost: float) -> str:
    """Format cost as currency string"""
    return f"${cost:,.2f}"

def format_distance(distance: float) -> str:
    """Format distance with appropriate units"""
    if distance < 1:
        return f"{distance * 1000:.0f} m"
    else:
        return f"{distance:.2f} km"

def format_percentage(value: float) -> str:
    """Format value as percentage"""
    return f"{value:.1f}%"

def get_depot_colors():
    """Get color palette for depot visualization"""
    return [
        "#FF6B6B",  # Red
        "#4ECDC4",  # Teal
        "#45B7D1",  # Blue
        "#96CEB4",  # Green
        "#FECA57",  # Yellow
        "#FF9FF3",  # Pink
        "#54A0FF",  # Light Blue
        "#5F27CD"   # Purple
    ]

def validate_coordinates(lat: float, lon: float) -> bool:
    """Validate that coordinates are within valid ranges"""
    return -90 <= lat <= 90 and -180 <= lon <= 180
