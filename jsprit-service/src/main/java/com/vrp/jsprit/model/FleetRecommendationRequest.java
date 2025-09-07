package com.vrp.jsprit.model;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;

public class FleetRecommendationRequest {
    
    @JsonProperty("orders")
    private List<OrderProfile> orders;
    
    @JsonProperty("available_vehicle_types")
    private List<VehicleTypeSpec> availableVehicleTypes;
    
    @JsonProperty("depot_locations")
    private List<VRPRequest.Depot> depotLocations;
    
    @JsonProperty("operational_constraints")
    private OperationalConstraints operationalConstraints;
    
    @JsonProperty("optimization_objective")
    private String optimizationObjective = "MINIMIZE_COST"; // MINIMIZE_COST, MINIMIZE_VEHICLES, MINIMIZE_TIME

    // Constructors
    public FleetRecommendationRequest() {}

    // Getters and Setters
    public List<OrderProfile> getOrders() { return orders; }
    public void setOrders(List<OrderProfile> orders) { this.orders = orders; }

    public List<VehicleTypeSpec> getAvailableVehicleTypes() { return availableVehicleTypes; }
    public void setAvailableVehicleTypes(List<VehicleTypeSpec> availableVehicleTypes) { this.availableVehicleTypes = availableVehicleTypes; }

    public List<VRPRequest.Depot> getDepotLocations() { return depotLocations; }
    public void setDepotLocations(List<VRPRequest.Depot> depotLocations) { this.depotLocations = depotLocations; }

    public OperationalConstraints getOperationalConstraints() { return operationalConstraints; }
    public void setOperationalConstraints(OperationalConstraints operationalConstraints) { this.operationalConstraints = operationalConstraints; }

    public String getOptimizationObjective() { return optimizationObjective; }
    public void setOptimizationObjective(String optimizationObjective) { this.optimizationObjective = optimizationObjective; }

    // Inner Classes
    public static class OrderProfile {
        @JsonProperty("id")
        private String id;
        
        @JsonProperty("location")
        private VRPRequest.Location location;
        
        @JsonProperty("demand")
        private Map<String, Double> demand;
        
        @JsonProperty("time_windows")
        private List<VRPRequest.TimeWindow> timeWindows;
        
        @JsonProperty("priority")
        private Integer priority = 1; // 1-5, higher is more important
        
        @JsonProperty("service_time")
        private Double serviceTime = 5.0;

        // Constructors
        public OrderProfile() {}

        // Getters and Setters
        public String getId() { return id; }
        public void setId(String id) { this.id = id; }

        public VRPRequest.Location getLocation() { return location; }
        public void setLocation(VRPRequest.Location location) { this.location = location; }

        public Map<String, Double> getDemand() { return demand; }
        public void setDemand(Map<String, Double> demand) { this.demand = demand; }

        public List<VRPRequest.TimeWindow> getTimeWindows() { return timeWindows; }
        public void setTimeWindows(List<VRPRequest.TimeWindow> timeWindows) { this.timeWindows = timeWindows; }

        public Integer getPriority() { return priority; }
        public void setPriority(Integer priority) { this.priority = priority; }

        public Double getServiceTime() { return serviceTime; }
        public void setServiceTime(Double serviceTime) { this.serviceTime = serviceTime; }
    }

    public static class VehicleTypeSpec {
        @JsonProperty("type_id")
        private String typeId;
        
        @JsonProperty("capacity")
        private Map<String, Double> capacity;
        
        @JsonProperty("fixed_cost_per_day")
        private Double fixedCostPerDay;
        
        @JsonProperty("variable_cost_per_km")
        private Double variableCostPerKm;
        
        @JsonProperty("fuel_cost_per_km")
        private Double fuelCostPerKm;
        
        @JsonProperty("driver_cost_per_hour")
        private Double driverCostPerHour;
        
        @JsonProperty("availability")
        private Integer availability; // How many of this type are available
        
        @JsonProperty("max_working_hours")
        private Double maxWorkingHours = 8.0;
        
        @JsonProperty("average_speed_kmh")
        private Double averageSpeedKmh = 40.0;

        // Constructors
        public VehicleTypeSpec() {}

        // Getters and Setters
        public String getTypeId() { return typeId; }
        public void setTypeId(String typeId) { this.typeId = typeId; }

        public Map<String, Double> getCapacity() { return capacity; }
        public void setCapacity(Map<String, Double> capacity) { this.capacity = capacity; }

        public Double getFixedCostPerDay() { return fixedCostPerDay; }
        public void setFixedCostPerDay(Double fixedCostPerDay) { this.fixedCostPerDay = fixedCostPerDay; }

        public Double getVariableCostPerKm() { return variableCostPerKm; }
        public void setVariableCostPerKm(Double variableCostPerKm) { this.variableCostPerKm = variableCostPerKm; }

        public Double getFuelCostPerKm() { return fuelCostPerKm; }
        public void setFuelCostPerKm(Double fuelCostPerKm) { this.fuelCostPerKm = fuelCostPerKm; }

        public Double getDriverCostPerHour() { return driverCostPerHour; }
        public void setDriverCostPerHour(Double driverCostPerHour) { this.driverCostPerHour = driverCostPerHour; }

        public Integer getAvailability() { return availability; }
        public void setAvailability(Integer availability) { this.availability = availability; }

        public Double getMaxWorkingHours() { return maxWorkingHours; }
        public void setMaxWorkingHours(Double maxWorkingHours) { this.maxWorkingHours = maxWorkingHours; }

        public Double getAverageSpeedKmh() { return averageSpeedKmh; }
        public void setAverageSpeedKmh(Double averageSpeedKmh) { this.averageSpeedKmh = averageSpeedKmh; }
    }

    public static class OperationalConstraints {
        @JsonProperty("max_route_duration_hours")
        private Double maxRouteDurationHours = 8.0;
        
        @JsonProperty("max_distance_per_route_km")
        private Double maxDistancePerRouteKm;
        
        @JsonProperty("break_duration_minutes")
        private Double breakDurationMinutes = 30.0;
        
        @JsonProperty("break_after_hours")
        private Double breakAfterHours = 4.0;
        
        @JsonProperty("depot_opening_hours")
        private List<VRPRequest.TimeWindow> depotOpeningHours;
        
        @JsonProperty("overtime_cost_multiplier")
        private Double overtimeCostMultiplier = 1.5;

        // Constructors
        public OperationalConstraints() {}

        // Getters and Setters
        public Double getMaxRouteDurationHours() { return maxRouteDurationHours; }
        public void setMaxRouteDurationHours(Double maxRouteDurationHours) { this.maxRouteDurationHours = maxRouteDurationHours; }

        public Double getMaxDistancePerRouteKm() { return maxDistancePerRouteKm; }
        public void setMaxDistancePerRouteKm(Double maxDistancePerRouteKm) { this.maxDistancePerRouteKm = maxDistancePerRouteKm; }

        public Double getBreakDurationMinutes() { return breakDurationMinutes; }
        public void setBreakDurationMinutes(Double breakDurationMinutes) { this.breakDurationMinutes = breakDurationMinutes; }

        public Double getBreakAfterHours() { return breakAfterHours; }
        public void setBreakAfterHours(Double breakAfterHours) { this.breakAfterHours = breakAfterHours; }

        public List<VRPRequest.TimeWindow> getDepotOpeningHours() { return depotOpeningHours; }
        public void setDepotOpeningHours(List<VRPRequest.TimeWindow> depotOpeningHours) { this.depotOpeningHours = depotOpeningHours; }

        public Double getOvertimeCostMultiplier() { return overtimeCostMultiplier; }
        public void setOvertimeCostMultiplier(Double overtimeCostMultiplier) { this.overtimeCostMultiplier = overtimeCostMultiplier; }
    }
}
