export type AvailabilityStatus =
  | "available"
  | "not_available"
  | "insufficient_data"
  | "confidential"
  | "not_applicable"
  | "error";

export interface EnvironmentSource {
  code: string;
  provider: string;
  dataset_name: string;
  source_url: string;
  license: string;
  reference_year: number;
}

export interface EnvironmentObservation {
  phenomenon: string;
  indicator: string | null;
  value: number | null;
  text: string | null;
  unit: string | null;
  status: AvailabilityStatus;
  data_quality: "high" | "medium" | "low" | null;
  observation_date: string | null;
  period_start: string | null;
  period_end: string | null;
  method: string | null;
  original_classification: string | null;
  geometry_type: string;
  distance_m: number | null;
  source: EnvironmentSource;
  metadata: Record<string, unknown>;
}

export interface EnvironmentSection {
  status: AvailabilityStatus;
  observations: EnvironmentObservation[];
}

export interface EnvironmentResponse {
  latitude: number;
  longitude: number;
  air_quality: EnvironmentSection;
  noise: EnvironmentSection;
  natural_risks: EnvironmentSection;
  technological_risks: EnvironmentSection;
}
