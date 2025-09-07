package com.vrp.jsprit.controller;

import com.vrp.jsprit.model.VRPRequest;
import com.vrp.jsprit.model.VRPResponse;
import com.vrp.jsprit.service.VRPOptimizationService;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.UUID;
import java.util.concurrent.CompletableFuture;

@RestController
@RequestMapping("/api/v1/vrp")
@CrossOrigin(origins = "*", maxAge = 3600)
public class VRPController {
    
    private final VRPOptimizationService optimizationService;
    
    public VRPController(VRPOptimizationService optimizationService) {
        this.optimizationService = optimizationService;
    }

    @PostMapping("/optimize")
    public ResponseEntity<VRPResponse> optimizeVRP(@Valid @RequestBody VRPRequest request) {
        // Generate unique job ID
        String jobId = UUID.randomUUID().toString();
        
        // Persist PENDING immediately
        optimizationService.markPending(jobId);      // <-- ensure this is actually called

        // Start async optimization
        CompletableFuture<VRPResponse> future = optimizationService.optimizeAsync(jobId, request);
        
        // Return immediate response with job ID
        VRPResponse response = new VRPResponse(jobId, "PENDING");
        return ResponseEntity.accepted().body(response);
    }

    @GetMapping("/jobs/{jobId}")
    public ResponseEntity<VRPResponse> getJobStatus(@PathVariable String jobId) {
        VRPResponse response = optimizationService.getJobStatus(jobId);
        
        if ("NOT_FOUND".equals(response.getStatus())) {
            return ResponseEntity.notFound().build();
        }
        
        return ResponseEntity.ok(response);
    }

    @PostMapping("/optimize/sync")
    public ResponseEntity<VRPResponse> optimizeVRPSync(@Valid @RequestBody VRPRequest request) {
        try {
            // Generate unique job ID
            String jobId = UUID.randomUUID().toString();
            
            // Run optimization synchronously
            CompletableFuture<VRPResponse> future = optimizationService.optimizeAsync(jobId, request);
            VRPResponse response = future.get(); // Wait for completion
            
            return ResponseEntity.ok(response);
            
        } catch (Exception e) {
            VRPResponse errorResponse = new VRPResponse(UUID.randomUUID().toString(), "FAILED");
            errorResponse.setErrorMessage("Synchronous optimization failed: " + e.getMessage());
            return ResponseEntity.internalServerError().body(errorResponse);
        }
    }

    @GetMapping("/health")
    public ResponseEntity<String> healthCheck() {
        return ResponseEntity.ok("VRP Optimization Service is running");
    }
}
