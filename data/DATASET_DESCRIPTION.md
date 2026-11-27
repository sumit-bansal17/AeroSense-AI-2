# Synthetic flight telemetry

All values are simulated. The 36 independent Bengaluru-area flights each contain 1,000 readings at 10-second intervals. Each simulated mission lasts 9,990 seconds, representing an extended-endurance platform. Seed 47017 produces repeatable circular patrols with takeoff, cruise, landing, and battery discharge.

| Fields | Interpretation |
| --- | --- |
| flight_id, timestamp, elapsed_seconds | Mission identifier, UTC timestamp, seconds since first valid reading |
| latitude, longitude, altitude | Decimal degrees (latitude −90 to 90 and longitude −180 to 180) and meters above takeoff for generated data. Altitude validation allows −500 to 9,000 m for imported telemetry |
| mq4, mq7, mq135, mq2 | Unitless response scores for methane-sensitive, CO-sensitive, air-quality and combustible-gas sensors. Valid range 0–1,000 |
| temperature, humidity | DHT22-like ambient temperature (−40 to 80 °C) and relative humidity (0–100%) |
| pressure, iaq, eco2, bvoc | BME688-like pressure (300–1,200 hPa), simulated IAQ index (0–500), estimated CO₂ (350–10,000 ppm), and estimated BVOC (0–60 mg/m³) |
| object_temperature | MLX90614-like infrared temperature (−70 to 200 °C) |
| battery_level | Percent remaining (0–100%) |

Location, altitude, humidity, temporal drift and a local plume affect responses. Some flights have stronger plume events. The generator injects missing readings and sparse spikes. The malformed file is excluded from training and database seeding.

Cleaning maps common header names to the same field so different log formats can use the same validation. It converts times to UTC and sorts chronologically so comparisons and lag features follow the actual observation order. It keeps the first duplicate timestamp so repeated rows do not overweight an observation. Invalid GPS rows are excluded to keep trajectories and distance calculations meaningful. Invalid or out-of-range sensor values become missing so a broken channel does not discard other valid measurements at the same time. Within-range outliers are flagged for inspection since an abrupt excursion can be a legitimate event.

Training uses past-only forward filling for short gaps and a training-fitted median for unresolved feature values. This retains useful history without using data unavailable at the forecast origin. Missing future targets are excluded from evaluation so each error is measured against a recorded value. Lag and rolling features summarize recent levels and variability, while time features capture daily patterns. Linear Regression scales features using training statistics so the inputs share a comparable scale.

Gas responses and alert thresholds are educational demonstration values. They do not establish certified concentrations or industrial safety limits.
