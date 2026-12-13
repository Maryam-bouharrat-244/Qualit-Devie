from app.services.amenities.amenities import category_summary
from app.services.amenities.schemas import AmenitiesResult, CategorySummary


class HealthService:
    def resolve(self, result: AmenitiesResult) -> CategorySummary:
        return category_summary(result, "health")
