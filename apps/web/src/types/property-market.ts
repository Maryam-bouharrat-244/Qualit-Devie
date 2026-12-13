export interface PropertyStatistics {
  transaction_count: number;
  median_sale_value: number;
  median_price_per_sqm: number | null;
  average_price_per_sqm: number | null;
  lower_quartile_price_per_sqm: number | null;
  upper_quartile_price_per_sqm: number | null;
  average_built_surface: number | null;
}

export interface AnnualPropertyMarket {
  reference_year: number;
  all_properties: PropertyStatistics | null;
  apartments: PropertyStatistics | null;
  houses: PropertyStatistics | null;
  price_evolution_percent: number | null;
  apartment_share_percent: number | null;
  house_share_percent: number | null;
  lands: PropertyStatistics | null;
  others: PropertyStatistics | null;
}

export interface PropertyMarketResponse {
  iris: { code: string; name: string | null };
  years: AnnualPropertyMarket[];
  periods: PropertyMarketPeriod[];
}

export interface CommunePropertyMarket {
  insee_code: string;
  name: string;
  years: Array<{
    reference_year: number;
    all_properties: PropertyStatistics | null;
    apartments: PropertyStatistics | null;
    houses: PropertyStatistics | null;
  }>;
}

export interface PropertyMarketPeriod {
  period_type: "year" | "quarter";
  period_start: string;
  period_end: string;
  reference_year: number;
  all_properties: PropertyStatistics | null;
  apartments: PropertyStatistics | null;
  houses: PropertyStatistics | null;
  lands: PropertyStatistics | null;
  others: PropertyStatistics | null;
}