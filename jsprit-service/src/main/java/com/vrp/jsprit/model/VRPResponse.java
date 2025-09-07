package com.vrp.jsprit.model;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;

public class VRPResponse {
    
    @JsonProperty("job_id")
    private String jobId;
    
    @JsonProperty("status")
    private String status; // PENDING, RUNNING, COMPLETED, FAILED
    
    @JsonProperty("solution")
    private VRPSolution solution;
    
    @JsonProperty("computation_time_ms")
    private Long computationTimeMs;
    
    @JsonProperty("error_message")
    private String errorMessage;
    
    @JsonProperty("metrics")
    private OptimizationMetrics metrics;

    // Constructors
    public VRPResponse() {}

    public VRPResponse(String jobId, String status) {
        this.jobId = jobId;
        this.status = status;
    }

    // Getters and Setters
    public String getJobId() { return jobId; }
    public void setJobId(String jobId) { this.jobId = jobId; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public VRPSolution getSolution() { return solution; }
    public void setSolution(VRPSolution solution) { this.solution = solution; }

    public Long getComputationTimeMs() { return computationTimeMs; }
    public void setComputationTimeMs(Long computationTimeMs) { this.computationTimeMs = computationTimeMs; }

    public String getErrorMessage() { return errorMessage; }
    public void setErrorMessage(String errorMessage) { this.errorMessage = errorMessage; }

    public OptimizationMetrics getMetrics() { return metrics; }
    public void setMetrics(OptimizationMetrics metrics) { this.metrics = metrics; }

    // Inner Classes
    public static class VRPSolution {
        @JsonProperty("routes")
        private List<Route> routes;
        
        @JsonProperty("unassigned_orders")
        private List<String> unassignedOrders;
        
        @JsonProperty("total_cost")
        private Double totalCost;
        
        @JsonProperty("total_distance")
        private Double totalDistance;
        
        @JsonProperty("total_time")
        private Double totalTime;
        
        @JsonProperty("vehicle_utilization")
        private Map<String, VehicleUtilization> vehicleUtilization;

        // Constructors
        public VRPSolution() {}

        // Getters and Setters
        public List<Route> getRoutes() { return routes; }
        public void setRoutes(List<Route> routes) { this.routes = routes; }

        public List<String> getUnassignedOrders() { return unassignedOrders; }
        public void setUnassignedOrders(List<String> unassignedOrders) { this.unassignedOrders = unassignedOrders; }

        public Double getTotalCost() { return totalCost; }
        public void setTotalCost(Double totalCost) { this.totalCost = totalCost; }

        public Double getTotalDistance() { return totalDistance; }
        public void setTotalDistance(Double totalDistance) { this.totalDistance = totalDistance; }

        public Double getTotalTime() { return totalTime; }
        public void setTotalTime(Double totalTime) { this.totalTime = totalTime; }

        public Map<String, VehicleUtilization> getVehicleUtilization() { return vehicleUtilization; }
        public void setVehicleUtilization(Map<String, VehicleUtilization> vehicleUtilization) { this.vehicleUtilization = vehicleUtilization; }
    }

    public static class Route {
        @JsonProperty("vehicle_driver_id")
        private String vehicleDriverId;
        
        @JsonProperty("vehicle_type")
        private String vehicleType;
        
        @JsonProperty("depot_id")
        private String depotId;
        
        @JsonProperty("stops")
        private List<Stop> stops;
        
        @JsonProperty("route_cost")
        private Double routeCost;
        
        @JsonProperty("route_distance")
        private Double routeDistance;
        
        @JsonProperty("route_time")
        private Double routeTime;
        
        @JsonProperty("load_utilization")
        private Map<String, Double> loadUtilization; // percentage utilization per capacity dimension

        // Constructors
        public Route() {
            // Initialize all numeric fields to avoid null pointer exceptions
            this.routeCost = 0.0;
            this.routeDistance = 0.0;
            this.routeTime = 0.0;
        }

        // Getters and Setters
        public String getVehicleDriverId() { return vehicleDriverId; }
        public void setVehicleDriverId(String vehicleDriverId) { this.vehicleDriverId = vehicleDriverId; }

        public String getVehicleType() { return vehicleType; }
        public void setVehicleType(String vehicleType) { this.vehicleType = vehicleType; }

        public String getDepotId() { return depotId; }
        public void setDepotId(String depotId) { this.depotId = depotId; }

        public List<Stop> getStops() { return stops; }
        public void setStops(List<Stop> stops) { this.stops = stops; }

        public Double getRouteCost() { return routeCost != null ? routeCost : 0.0; }
        public void setRouteCost(Double routeCost) { this.routeCost = routeCost; }

        public Double getRouteDistance() { return routeDistance != null ? routeDistance : 0.0; }
        public void setRouteDistance(Double routeDistance) { this.routeDistance = routeDistance; }

        public Double getRouteTime() { return routeTime != null ? routeTime : 0.0; }
        public void setRouteTime(Double routeTime) { this.routeTime = routeTime; }

        public Map<String, Double> getLoadUtilization() { return loadUtilization; }
        public void setLoadUtilization(Map<String, Double> loadUtilization) { this.loadUtilization = loadUtilization; }
    }

    public static class Stop {
        @JsonProperty("order_id")
        private String orderId;
        
        @JsonProperty("location")
        private VRPRequest.Location location;
        
        @JsonProperty("arrival_time")
        private Double arrivalTime;
        
        @JsonProperty("departure_time")
        private Double departureTime;
        
        @JsonProperty("waiting_time")
        private Double waitingTime;
        
        @JsonProperty("service_time")
        private Double serviceTime;
        
        @JsonProperty("cumulative_load")
        private Map<String, Double> cumulativeLoad;

        // Constructors
        public Stop() {}

        // Getters and Setters
        public String getOrderId() { return orderId; }
        public void setOrderId(String orderId) { this.orderId = orderId; }

        public VRPRequest.Location getLocation() { return location; }
        public void setLocation(VRPRequest.Location location) { this.location = location; }

        public Double getArrivalTime() { return arrivalTime; }
        public void setArrivalTime(Double arrivalTime) { this.arrivalTime = arrivalTime; }

        public Double getDepartureTime() { return departureTime; }
        public void setDepartureTime(Double departureTime) { this.departureTime = departureTime; }

        public Double getWaitingTime() { return waitingTime; }
        public void setWaitingTime(Double waitingTime) { this.waitingTime = waitingTime; }

        public Double getServiceTime() { return serviceTime; }
        public void setServiceTime(Double serviceTime) { this.serviceTime = serviceTime; }

        public Map<String, Double> getCumulativeLoad() { return cumulativeLoad; }
        public void setCumulativeLoad(Map<String, Double> cumulativeLoad) { this.cumulativeLoad = cumulativeLoad; }
    }

    public static class VehicleUtilization {
        @JsonProperty("capacity_utilization")
        private Map<String, Double> capacityUtilization; // percentage per dimension
        
        @JsonProperty("time_utilization")
        private Double timeUtilization; // percentage of working hours used
        
        @JsonProperty("distance_covered")
        private Double distanceCovered;

        // Constructors
        public VehicleUtilization() {}

        // Getters and Setters
        public Map<String, Double> getCapacityUtilization() { return capacityUtilization; }
        public void setCapacityUtilization(Map<String, Double> capacityUtilization) { this.capacityUtilization = capacityUtilization; }

        public Double getTimeUtilization() { return timeUtilization; }
        public void setTimeUtilization(Double timeUtilization) { this.timeUtilization = timeUtilization; }

        public Double getDistanceCovered() { return distanceCovered; }
        public void setDistanceCovered(Double distanceCovered) { this.distanceCovered = distanceCovered; }
    }

    public static class OptimizationMetrics {
        @JsonProperty("iterations")
        private Integer iterations;
        
        @JsonProperty("best_solution_iteration")
        private Integer bestSolutionIteration;
        
        @JsonProperty("cost_improvement")
        private Double costImprovement;
        
        @JsonProperty("vehicle_count")
        private Integer vehicleCount;
        
        @JsonProperty("served_orders_count")
        private Integer servedOrdersCount;
        
        @JsonProperty("total_orders_count")
        private Integer totalOrdersCount;

        // Constructors
        public OptimizationMetrics() {}

        // Getters and Setters
        public Integer getIterations() { return iterations; }
        public void setIterations(Integer iterations) { this.iterations = iterations; }

        public Integer getBestSolutionIteration() { return bestSolutionIteration; }
        public void setBestSolutionIteration(Integer bestSolutionIteration) { this.bestSolutionIteration = bestSolutionIteration; }

        public Double getCostImprovement() { return costImprovement; }
        public void setCostImprovement(Double costImprovement) { this.costImprovement = costImprovement; }

        public Integer getVehicleCount() { return vehicleCount; }
        public void setVehicleCount(Integer vehicleCount) { this.vehicleCount = vehicleCount; }

        public Integer getServedOrdersCount() { return servedOrdersCount; }
        public void setServedOrdersCount(Integer servedOrdersCount) { this.servedOrdersCount = servedOrdersCount; }

        public Integer getTotalOrdersCount() { return totalOrdersCount; }
        public void setTotalOrdersCount(Integer totalOrdersCount) { this.totalOrdersCount = totalOrdersCount; }
    }
}
