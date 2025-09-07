taskkill /F /IM python.exe
streamlit run main.py --server.port 8501
streamlit run main_refactored.py --server.port 8502
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload


<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta
      name="viewport"
      content="width=device-width, initial-scale=1, shrink-to-fit=no"
    />
    <link rel="shortcut icon" href="./favicon.png" />
    <link
      rel="preload"
      href="./static/media/SourceSansVF-Upright.ttf.BsWL4Kly.woff2"
      as="font"
      type="font/woff2"
      crossorigin
    />

    <title>Streamlit</title>

    <!-- initialize window.prerenderReady to false and then set to true in React app when app is ready for indexing -->
    <script>
      window.prerenderReady = false
    </script>
    <script type="module" crossorigin src="./static/js/index.BBnWuh07.js"></script>
    <link rel="stylesheet" crossorigin href="./static/css/index.C8X8rNzw.css">
  </head>
  <body>
    <noscript>You need to enable JavaScript to run this app.</noscript>
    <div id="root"></div>
  </body>
</html>

C:\Users\Lenovo\Documents\Studies\ICBT\Final Year\Sem 2\FYP\Final>curl -X POST http://localhost:8080/api/v1/vrp/optimize/sync -H "Content-Type: application/json" -d "{\"orders\":[{\"id\":\"order1\",\"location\":{\"lat\":40.7128,\"lng\":-74.0060},\"demand\":{\"weight\":10.0},\"service_time\":15.0}],\"depots\":[{\"id\":\"depot1\",\"location\":{\"lat\":40.7589,\"lng\":-73.9851}}],\"vehicle_types\":[{\"type_id\":\"type1\",\"capacity\":{\"weight\":100.0},\"fixed_cost\":50.0,\"variable_cost\":0.5,\"max_vehicles\":2,\"working_hours\":24.0}],\"constraints\":{\"max_route_time\":1440.0,\"fleet_size_type\":\"INFINITE\"},\"optimization_config\":{\"max_iterations\":1000,\"time_limit_seconds\":60,\"consider_fixed_costs\":true}}"
{"job_id":"f47a271a-f9a1-41a2-84a8-597feaf452c4","status":"COMPLETED","solution":{"routes":[{"vehicle_id":"type1_depot1_1","vehicle_type":"type1","depot_id":null,"stops":[{"order_id":"order1","location":{"lat":null,"lng":null,"x":40.7128,"y":-74.006},"arrival_time":0.05061640050417935,"departure_time":15.050616400504179,"waiting_time":null,"service_time":15.0,"cumulative_load":null}],"route_cost":75.05061640050418,"route_distance":0.1012328010083587,"route_time":0.0,"load_utilization":null}],"unassigned_orders":[],"total_cost":75.05061640050418,"total_distance":0.1012328010083587,"total_time":0.0,"vehicle_utilization":null},"computation_time_ms":227,"error_message":null,"metrics":{"iterations":null,"best_solution_iteration":null,"cost_improvement":null,"vehicle_count":1,"served_orders_count":1,"total_orders_count":1}}
C:\Users\Lenovo\Documents\Studies\ICBT\Final Year\Sem 2\FYP\Final>curl -X POST http://localhost:8080/api/v1/vrp/optimize/sync -H "Content-Type: application/json" -d "{\"orders\":[{\"id\":\"order1\",\"location\":{\"lat\":40.7128,\"lng\":-74.0060},\"demand\":{\"weight\":10.0},\"time_windows\":[{\"start\":0.0,\"end\":1440.0}],\"service_time\":15.0}],\"depots\":[{\"id\":\"depot1\",\"location\":{\"lat\":40.7589,\"lng\":-73.9851}}],\"vehicle_types\":[{\"type_id\":\"type1\",\"capacity\":{\"weight\":100.0},\"fixed_cost\":50.0,\"variable_cost\":0.5,\"max_vehicles\":2,\"working_hours\":24.0}],\"constraints\":{\"max_route_time\":1440.0,\"fleet_size_type\":\"INFINITE\"},\"optimization_config\":{\"max_iterations\":1000,\"time_limit_seconds\":60,\"consider_fixed_costs\":true}}"
{"job_id":"b06b50b8-e986-4d04-b07a-bf75ec1ed6c6","status":"COMPLETED","solution":{"routes":[{"vehicle_id":"type1_depot1_1","vehicle_type":"type1","depot_id":null,"stops":[{"order_id":"order1","location":{"lat":null,"lng":null,"x":40.7128,"y":-74.006},"arrival_time":0.05061640050417935,"departure_time":15.050616400504179,"waiting_time":null,"service_time":15.0,"cumulative_load":null}],"route_cost":75.05061640050418,"route_distance":0.1012328010083587,"route_time":0.0,"load_utilization":null}],"unassigned_orders":[],"total_cost":75.05061640050418,"total_distance":0.1012328010083587,"total_time":0.0,"vehicle_utilization":null},"computation_time_ms":46,"error_message":null,"metrics":{"iterations":null,"best_solution_iteration":null,"cost_improvement":null,"vehicle_count":1,"served_orders_count":1,"total_orders_count":1}}