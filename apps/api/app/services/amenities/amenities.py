from app.services.amenities.schemas import AmenitiesResult, CategorySummary


def category_summary(result: AmenitiesResult, category: str) -> CategorySummary:
    for summary in result.categories:
        if summary.category == category:
            return summary
    return CategorySummary(category=category, status="not_available")
