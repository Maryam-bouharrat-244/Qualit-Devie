from app.services.environment.schemas import EnvironmentSection, EnvironmentalObservation


class NoiseService:
    def resolve(self, observations: list[EnvironmentalObservation]) -> EnvironmentSection:
        matches = [item for item in observations if item.category == "noise"]
        return EnvironmentSection(
            status="available" if matches else "not_available",
            observations=matches,
        )