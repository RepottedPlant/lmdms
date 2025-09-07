package com.vrp.jsprit.service;

import com.graphhopper.jsprit.core.algorithm.VehicleRoutingAlgorithm;
import com.graphhopper.jsprit.core.algorithm.box.Jsprit;
import com.graphhopper.jsprit.core.problem.VehicleRoutingProblem;
import com.graphhopper.jsprit.core.problem.VehicleRoutingProblem.FleetSize;
import com.graphhopper.jsprit.core.problem.job.Service;
import com.graphhopper.jsprit.core.problem.solution.VehicleRoutingProblemSolution;
import com.graphhopper.jsprit.core.problem.solution.route.VehicleRoute;
import com.graphhopper.jsprit.core.problem.solution.route.activity.TourActivity;
import com.graphhopper.jsprit.core.problem.vehicle.VehicleImpl;
import com.graphhopper.jsprit.core.problem.vehicle.VehicleType;
import com.graphhopper.jsprit.core.problem.vehicle.VehicleTypeImpl;
import com.graphhopper.jsprit.core.util.Coordinate;
import com.vrp.jsprit.model.VRPRequest;
import com.vrp.jsprit.model.VRPResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

import java.util.*;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException; // <-- add
import java.util.stream.Collectors;
import java.util.stream.Stream;

@Component
public class VRPOptimizationService {

    private static final Logger logger = LoggerFactory.getLogger(VRPOptimizationService.class);

    private final RedisTemplate<String, Object> redisTemplate;

    public VRPOptimizationService(RedisTemplate<String, Object> redisTemplate) {
        this.redisTemplate = redisTemplate;
    }

    /** Called by controller to persist a PENDING envelope immediately. */
    public void markPending(String jobId) {
        VRPResponse pending = new VRPResponse(jobId, "PENDING");
        // keep PENDING short-lived; the worker will overwrite soon
        redisTemplate.opsForValue().set("vrp_job:" + jobId, pending, 1, TimeUnit.HOURS);
    }

    @Async
    public CompletableFuture<VRPResponse> optimizeAsync(String jobId, VRPRequest request) {
        return CompletableFuture.supplyAsync(() -> {
            updateJobStatus(jobId, "RUNNING");
            long start = System.currentTimeMillis();

            CompletableFuture<Collection<VehicleRoutingProblemSolution>> search = null;
            try {
                VehicleRoutingProblem problem = buildVRPProblem(request);
                VehicleRoutingAlgorithm algorithm = createAlgorithm(problem, request.getOptimizationConfig());

                Integer tl = request.getOptimizationConfig() != null
                        ? request.getOptimizationConfig().getTimeLimitSeconds()
                        : null;
                long timeLimit = (tl != null ? tl : 600); // seconds

                // Run the search in a separate future so we can time-box it
                search = CompletableFuture.supplyAsync(algorithm::searchSolutions);

                Collection<VehicleRoutingProblemSolution> solutions =
                        search.get(timeLimit, TimeUnit.SECONDS);

                VehicleRoutingProblemSolution best =
                        com.graphhopper.jsprit.core.util.Solutions.bestOf(solutions);
                long end = System.currentTimeMillis();

                VRPResponse resp = convertSolutionToResponse(jobId, best, problem, end - start, request);
                cacheResult(jobId, resp);
                return resp;

            } catch (TimeoutException te) {
                if (search != null) {
                    search.cancel(true); // stop background work if still running
                }
                VRPResponse err = new VRPResponse(jobId, "FAILED");
                err.setErrorMessage("TIMEOUT: algorithm did not finish within the allotted time");
                cacheResult(jobId, err);
                return err;

            } catch (Exception e) {
                VRPResponse err = new VRPResponse(jobId, "FAILED");
                err.setErrorMessage(e.getMessage());
                cacheResult(jobId, err);
                return err;
            }
        });
    }

    public VRPResponse getJobStatus(String jobId) {
        VRPResponse cached = (VRPResponse) redisTemplate.opsForValue().get("vrp_job:" + jobId);
        if (cached != null) return cached;

        VRPResponse notFound = new VRPResponse(jobId, "NOT_FOUND");
        notFound.setErrorMessage("Job not found");
        return notFound;
    }

    private VehicleRoutingProblem buildVRPProblem(VRPRequest request) {
        VehicleRoutingProblem.Builder vrpBuilder = VehicleRoutingProblem.Builder.newInstance();

        // Fleet size
        if ("FINITE".equalsIgnoreCase(request.getConstraints().getFleetSizeType())) {
            vrpBuilder.setFleetSize(FleetSize.FINITE);
        } else {
            vrpBuilder.setFleetSize(FleetSize.INFINITE);
        }

        // Vehicle types & vehicles
        Map<String, VehicleType> jspritVehicleTypes = new HashMap<>();
        for (VRPRequest.VehicleType vt : request.getVehicleTypes()) {
            VehicleType jspritType = createJspritVehicleType(vt);
            jspritVehicleTypes.put(vt.getTypeId(), jspritType);

            for (VRPRequest.Depot depot : request.getDepots()) {
                int maxVehicles = (vt.getMaxVehicles() != null)
                        ? vt.getMaxVehicles()
                        : request.getOrders().size(); // fallback

                for (int i = 0; i < maxVehicles; i++) {
                    String vehicleDriverId = vt.getTypeId() + "_" + depot.getId() + "_" + i;

                    VehicleImpl.Builder vb = VehicleImpl.Builder.newInstance(vehicleDriverId)
                            .setStartLocation(convertLocation(depot.getLocation()))
                            .setEndLocation(convertLocation(depot.getLocation()))
                            .setType(jspritType);

                    if (vt.getWorkingHours() != null) {
                        double workingMin = vt.getWorkingHours() * 60.0;
                        vb.setEarliestStart(0).setLatestArrival(workingMin);
                    }

                    vrpBuilder.addVehicle(vb.build());
                }
            }
        }

        // Jobs / services
        for (VRPRequest.Order order : request.getOrders()) {
            Service.Builder sb = Service.Builder.newInstance(order.getId())
                    .setLocation(convertLocation(order.getLocation()));

            if (order.getDemand() != null) {
                for (Map.Entry<String, Double> d : order.getDemand().entrySet()) {
                    sb.addSizeDimension(getDimensionIndex(d.getKey()), d.getValue().intValue());
                }
            }

            if (order.getServiceTime() != null) {
                sb.setServiceTime(order.getServiceTime());
            }

            if (order.getTimeWindows() != null && !order.getTimeWindows().isEmpty()) {
                VRPRequest.TimeWindow tw = order.getTimeWindows().get(0);
                sb.setTimeWindow(
                        com.graphhopper.jsprit.core.problem.solution.route.activity.TimeWindow
                                .newInstance(tw.getStart(), tw.getEnd()));
            }

            vrpBuilder.addJob(sb.build());
        }

        return vrpBuilder.build();
    }

    private VehicleType createJspritVehicleType(VRPRequest.VehicleType vehicleType) {
        VehicleTypeImpl.Builder tb = VehicleTypeImpl.Builder.newInstance(vehicleType.getTypeId());

        if (vehicleType.getCapacity() != null) {
            for (Map.Entry<String, Double> cap : vehicleType.getCapacity().entrySet()) {
                tb.addCapacityDimension(getDimensionIndex(cap.getKey()), cap.getValue().intValue());
            }
        }

        if (vehicleType.getFixedCosts() != null) {
            tb.setFixedCost(vehicleType.getFixedCosts());
        }
        if (vehicleType.getVariableCost() != null) {
            tb.setCostPerDistance(vehicleType.getVariableCost());
        } else {
            tb.setCostPerDistance(1.0);
        }

        return tb.build();
    }

    private VehicleRoutingAlgorithm createAlgorithm(VehicleRoutingProblem problem,
                                                    VRPRequest.OptimizationConfig config) {
        Jsprit.Builder ab = Jsprit.Builder.newInstance(problem);

        if (config != null) {
            if (config.getMaxIterations() != null) {
                ab.setProperty(Jsprit.Parameter.ITERATIONS, config.getMaxIterations().toString());
            }
            if (config.getTimeLimitSeconds() != null) {
                // jsprit may ignore this, but it's harmless; hard timeout is enforced outside
                ab.setProperty("algorithm.maxRuntime", config.getTimeLimitSeconds().toString());
            }
        }

        return ab.buildAlgorithm();
    }

    private VRPResponse convertSolutionToResponse(String jobId,
                                                  VehicleRoutingProblemSolution solution,
                                                  VehicleRoutingProblem problem,
                                                  long computationTime,
                                                  VRPRequest request) {
        try {
            logger.info("Starting solution conversion for job: {}", jobId);

            VRPResponse resp = new VRPResponse(jobId, "COMPLETED");
            resp.setComputationTimeMs(computationTime);

            VRPResponse.VRPSolution sol = new VRPResponse.VRPSolution();

            List<VRPResponse.Route> routes = new ArrayList<>();
            logger.info("Converting {} routes", solution.getRoutes().size());

            for (VehicleRoute r : solution.getRoutes()) {
                if (!r.isEmpty()) {
                    routes.add(convertRoute(r));
                }
            }

            // Compute totals AFTER routes are built (no double counting)
            double totalCost = routes.stream().mapToDouble(rr -> rr.getRouteCost() != null ? rr.getRouteCost() : 0.0).sum();
            double totalDistance = routes.stream().mapToDouble(rr -> rr.getRouteDistance() != null ? rr.getRouteDistance() : 0.0).sum();
            double totalTime = routes.stream().mapToDouble(rr -> rr.getRouteTime() != null ? rr.getRouteTime() : 0.0).sum();

            logger.info("Setting solution totals - Cost: {}, Distance: {}, Time: {}", totalCost, totalDistance, totalTime);

            sol.setRoutes(routes);
            sol.setTotalCost(totalCost);
            sol.setTotalDistance(totalDistance);
            sol.setTotalTime(totalTime);

            // Unassigned
            Set<String> assigned = routes.stream()
                    .flatMap(rt -> (rt.getStops() == null ? Stream.<VRPResponse.Stop>empty() : rt.getStops().stream()))
                    .map(VRPResponse.Stop::getOrderId)
                    .filter(Objects::nonNull)
                    .collect(Collectors.toSet());

            List<String> unassigned = request.getOrders().stream()
                    .map(VRPRequest.Order::getId)
                    .filter(id -> !assigned.contains(id))
                    .collect(Collectors.toList());

            sol.setUnassignedOrders(unassigned);

            // Metrics (basic)
            VRPResponse.OptimizationMetrics metrics = new VRPResponse.OptimizationMetrics();
            metrics.setVehicleCount(routes.size());
            metrics.setServedOrdersCount(assigned.size());
            metrics.setTotalOrdersCount(request.getOrders().size());

            resp.setSolution(sol);
            resp.setMetrics(metrics);
            logger.info("Solution conversion completed successfully for job: {}", jobId);
            return resp;

        } catch (Exception e) {
            logger.error("Error converting solution to response for job: {}", jobId, e);
            VRPResponse error = new VRPResponse(jobId, "FAILED");
            error.setErrorMessage("Solution conversion failed: " + e.getMessage());
            return error;
        }
    }

    private VRPResponse.Route convertRoute(VehicleRoute route) {
        VRPResponse.Route out = new VRPResponse.Route();

        // Vehicle info
        if (route.getVehicle() != null) {
            out.setVehicleDriverId(route.getVehicle().getId());
            if (route.getVehicle().getType() != null) {
                out.setVehicleType(route.getVehicle().getType().getTypeId());
            }
        }

        // Stops
        List<VRPResponse.Stop> stops = new ArrayList<>();
        for (TourActivity activity : route.getTourActivities().getActivities()) {
            if (activity instanceof TourActivity.JobActivity) {
                VRPResponse.Stop stop = new VRPResponse.Stop();
                stop.setOrderId(((TourActivity.JobActivity) activity).getJob().getId());
                stop.setArrivalTime(activity.getArrTime());
                stop.setDepartureTime(activity.getEndTime());
                stop.setServiceTime(activity.getOperationTime());
                if (activity.getLocation() != null && activity.getLocation().getCoordinate() != null) {
                    VRPRequest.Location loc = new VRPRequest.Location();
                    loc.setX(activity.getLocation().getCoordinate().getX());
                    loc.setY(activity.getLocation().getCoordinate().getY());
                    stop.setLocation(loc);
                }
                stops.add(stop);
            }
        }
        out.setStops(stops);

        // Distance & cost
        double distanceM = calculateRouteDistance(route);
        out.setRouteDistance(distanceM);
        out.setRouteCost(calculateRouteCost(route));

        // Time: prefer jsprit start/end; else fallback based on distance & service time
        Double jspritTime = null;
        if (route.getStart() != null && route.getEnd() != null) {
            jspritTime = route.getEnd().getEndTime() - route.getStart().getEndTime();
        }
        double fallbackSeconds = calculateRouteTimeSeconds(route);
        out.setRouteTime((jspritTime != null && jspritTime > 0.0) ? jspritTime : fallbackSeconds);

        return out;
    }

    private Double calculateRouteCost(VehicleRoute route) {
        try {
            if (route != null) {
                int stops = route.getTourActivities().getActivities().size();
                Double dist = calculateRouteDistance(route); // meters
                // Example cost model (tune/replace with your real cost model):
                double base = 50.0;
                double perMeter = 0.0005; // 0.5 per km
                double perStop = 25.0;
                return base + (dist * perMeter) + (stops * perStop);
            }
        } catch (Exception e) {
            logger.warn("Could not calculate route cost, using default: {}", e.getMessage());
        }
        return 100.0;
    }

    private static final double EARTH_RADIUS_M = 6371000.0; // meters

    private Double calculateRouteDistance(VehicleRoute route) {
        try {
            if (route == null) return 0.0;

            List<TourActivity> acts = new ArrayList<>();
            if (route.getStart() != null) acts.add(route.getStart());
            acts.addAll(route.getTourActivities().getActivities());
            if (route.getEnd() != null) acts.add(route.getEnd());

            double meters = 0.0;
            for (int i = 0; i < acts.size() - 1; i++) {
                TourActivity a = acts.get(i);
                TourActivity b = acts.get(i + 1);
                if (a == null || b == null || a.getLocation() == null || b.getLocation() == null) continue;

                // jsprit Location.newInstance(lat, lng) stores (x=lat, y=lng)
                double lat1 = a.getLocation().getCoordinate().getX();
                double lon1 = a.getLocation().getCoordinate().getY();
                double lat2 = b.getLocation().getCoordinate().getX();
                double lon2 = b.getLocation().getCoordinate().getY();

                double dLat = Math.toRadians(lat2 - lat1);
                double dLon = Math.toRadians(lon2 - lon1);
                double rLat1 = Math.toRadians(lat1);
                double rLat2 = Math.toRadians(lat2);

                double sinH = Math.sin(dLat / 2) * Math.sin(dLat / 2)
                        + Math.cos(rLat1) * Math.cos(rLat2) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
                double c = 2 * Math.atan2(Math.sqrt(sinH), Math.sqrt(1 - sinH));
                meters += EARTH_RADIUS_M * c;
            }
            return meters;
        } catch (Exception e) {
            logger.warn("Could not calculate route distance, using default: {}", e.getMessage());
            return 0.0;
        }
    }

    private static final double DEFAULT_SPEED_M_S = 30000.0 / 3600.0; // 30 km/h

    private Double calculateRouteTimeSeconds(VehicleRoute route) {
        double distM = calculateRouteDistance(route);
        double travelSeconds = distM / DEFAULT_SPEED_M_S;

        double serviceSeconds = 0.0;
        for (TourActivity act : route.getTourActivities().getActivities()) {
            Double op = act.getOperationTime();
            serviceSeconds += (op != null ? op : 0.0);
        }
        return travelSeconds + serviceSeconds;
    }

    private com.graphhopper.jsprit.core.problem.Location convertLocation(VRPRequest.Location location) {
        if (location.getLatitude() != null && location.getLongitude() != null) {
            return com.graphhopper.jsprit.core.problem.Location.newInstance(
                    location.getLatitude(), location.getLongitude());
        } else if (location.getX() != null && location.getY() != null) {
            return com.graphhopper.jsprit.core.problem.Location.Builder.newInstance()
                    .setCoordinate(Coordinate.newInstance(location.getX(), location.getY()))
                    .build();
        } else {
            throw new IllegalArgumentException("Location must have either lat/lng or x/y coordinates");
        }
    }

    private int getDimensionIndex(String name) {
        switch (name.toLowerCase()) {
            case "weight": return 0;
            case "volume": return 1;
            case "orders": return 2;
            default: return 0; // default to weight
        }
    }

    private void updateJobStatus(String jobId, String status) {
        VRPResponse statusUpdate = new VRPResponse(jobId, status);
        redisTemplate.opsForValue().set("vrp_job:" + jobId, statusUpdate, 1, TimeUnit.HOURS);
    }

    private void cacheResult(String jobId, VRPResponse response) {
        redisTemplate.opsForValue().set("vrp_job:" + jobId, response, 24, TimeUnit.HOURS);
    }
}
