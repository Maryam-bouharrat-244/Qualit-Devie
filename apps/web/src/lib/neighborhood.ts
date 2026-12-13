import {
  getAmenitiesByCoordinates,
  getEnvironmentByCoordinates,
  getIrisIndicators,
  getIrisPropertyMarket,
  getIrisReviewSummary,
  resolveGeography,
} from "@/services/api";
import type { AmenitiesResponse } from "@/types/amenities";
import type { EnvironmentResponse } from "@/types/environment";
import type { GeocodingResult, GeographyResponse, IndicatorsResponse } from "@/types/geocoding";
import type { PropertyMarketResponse } from "@/types/property-market";
import type { ReviewSummary } from "@/types/reviews";

export interface NeighborhoodData {
  address: GeocodingResult;
  geography: GeographyResponse;
  indicators: IndicatorsResponse | null;
  market: PropertyMarketResponse | null;
  environment: EnvironmentResponse | null;
  amenities: AmenitiesResponse | null;
  reviewSummary: ReviewSummary | null;
}

function settled<T>(result: PromiseSettledResult<T>): T | null {
  return result.status === "fulfilled" ? result.value : null;
}

// Each source is optional: one missing dataset must not hide the others.
export async function loadNeighborhood(address: GeocodingResult): Promise<NeighborhoodData> {
  const geography = await resolveGeography(address.latitude, address.longitude);
  const iris = geography.iris?.code ?? null;
  const [indicators, market, environment, amenities, reviewSummary] = await Promise.allSettled([
    iris ? getIrisIndicators(iris) : Promise.reject(new Error("no iris")),
    iris ? getIrisPropertyMarket(iris) : Promise.reject(new Error("no iris")),
    getEnvironmentByCoordinates(address.latitude, address.longitude),
    getAmenitiesByCoordinates(address.latitude, address.longitude),
    iris ? getIrisReviewSummary(iris) : Promise.reject(new Error("no iris")),
  ]);
  return {
    address,
    geography,
    indicators: settled(indicators),
    market: settled(market),
    environment: settled(environment),
    amenities: settled(amenities),
    reviewSummary: settled(reviewSummary),
  };
}
