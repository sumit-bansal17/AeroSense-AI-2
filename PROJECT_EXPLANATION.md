# AeroSense AI viva guide

AeroSense AI is a local environmental monitoring application. It reads a CSV for each simulated drone mission and shows what the sensors recorded, where a response rose, and what a trained model expects at a future time.

## From CSV to plots

The generator creates flight paths around five Bengaluru-area scenarios using a fixed random seed. Takeoff and landing change the altitude. Localized plumes, daily conditions and noise affect the sensors. Missing entries and occasional spikes exercise the cleaner. Each mission has its own identifier and timestamps.

FastAPI previews and validates an upload. It hashes the original bytes with SHA-256 so an identical file cannot create another mission. SQLAlchemy inserts the mission, its cleaned readings and alert records in one transaction. React retrieves those records to plot trends, comparisons and GPS paths. Relative time aligns takeoff at zero. Actual time shows when readings took place in UTC.

## From measurements to a prediction

The target is a future sensor reading. The model input contains the current reading, lagged readings, rolling statistics, altitude, humidity, other sensors, and time. For example, on a 10-second grid the 15-minute target is exactly 90 samples ahead. A model cannot use observations from that future sample to construct its input.

The first 24 missions train the model. The next five allow comparison, and the final seven measure performance on unseen missions. Linear Regression fits additive relationships. Random Forest averages decisions from multiple trees. XGBoost builds trees that improve previous predictions. The persistence baseline simply repeats the latest value. A competitive baseline is expected when readings change slowly.

## Questions to prepare for

- **Why keep flights separate?** Adjacent telemetry rows are related. Splitting by mission reduces the chance of letting a model train and test on nearby readings from the same flight.
- **Why can R² be negative?** The model can make larger squared errors than a constant that predicts the evaluation set mean.
- **Why do we need validation and test missions?** Validation ranks model choices. Test missions measure the selected approach after that choice.
- **What makes a hotspot?** A reading reaches a configured demonstration threshold and has valid GPS coordinates. The map shows the strongest qualifying samples per route.
- **Why are MQ values unitless?** Each number is a simulation of sensor response. Real concentration measurement needs calibration and validation against appropriate instruments.
- **What is the biggest limitation?** The simulator imposes patterns that may differ from real conditions. Holdout scores measure performance within this simulation.

A demo can begin on the overview, compare two missions, inspect a hotspot, forecast MQ-135, and export a PDF or CSV. The notebook explains the model training steps in more detail.
