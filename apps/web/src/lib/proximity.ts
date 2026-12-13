import type { AmenitiesResponse, SubcategorySummary } from "@/types/amenities";

// Walking time is derived from straight-line distance, so it is an estimate, not a route.
export const SHORT_WALK_MINUTES = 10;

export const SUBCATEGORY_LABELS: Record<string, string> = {
  metro: "Métro",
  tram: "Tram",
  train: "Gare / train",
  bus: "Arrêt de bus",
  bike_station: "Station vélos",
  parking: "Parking",
  kindergarten: "Crèche / maternelle",
  school: "École",
  university: "Université",
  hospital: "Hôpital",
  clinic: "Clinique",
  pharmacy: "Pharmacie",
  doctor: "Médecin",
  dentist: "Dentiste",
  supermarket: "Supermarché",
  grocery: "Épicerie",
  bakery: "Boulangerie",
  butcher: "Boucherie",
  market: "Marché",
  restaurant: "Restaurant",
  cafe: "Café",
  bank: "Banque",
  post_office: "Poste",
  police: "Police",
  fire_station: "Pompiers",
  town_hall: "Mairie",
  park: "Parc / jardin",
  sports_center: "Équipement sportif",
  swimming_pool: "Piscine",
  library: "Bibliothèque",
  cinema: "Cinéma",
  theatre: "Théâtre",
};

export const CATEGORY_LABELS: Record<string, string> = {
  transport: "Transports",
  education: "Éducation",
  health: "Santé",
  food: "Commerces et restauration",
  services: "Services",
  leisure: "Loisirs et nature",
};

interface EssentialNeed {
  key: string;
  label: string;
  subcategories: string[];
  listModes?: boolean;
}

// Everyday needs, deliberately excluding parking, restaurants, universities and bike stations.
const ESSENTIAL_NEEDS: EssentialNeed[] = [
  { key: "health", label: "Santé", subcategories: ["pharmacy", "doctor", "clinic", "hospital", "dentist"] },
  { key: "groceries", label: "Courses", subcategories: ["supermarket", "grocery", "bakery", "butcher", "market"] },
  { key: "school", label: "École", subcategories: ["kindergarten", "school"] },
  { key: "transit", label: "Transports en commun", subcategories: ["metro", "tram", "train", "bus"], listModes: true },
  { key: "services", label: "Services", subcategories: ["post_office", "town_hall", "bank"] },
  { key: "outdoors", label: "Nature et loisirs", subcategories: ["park", "sports_center", "swimming_pool", "library"] },
];

export interface EssentialResult {
  key: string;
  label: string;
  nearest: SubcategorySummary | null;
  otherModes: SubcategorySummary[];
}

export function subcategoryLabel(subcategory: string): string {
  return SUBCATEGORY_LABELS[subcategory] ?? subcategory;
}

export function walkingMinutes(summary: SubcategorySummary): number | null {
  if (summary.nearest_walking_minutes === null) return null;
  return Math.max(1, Math.round(summary.nearest_walking_minutes));
}

export function hasAmenities(data: AmenitiesResponse | null): boolean {
  return data !== null && data.categories.some((category) => category.subcategories.length > 0);
}

export function essentialNeeds(data: AmenitiesResponse): EssentialResult[] {
  const bySubcategory = new Map<string, SubcategorySummary>();
  for (const category of data.categories) {
    for (const summary of category.subcategories) bySubcategory.set(summary.subcategory, summary);
  }
  return ESSENTIAL_NEEDS.map((need) => {
    const candidates = need.subcategories
      .map((code) => bySubcategory.get(code))
      .filter((summary): summary is SubcategorySummary => summary?.nearest_distance_m != null);
    candidates.sort((a, b) => (a.nearest_distance_m ?? Infinity) - (b.nearest_distance_m ?? Infinity));
    return {
      key: need.key,
      label: need.label,
      nearest: candidates[0] ?? null,
      otherModes: need.listModes ? candidates.slice(1) : [],
    };
  });
}

export function needsWithinShortWalk(results: EssentialResult[]): number {
  return results.filter((result) => {
    const minutes = result.nearest ? walkingMinutes(result.nearest) : null;
    return minutes !== null && minutes <= SHORT_WALK_MINUTES;
  }).length;
}
