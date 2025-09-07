package com.vrp.jsprit;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.Executor;

@SpringBootApplication
@EnableAsync
public class JspritOptimizationServiceApplication {

    public static void main(String[] args) {
        SpringApplication.run(JspritOptimizationServiceApplication.class, args);
    }

    @Bean(name = "optimizationExecutor")
    public Executor optimizationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("vrp-optimization-");
        executor.initialize();
        return executor;
    }
}
