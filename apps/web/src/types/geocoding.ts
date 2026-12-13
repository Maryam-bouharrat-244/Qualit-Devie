export interface GeocodingResult {
  selection_id: string;
  ban_id: string | null;
  label: string;
  house_number: string | null;
  street_name: string | null;
  postcode: string | null;
  city: string | null;
  latitude: number;
  longitude: number;
  score: number | null;
}

export interface GeocodingSearchResponse {
  results: GeocodingResult[];
}

export interface GeographyResponse {
  region: { code: string; name: string } | null;
  department: { code: string; name: string } | null;
  commune: { insee_code: string; name: string } | null;
  iris: { code: string; name: string | null } | null;
}

export interface SavedLocation {
  id: number;
  ban_id: string | null;
  address: string;
  house_number: string | null;
  street_name: string | null;
  postcode: string | null;
  city: string | null;
  latitude: number;
  longitude: number;
  commune_id: number | null;
  iris_id: number | null;
  geography: GeographyResponse | null;
}

export interface IndicatorValue {
  code: string;
  name: string;
  description: string;
  value: number | null;
  unit: string;
  reference_year: number;
  source_id: string;
  is_imputed: boolean;
  metadata: Record<string, unknown>;
}

export interface IndicatorsResponse {
  iris: { code: string; name: string | null };
  categories: Record<string, IndicatorValue[]>;
}