from collections import defaultdict, deque
from statistics import mean, stdev


SENSORS = ("volt", "rotate", "pressure", "vibration")
WINDOWS = (10, 80, 600)

MODEL_MAPPING = {
    "model1": 1,
    "model2": 2,
    "model3": 3,
    "model4": 4
}


class FeatureEngineer:
    def __init__(self):
        # Latest 600 readings for each sensor of each machine
        self.history = defaultdict(
            lambda: {
                sensor: deque(maxlen=600)
                for sensor in SENSORS
            }
        )

        # Running sums must not reset after 600 observations
        self.cumulative_sums = defaultdict(
            lambda: {sensor: 0.0 for sensor in SENSORS}
        )

        self.machines = {}

    def add_machine(self, machine):
        machine_id = int(machine["machineID"])

        self.machines[machine_id] = {
            "model": MODEL_MAPPING[machine["model"]],
            "age": int(machine["age"])
        }

    def add_telemetry(self, observation):
        machine_id = int(observation["machineID"])

        if machine_id not in self.machines:
            raise ValueError(
                f"Missing metadata for machine {machine_id}"
            )

        history = self.history[machine_id]
        cumulative = self.cumulative_sums[machine_id]

        for sensor in SENSORS:
            value = float(observation[sensor])
            history[sensor].append(value)
            cumulative[sensor] += value

        # Match the notebook's complete 600-reading windows.
        if len(history["volt"]) < 600:
            return None

        features = {}

        for sensor in SENSORS:
            values = list(history[sensor])

            features[sensor] = values[-1]
            features[f"{sensor}_lag_1"] = values[-2]
            features[f"{sensor}_lag_2"] = values[-3]

            for window in WINDOWS:
                recent = values[-window:]

                features[
                    f"{sensor}_moving_average_{window}"
                ] = mean(recent)

                features[
                    f"{sensor}_rolling_standard_deviation_{window}"
                ] = stdev(recent)

            features[
                f"{sensor}_cumulative_sum"
            ] = cumulative[sensor]

        features["model"] = self.machines[machine_id]["model"]
        features["age"] = self.machines[machine_id]["age"]

        return features
