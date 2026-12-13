export interface SubcategorySummary {
  subcategory: string;
  nearest_distance_m: number | null;
  nearest_name: string | null;
  nearest_walking_minutes: number | null;
  counts_by_radius: Record<string, number>;
}

export interface CategorySummary {
  category: string;
  status: string;
  subcategories: SubcategorySummary[];
}

export interface AmenitiesResponse {
  latitude: number;
  longitude: number;
  max_radius_m: number;
  categories: CategorySummary[];
}

export interface NearbyAmenity {
  source_id: string;
  category: string;
  subcategory: string;
  name: string | null;
  address: string | null;
  latitude: number;
  longitude: number;
  distance_m: number;
  walking_minutes: number | null;
  website: string | null;
}

export interface NearbyResponse {
  radius_m: number;
  category: string | null;
  count: number;
  amenities: NearbyAmenity[];
}
