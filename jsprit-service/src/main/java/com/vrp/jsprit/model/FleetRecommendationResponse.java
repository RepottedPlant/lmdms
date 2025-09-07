package com.vrp.jsprit.model;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;
import java.util.Map;

public class FleetRecommendationResponse {
    
    @JsonProperty("job_id")
    private String jobId;
    
    @JsonProperty("status")
    private String status;
    
    @JsonProperty("recommendations")
    private List<FleetRecommendation> recommendations;
    
    @JsonProperty("analysis")
    private FleetAnalysis analysis;
    
    @JsonProperty("computation_time_ms")
    private Long computationTimeMs;
    
    @JsonProperty("error_message")
    private String errorMessage;

    // Constructors
    public FleetRecommendationResponse() {}

    public FleetRecommendationResponse(String jobId, String status) {
        this.jobId = jobId;
        this.status = status;
    }

    // Getters and Setters
    public String getJobId() { return jobId; }
    public void setJobId(String jobId) { this.jobId = jobId; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public List<FleetRecommendation> getRecommendations() { return recommendations; }
    public void setRecommendations(List<FleetRecommendation> recommendations) { this.recommendations = recommendations; }

    public FleetAnalysis getAnalysis() { return analysis; }
    public void setAnalysis(FleetAnalysis analysis) { this.analysis = analysis; }

    public Long getComputationTimeMs() { return computationTimeMs; }
    public void setComputationTimeMs(Long computationTimeMs) { this.computationTimeMs = computationTimeMs; }

    public String getErrorMessage() { return errorMessage; }
    public void setErrorMessage(String errorMessage) { this.errorMessage = errorMessage; }

    // Inner Classes
    public static class FleetRecommendation {
        @JsonProperty("scenario_name")
        private String scenarioName;
        
        @JsonProperty("vehicle_composition")
        private List<VehicleRecommendation> vehicleComposition;
        
        @JsonProperty("total_cost")
        private Double totalCost;
        
        @JsonProperty("cost_breakdown")
        private CostBreakdown costBreakdown;
        
        @JsonProperty("performance_metrics")
        private PerformanceMetrics performanceMetrics;
        
        @JsonProperty("feasibility_score")
        private Double feasibilityScore; // 0-100
        
        @JsonProperty("recommendation_reason")
        private String recommendationReason;

        // Constructors
        public FleetRecommendation() {}

        // Getters and Setters
        public String getScenarioName() { return scenarioName; }
        public void setScenarioName(String scenarioName) { this.scenarioName = scenarioName; }

        public List<VehicleRecommendation> getVehicleComposition() { return vehicleComposition; }
        public void setVehicleComposition(List<VehicleRecommendation> vehicleComposition) { this.vehicleComposition = vehicleComposition; }

        public Double getTotalCost() { return totalCost; }
        public void setTotalCost(Double totalCost) { this.totalCost = totalCost; }

        public CostBreakdown getCostBreakdown() { return costBreakdown; }
        public void setCostBreakdown(CostBreakdown costBreakdown) { this.costBreakdown = costBreakdown; }

        public PerformanceMetrics getPerformanceMetrics() { return performanceMetrics; }
        public void setPerformanceMetrics(PerformanceMetrics performanceMetrics) { this.performanceMetrics = performanceMetrics; }

        public Double getFeasibilityScore() { return feasibilityScore; }
        public void setFeasibilityScore(Double feasibilityScore) { this.feasibilityScore = feasibilityScore; }

        public String getRecommendationReason() { return recommendationReason; }
        public void setRecommendationReason(String recommendationReason) { this.recommendationReason = recommendationReason; }
    }

    public static class VehicleRecommendation {
        @JsonProperty("vehicle_type_id")
        private String vehicleTypeId;
        
        @JsonProperty("recommended_count")
        private Integer recommendedCount;
        
        @JsonProperty("utilization_rate")
        private Double utilizationRate; // 0-100%
        
        @JsonProperty("capacity_utilization")
        private Map<String, Double> capacityUtilization;
        
        @JsonProperty("time_utilization")
        private Double timeUtilization;
        
        @JsonProperty("cost_contribution")
        private Double costContribution;

        // Constructors
        public VehicleRecommendation() {}

        // Getters and Setters
        public String getVehicleTypeId() { return vehicleTypeId; }
        public void setVehicleTypeId(String vehicleTypeId) { this.vehicleTypeId = vehicleTypeId; }

        public Integer getRecommendedCount() { return recommendedCount; }
        public void setRecommendedCount(Integer recommendedCount) { this.recommendedCount = recommendedCount; }

        public Double getUtilizationRate() { return utilizationRate; }
        public void setUtilizationRate(Double utilizationRate) { this.utilizationRate = utilizationRate; }

        public Map<String, Double> getCapacityUtilization() { return capacityUtilization; }
        public void setCapacityUtilization(Map<String, Double> capacityUtilization) { this.capacityUtilization = capacityUtilization; }

        public Double getTimeUtilization() { return timeUtilization; }
        public void setTimeUtilization(Double timeUtilization) { this.timeUtilization = timeUtilization; }

        public Double getCostContribution() { return costContribution; }
        public void setCostContribution(Double costContribution) { this.costContribution = costContribution; }
    }

    public static class CostBreakdown {
        @JsonProperty("fixed_costs")
        private Double fixedCosts;
        
        @JsonProperty("variable_costs")
        private Double variableCosts;
        
        @JsonProperty("fuel_costs")
        private Double fuelCosts;
        
        @JsonProperty("driver_costs")
        private Double driverCosts;
        
        @JsonProperty("overtime_costs")
        private Double overtimeCosts;

        // Constructors
        public CostBreakdown() {}

        // Getters and Setters
        public Double getFixedCosts() { return fixedCosts; }
        public void setFixedCosts(Double fixedCosts) { this.fixedCosts = fixedCosts; }

        public Double getVariableCosts() { return variableCosts; }
        public void setVariableCosts(Double variableCosts) { this.variableCosts = variableCosts; }

        public Double getFuelCosts() { return fuelCosts; }
        public void setFuelCosts(Double fuelCosts) { this.fuelCosts = fuelCosts; }

        public Double getDriverCosts() { return driverCosts; }
        public void setDriverCosts(Double driverCosts) { this.driverCosts = driverCosts; }

        public Double getOvertimeCosts() { return overtimeCosts; }
        public void setOvertimeCosts(Double overtimeCosts) { this.overtimeCosts = overtimeCosts; }
    }

    public static class PerformanceMetrics {
        @JsonProperty("total_orders_served")
        private Integer totalOrdersServed;
        
        @JsonProperty("total_orders_requested")
        private Integer totalOrdersRequested;
        
        @JsonProperty("service_rate")
        private Double serviceRate; // percentage
        
        @JsonProperty("total_distance_km")
        private Double totalDistanceKm;
        
        @JsonProperty("total_driving_time_hours")
        private Double totalDrivingTimeHours;
        
        @JsonProperty("average_route_efficiency")
        private Double averageRouteEfficiency;
        
        @JsonProperty("on_time_delivery_rate")
        private Double onTimeDeliveryRate;

        // Constructors
        public PerformanceMetrics() {}

        // Getters and Setters
        public Integer getTotalOrdersServed() { return totalOrdersServed; }
        public void setTotalOrdersServed(Integer totalOrdersServed) { this.totalOrdersServed = totalOrdersServed; }

        public Integer getTotalOrdersRequested() { return totalOrdersRequested; }
        public void setTotalOrdersRequested(Integer totalOrdersRequested) { this.totalOrdersRequested = totalOrdersRequested; }

        public Double getServiceRate() { return serviceRate; }
        public void setServiceRate(Double serviceRate) { this.serviceRate = serviceRate; }

        public Double getTotalDistanceKm() { return totalDistanceKm; }
        public void setTotalDistanceKm(Double totalDistanceKm) { this.totalDistanceKm = totalDistanceKm; }

        public Double getTotalDrivingTimeHours() { return totalDrivingTimeHours; }
        public void setTotalDrivingTimeHours(Double totalDrivingTimeHours) { this.totalDrivingTimeHours = totalDrivingTimeHours; }

        public Double getAverageRouteEfficiency() { return averageRouteEfficiency; }
        public void setAverageRouteEfficiency(Double averageRouteEfficiency) { this.averageRouteEfficiency = averageRouteEfficiency; }

        public Double getOnTimeDeliveryRate() { return onTimeDeliveryRate; }
        public void setOnTimeDeliveryRate(Double onTimeDeliveryRate) { this.onTimeDeliveryRate = onTimeDeliveryRate; }
    }

    public static class FleetAnalysis {
        @JsonProperty("demand_analysis")
        private DemandAnalysis demandAnalysis;
        
        @JsonProperty("capacity_requirements")
        private Map<String, Double> capacityRequirements;
        
        @JsonProperty("time_constraints_analysis")
        private TimeConstraintsAnalysis timeConstraintsAnalysis;
        
        @JsonProperty("geographical_distribution")
        private GeographicalAnalysis geographicalDistribution;

        // Constructors
        public FleetAnalysis() {}

        // Getters and Setters
        public DemandAnalysis getDemandAnalysis() { return demandAnalysis; }
        public void setDemandAnalysis(DemandAnalysis demandAnalysis) { this.demandAnalysis = demandAnalysis; }

        public Map<String, Double> getCapacityRequirements() { return capacityRequirements; }
        public void setCapacityRequirements(Map<String, Double> capacityRequirements) { this.capacityRequirements = capacityRequirements; }

        public TimeConstraintsAnalysis getTimeConstraintsAnalysis() { return timeConstraintsAnalysis; }
        public void setTimeConstraintsAnalysis(TimeConstraintsAnalysis timeConstraintsAnalysis) { this.timeConstraintsAnalysis = timeConstraintsAnalysis; }

        public GeographicalAnalysis getGeographicalDistribution() { return geographicalDistribution; }
        public void setGeographicalDistribution(GeographicalAnalysis geographicalDistribution) { this.geographicalDistribution = geographicalDistribution; }
    }

    public static class DemandAnalysis {
        @JsonProperty("peak_demand_period")
        private String peakDemandPeriod;
        
        @JsonProperty("demand_variation_coefficient")
        private Double demandVariationCoefficient;
        
        @JsonProperty("high_priority_orders_percentage")
        private Double highPriorityOrdersPercentage;

        // Constructors
        public DemandAnalysis() {}

        // Getters and Setters
        public String getPeakDemandPeriod() { return peakDemandPeriod; }
        public void setPeakDemandPeriod(String peakDemandPeriod) { this.peakDemandPeriod = peakDemandPeriod; }

        public Double getDemandVariationCoefficient() { return demandVariationCoefficient; }
        public void setDemandVariationCoefficient(Double demandVariationCoefficient) { this.demandVariationCoefficient = demandVariationCoefficient; }

        public Double getHighPriorityOrdersPercentage() { return highPriorityOrdersPercentage; }
        public void setHighPriorityOrdersPercentage(Double highPriorityOrdersPercentage) { this.highPriorityOrdersPercentage = highPriorityOrdersPercentage; }
    }

    public static class TimeConstraintsAnalysis {
        @JsonProperty("tight_time_windows_percentage")
        private Double tightTimeWindowsPercentage;
        
        @JsonProperty("average_service_time")
        private Double averageServiceTime;
        
        @JsonProperty("time_criticality_score")
        private Double timeCriticalityScore;

        // Constructors
        public TimeConstraintsAnalysis() {}

        // Getters and Setters
        public Double getTightTimeWindowsPercentage() { return tightTimeWindowsPercentage; }
        public void setTightTimeWindowsPercentage(Double tightTimeWindowsPercentage) { this.tightTimeWindowsPercentage = tightTimeWindowsPercentage; }

        public Double getAverageServiceTime() { return averageServiceTime; }
        public void setAverageServiceTime(Double averageServiceTime) { this.averageServiceTime = averageServiceTime; }

        public Double getTimeCriticalityScore() { return timeCriticalityScore; }
        public void setTimeCriticalityScore(Double timeCriticalityScore) { this.timeCriticalityScore = timeCriticalityScore; }
    }

    public static class GeographicalAnalysis {
        @JsonProperty("average_distance_from_depot_km")
        private Double averageDistanceFromDepotKm;
        
        @JsonProperty("geographical_spread_score")
        private Double geographicalSpreadScore;
        
        @JsonProperty("clustering_coefficient")
        private Double clusteringCoefficient;

        // Constructors
        public GeographicalAnalysis() {}

        // Getters and Setters
        public Double getAverageDistanceFromDepotKm() { return averageDistanceFromDepotKm; }
        public void setAverageDistanceFromDepotKm(Double averageDistanceFromDepotKm) { this.averageDistanceFromDepotKm = averageDistanceFromDepotKm; }

        public Double getGeographicalSpreadScore() { return geographicalSpreadScore; }
        public void setGeographicalSpreadScore(Double geographicalSpreadScore) { this.geographicalSpreadScore = geographicalSpreadScore; }

        public Double getClusteringCoefficient() { return clusteringCoefficient; }
        public void setClusteringCoefficient(Double clusteringCoefficient) { this.clusteringCoefficient = clusteringCoefficient; }
    }
}
