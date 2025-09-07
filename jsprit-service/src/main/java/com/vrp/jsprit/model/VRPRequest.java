package com.vrp.jsprit.model;

import com.fasterxml.jackson.annotation.JsonProperty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;

import java.util.List;
import java.util.Map;

public class VRPRequest {
    
    @NotNull
    @JsonProperty("orders")
    private List<Order> orders;
    
    @NotNull
    @JsonProperty("depots")
    private List<Depot> depots;
    
    @NotNull
    @JsonProperty("vehicle_types")
    private List<VehicleType> vehicleTypes;
    
    @JsonProperty("constraints")
    private VRPConstraints constraints;
    
    @JsonProperty("optimization_config")
    private OptimizationConfig optimizationConfig;

    // Constructors
    public VRPRequest() {}

    public VRPRequest(List<Order> orders, List<Depot> depots, List<VehicleType> vehicleTypes) {
        this.orders = orders;
        this.depots = depots;
        this.vehicleTypes = vehicleTypes;
        this.constraints = new VRPConstraints();
        this.optimizationConfig = new OptimizationConfig();
    }

    // Getters and Setters
    public List<Order> getOrders() { return orders; }
    public void setOrders(List<Order> orders) { this.orders = orders; }

    public List<Depot> getDepots() { return depots; }
    public void setDepots(List<Depot> depots) { this.depots = depots; }

    public List<VehicleType> getVehicleTypes() { return vehicleTypes; }
    public void setVehicleTypes(List<VehicleType> vehicleTypes) { this.vehicleTypes = vehicleTypes; }

    public VRPConstraints getConstraints() { return constraints; }
    public void setConstraints(VRPConstraints constraints) { this.constraints = constraints; }

    public OptimizationConfig getOptimizationConfig() { return optimizationConfig; }
    public void setOptimizationConfig(OptimizationConfig optimizationConfig) { this.optimizationConfig = optimizationConfig; }

    // Inner Classes
    public static class Order {
        @NotNull
        @JsonProperty("id")
        private String id;
        
        @NotNull
        @JsonProperty("location")
        private Location location;
        
        @JsonProperty("demand")
        private Map<String, Double> demand; // e.g., {"weight": 10.5, "volume": 0.5}
        
        @JsonProperty("time_windows")
        private List<TimeWindow> timeWindows;
        
        @JsonProperty("service_time")
        private Double serviceTime = 5.0; // minutes

        // Constructors
        public Order() {}
        
        public Order(String id, Location location, Map<String, Double> demand) {
            this.id = id;
            this.location = location;
            this.demand = demand;
        }

        // Getters and Setters
        public String getId() { return id; }
        public void setId(String id) { this.id = id; }

        public Location getLocation() { return location; }
        public void setLocation(Location location) { this.location = location; }

        public Map<String, Double> getDemand() { return demand; }
        public void setDemand(Map<String, Double> demand) { this.demand = demand; }

        public List<TimeWindow> getTimeWindows() { return timeWindows; }
        public void setTimeWindows(List<TimeWindow> timeWindows) { this.timeWindows = timeWindows; }

        public Double getServiceTime() { return serviceTime; }
        public void setServiceTime(Double serviceTime) { this.serviceTime = serviceTime; }
    }

    public static class Depot {
        @NotNull
        @JsonProperty("id")
        private String id;
        
        @NotNull
        @JsonProperty("location")
        private Location location;

        // Constructors
        public Depot() {}
        
        public Depot(String id, Location location) {
            this.id = id;
            this.location = location;
        }

        // Getters and Setters
        public String getId() { return id; }
        public void setId(String id) { this.id = id; }

        public Location getLocation() { return location; }
        public void setLocation(Location location) { this.location = location; }
    }

    public static class VehicleType {
        @NotNull
        @JsonProperty("type_id")
        private String typeId;
        
        @JsonProperty("capacity")
        private Map<String, Double> capacity; // e.g., {"weight": 1500, "volume": 8.0, "orders": 25}
        
        @JsonProperty("fixed_cost")
        private Double fixedCost = 0.0;
        
        @JsonProperty("variable_cost")
        private Double variableCost = 1.0;
        
        @JsonProperty("max_vehicles")
        private Integer maxVehicles;
        
        @JsonProperty("working_hours")
        private Double workingHours = 8.0; // hours

        // Constructors
        public VehicleType() {}
        
        public VehicleType(String typeId, Map<String, Double> capacity, Double fixedCost, Double variableCost) {
            this.typeId = typeId;
            this.capacity = capacity;
            this.fixedCost = fixedCost;
            this.variableCost = variableCost;
        }

        // Getters and Setters
        public String getTypeId() { return typeId; }
        public void setTypeId(String typeId) { this.typeId = typeId; }

        public Map<String, Double> getCapacity() { return capacity; }
        public void setCapacity(Map<String, Double> capacity) { this.capacity = capacity; }

        public Double getFixedCosts() { return fixedCost; }
        public void setFixedCost(Double fixedCost) { this.fixedCost = fixedCost; }

        public Double getVariableCost() { return variableCost; }
        public void setVariableCost(Double variableCost) { this.variableCost = variableCost; }

        public Integer getMaxVehicles() { return maxVehicles; }
        public void setMaxVehicles(Integer maxVehicles) { this.maxVehicles = maxVehicles; }

        public Double getWorkingHours() { return workingHours; }
        public void setWorkingHours(Double workingHours) { this.workingHours = workingHours; }
    }

    public static class Location {
        @JsonProperty("lat")
        private Double latitude;
        
        @JsonProperty("lng")
        private Double longitude;
        
        @JsonProperty("x")
        private Double x;
        
        @JsonProperty("y")
        private Double y;

        // Constructors
        public Location() {}
        
        public Location(Double latitude, Double longitude) {
            this.latitude = latitude;
            this.longitude = longitude;
        }
        
        public Location(Double x, Double y, boolean isCartesian) {
            this.x = x;
            this.y = y;
        }

        // Getters and Setters
        public Double getLatitude() { return latitude; }
        public void setLatitude(Double latitude) { this.latitude = latitude; }

        public Double getLongitude() { return longitude; }
        public void setLongitude(Double longitude) { this.longitude = longitude; }

        public Double getX() { return x; }
        public void setX(Double x) { this.x = x; }

        public Double getY() { return y; }
        public void setY(Double y) { this.y = y; }
    }

    public static class TimeWindow {
        @JsonProperty("start")
        private Double start; // minutes from start of day
        
        @JsonProperty("end")
        private Double end; // minutes from start of day

        // Constructors
        public TimeWindow() {}
        
        public TimeWindow(Double start, Double end) {
            this.start = start;
            this.end = end;
        }

        // Getters and Setters
        public Double getStart() { return start; }
        public void setStart(Double start) { this.start = start; }

        public Double getEnd() { return end; }
        public void setEnd(Double end) { this.end = end; }
    }

    public static class VRPConstraints {
        @JsonProperty("max_route_time")
        private Double maxRouteTime = 480.0; // 8 hours in minutes
        
        @JsonProperty("fleet_size_type")
        private String fleetSizeType = "FINITE"; // INFINITE or FINITE

        // Constructors
        public VRPConstraints() {}

        // Getters and Setters
        public Double getMaxRouteTime() { return maxRouteTime; }
        public void setMaxRouteTime(Double maxRouteTime) { this.maxRouteTime = maxRouteTime; }

        public String getFleetSizeType() { return fleetSizeType; }
        public void setFleetSizeType(String fleetSizeType) { this.fleetSizeType = fleetSizeType; }
    }

    public static class OptimizationConfig {
        @JsonProperty("max_iterations")
        private Integer maxIterations = 2000;
        
        @JsonProperty("time_limit_seconds")
        private Integer timeLimitSeconds = 600;
        
        @JsonProperty("consider_fixed_costs")
        private Boolean considerFixedCosts = true;

        // Constructors
        public OptimizationConfig() {}

        // Getters and Setters
        public Integer getMaxIterations() { return maxIterations; }
        public void setMaxIterations(Integer maxIterations) { this.maxIterations = maxIterations; }

        public Integer getTimeLimitSeconds() { return timeLimitSeconds; }
        public void setTimeLimitSeconds(Integer timeLimitSeconds) { this.timeLimitSeconds = timeLimitSeconds; }

        public Boolean getConsiderFixedCosts() { return considerFixedCosts; }
        public void setConsiderFixedCosts(Boolean considerFixedCosts) { this.considerFixedCosts = considerFixedCosts; }
    }
}
