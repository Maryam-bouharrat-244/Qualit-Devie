import type { HealthResponse } from "@/types/health";
import type {
  GeocodingSearchResponse,
  GeographyResponse,
  IndicatorsResponse,
  SavedLocation,
} from "@/types/geocoding";
import type { CommunePropertyMarket, PropertyMarketResponse } from "@/types/property-market";
import type { EnvironmentResponse } from "@/types/environment";
import type { AmenitiesResponse, NearbyResponse } from "@/types/amenities";
import type { OwnReview, ReviewSummary, ReviewsPage } from "@/types/reviews";
import type { AuthResponse } from "@/types/auth";

const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export async function getApiHealth(): Promise<HealthResponse> {
  const response = await fetch(`${apiUrl}/health`);

  if (!response.ok) {
    throw new Error(`API health check failed with status ${response.status}`);
  }

  return response.json() as Promise<HealthResponse>;
}

export async function searchAddresses(query: string): Promise<GeocodingSearchResponse> {
  const url = new URL("/api/v1/geocoding/search", apiUrl);
  url.searchParams.set("q", query);
  let response = await fetch(url);
  // The upstream geocoder sheds load briefly; one delayed retry absorbs most of it.
  if (response.status === 429 || response.status === 503) {
    await new Promise((resolve) => setTimeout(resolve, 800));
    response = await fetch(url);
  }

  if (!response.ok) {
    throw new Error(
      response.status === 429 || response.status === 503
        ? "Le service de recherche est momentanément indisponible."
        : "La recherche d’adresse a échoué.",
    );
  }

  return response.json() as Promise<GeocodingSearchResponse>;
}

export async function saveLocation(selectionId: string): Promise<SavedLocation> {
  const url = new URL("/api/v1/locations", apiUrl);
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ selection_id: selectionId }),
  });

  if (!response.ok) {
    throw new Error(
      response.status === 404
        ? "Cette sélection a expiré. Relancez la recherche."
        : "L’adresse n’a pas pu être enregistrée.",
    );
  }

  return response.json() as Promise<SavedLocation>;
}

export async function resolveGeography(
  latitude: number,
  longitude: number,
): Promise<GeographyResponse> {
  const url = new URL("/api/v1/geography/resolve", apiUrl);
  url.searchParams.set("latitude", latitude.toString());
  url.searchParams.set("longitude", longitude.toString());
  const response = await fetch(url);

  if (!response.ok) {
    throw new Error("Le rattachement géographique a échoué.");
  }

  return response.json() as Promise<GeographyResponse>;
}

async function getIndicators(path: string): Promise<IndicatorsResponse> {
  const response = await fetch(new URL(path, apiUrl));
  if (!response.ok) {
    throw new Error("Les indicateurs INSEE ne sont pas disponibles.");
  }
  return response.json() as Promise<IndicatorsResponse>;
}

export function getIrisIndicators(irisCode: string): Promise<IndicatorsResponse> {
  return getIndicators(`/api/v1/iris/${encodeURIComponent(irisCode)}/indicators`);
}

export function getLocationIndicators(locationId: number): Promise<IndicatorsResponse> {
  return getIndicators(`/api/v1/locations/${locationId}/indicators`);
}

async function getPropertyMarket(path: string): Promise<PropertyMarketResponse> {
  const response = await fetch(new URL(path, apiUrl));
  if (!response.ok) {
    throw new Error("Les données immobilières ne sont pas disponibles.");
  }
  return response.json() as Promise<PropertyMarketResponse>;
}

export function getIrisPropertyMarket(irisCode: string): Promise<PropertyMarketResponse> {
  return getPropertyMarket(`/api/v1/iris/${encodeURIComponent(irisCode)}/real-estate`);
}

export function getLocationPropertyMarket(locationId: number): Promise<PropertyMarketResponse> {
  return getPropertyMarket(`/api/v1/locations/${locationId}/real-estate`);
}

async function getEnvironment(path: string): Promise<EnvironmentResponse> {
  const response = await fetch(new URL(path, apiUrl));
  if (!response.ok) {
    throw new Error("Les données environnementales ne sont pas disponibles.");
  }
  return response.json() as Promise<EnvironmentResponse>;
}

export function getEnvironmentByCoordinates(
  latitude: number,
  longitude: number,
): Promise<EnvironmentResponse> {
  const path = `/api/v1/environment/resolve?latitude=${latitude}&longitude=${longitude}`;
  return getEnvironment(path);
}

export function getLocationEnvironment(locationId: number): Promise<EnvironmentResponse> {
  return getEnvironment(`/api/v1/locations/${locationId}/environment`);
}

async function getAmenities(path: string): Promise<AmenitiesResponse> {
  const response = await fetch(new URL(path, apiUrl));
  if (!response.ok) {
    throw new Error("Les données de services et proximité ne sont pas disponibles.");
  }
  return response.json() as Promise<AmenitiesResponse>;
}

export function getAmenitiesByCoordinates(
  latitude: number,
  longitude: number,
): Promise<AmenitiesResponse> {
  return getAmenities(`/api/v1/amenities/resolve?latitude=${latitude}&longitude=${longitude}`);
}

export function getLocationAmenities(locationId: number): Promise<AmenitiesResponse> {
  return getAmenities(`/api/v1/locations/${locationId}/amenities`);
}

export async function getCommunePropertyMarket(inseeCode: string): Promise<CommunePropertyMarket> {
  const response = await fetch(new URL(`/api/v1/communes/${encodeURIComponent(inseeCode)}/property-market`, apiUrl));
  if (!response.ok) throw new Error("Les prix de la commune ne sont pas disponibles.");
  return response.json() as Promise<CommunePropertyMarket>;
}

export async function getNearbyAmenities(
  latitude: number,
  longitude: number,
  category: string,
  radiusM: number,
): Promise<NearbyResponse> {
  const url = new URL("/api/v1/amenities/nearby", apiUrl);
  url.searchParams.set("latitude", latitude.toString());
  url.searchParams.set("longitude", longitude.toString());
  url.searchParams.set("category", category);
  url.searchParams.set("radius_m", radiusM.toString());
  const response = await fetch(url);
  if (!response.ok) throw new Error("Les équipements proches ne sont pas disponibles.");
  return response.json() as Promise<NearbyResponse>;
}

async function getReviews<T>(path: string): Promise<T> {
  const response = await fetch(new URL(path, apiUrl));
  if (!response.ok) {
    throw new Error("Les avis des habitants ne sont pas disponibles.");
  }
  return response.json() as Promise<T>;
}

export function getIrisReviews(
  irisCode: string,
  options: { page?: number; category?: string; rating?: number } = {},
): Promise<ReviewsPage> {
  const params = new URLSearchParams({ page: String(options.page ?? 1), page_size: "5" });
  if (options.category) params.set("category", options.category);
  if (options.rating) params.set("rating", String(options.rating));
  return getReviews(`/api/v1/iris/${encodeURIComponent(irisCode)}/reviews?${params.toString()}`);
}

export function getIrisReviewSummary(irisCode: string): Promise<ReviewSummary> {
  return getReviews(`/api/v1/iris/${encodeURIComponent(irisCode)}/reviews/summary`);
}

function authenticatedHeaders(token: string): HeadersInit {
  return { "Content-Type": "application/json", Authorization: `Bearer ${token}` };
}

async function authRequest(path: string, email: string, password: string): Promise<AuthResponse> {
  const response = await fetch(new URL(path, apiUrl), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!response.ok) {
    if (response.status === 409) throw new Error("Cette adresse e-mail est déjà utilisée.");
    if (response.status === 429) throw new Error("Trop de tentatives échouées. Réessayez dans 15 minutes.");
    if (response.status === 401) throw new Error("Adresse e-mail ou mot de passe incorrect.");
    throw new Error("Connexion impossible.");
  }
  return response.json() as Promise<AuthResponse>;
}

export function register(email: string, password: string): Promise<AuthResponse> {
  return authRequest("/api/v1/auth/register", email, password);
}

export function login(email: string, password: string): Promise<AuthResponse> {
  return authRequest("/api/v1/auth/login", email, password);
}

export async function submitReview(
  irisCode: string,
  token: string,
  payload: { overall_rating: number; title: string; body: string; residence_status: string; category_ratings: Array<{ category_code: string; rating: number }> },
): Promise<void> {
  const response = await fetch(new URL(`/api/v1/iris/${encodeURIComponent(irisCode)}/reviews`, apiUrl), {
    method: "POST",
    headers: authenticatedHeaders(token),
    body: JSON.stringify(payload),
  });
  if (!response.ok) throw new Error(response.status === 429 ? "Limite quotidienne de publication atteinte." : "Votre avis n’a pas pu être envoyé.");
}

export class SessionExpiredError extends Error {}

export async function getMyReviews(token: string): Promise<OwnReview[]> {
  const response = await fetch(new URL("/api/v1/me/reviews", apiUrl), {
    headers: authenticatedHeaders(token),
  });
  if (response.status === 401) throw new SessionExpiredError("Votre session a expiré. Reconnectez-vous.");
  if (!response.ok) throw new Error("Vos avis n’ont pas pu être chargés.");
  return response.json() as Promise<OwnReview[]>;
}

export async function reportReview(reviewId: string, token: string, reason: string): Promise<void> {
  const response = await fetch(new URL(`/api/v1/reviews/${reviewId}/reports`, apiUrl), {
    method: "POST",
    headers: authenticatedHeaders(token),
    body: JSON.stringify({ reason }),
  });
  if (!response.ok) throw new Error("Le signalement n’a pas pu être envoyé.");
}