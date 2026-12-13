from app.services.environment.schemas import EnvironmentSection, EnvironmentalObservation


class RiskService:
    def resolve(
        self,
        observations: list[EnvironmentalObservation],
        category: str,
    ) -> EnvironmentSection:
        matches = [item for item in observations if item.category == category]
        return EnvironmentSection(
            status="available" if matches else "not_available",
            observations=matches,
        )