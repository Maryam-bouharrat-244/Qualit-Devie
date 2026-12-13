from app.services.environment.schemas import EnvironmentSection, EnvironmentalObservation


class AirQualityService:
    def resolve(self, observations: list[EnvironmentalObservation]) -> EnvironmentSection:
        matches = [item for item in observations if item.category == "air_quality"]
        return EnvironmentSection(
            status="available" if matches else "not_available",
            observations=matches,
        )