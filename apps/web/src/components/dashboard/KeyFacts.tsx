import { Icon } from "@/components/Icon";
import type { IconName } from "@/components/Icon";
import { findIndicator, formatDecimal, formatInteger } from "@/lib/format";
import { essentialNeeds, hasAmenities, subcategoryLabel, walkingMinutes } from "@/lib/proximity";
import type { AmenitiesResponse, SubcategorySummary } from "@/types/amenities";
import type { IndicatorsResponse } from "@/types/geocoding";
import type { PropertyMarketResponse } from "@/types/property-market";

interface Fact {
  icon: IconName;
  text: string;
}

function nearest(amenities: AmenitiesResponse, codes: string[]): SubcategorySummary | null {
  const all = amenities.categories.flatMap((category) => category.subcategories);
  const candidates = all.filter((item) => codes.includes(item.subcategory) && item.nearest_distance_m !== null);
  candidates.sort((a, b) => (a.nearest_distance_m ?? Infinity) - (b.nearest_distance_m ?? Infinity));
  return candidates[0] ?? null;
}

function walkFact(icon: IconName, label: string, summary: SubcategorySummary | null): Fact | null {
  const minutes = summary ? walkingMinutes(summary) : null;
  if (summary === null || minutes === null || minutes > 15) return null;
  const name = summary.nearest_name ? ` (${summary.nearest_name})` : "";
  return { icon, text: `${label} à ${minutes} min à pied${name}` };
}

// Factual, neutral statements only: the dashboard never ranks or scores a neighbourhood.
export function KeyFacts({
  indicators,
  propertyMarket,
  amenities,
}: {
  indicators: IndicatorsResponse | null;
  propertyMarket: PropertyMarketResponse | null;
  amenities: AmenitiesResponse | null;
}) {
  const facts: Fact[] = [];

  if (amenities && hasAmenities(amenities)) {
    const transit = essentialNeeds(amenities).find((need) => need.key === "transit")?.nearest ?? null;
    const transitFact = walkFact("walk", transit ? subcategoryLabel(transit.subcategory) : "Transport", transit);
    if (transitFact) facts.push(transitFact);
    const park = walkFact("leaf", "Parc ou jardin", nearest(amenities, ["park"]));
    if (park) facts.push(park);
    const school = walkFact("people", "École", nearest(amenities, ["school", "kindergarten"]));
    if (school) facts.push(school);
  }

  const latest = propertyMarket?.years[0];
  const apartments = latest?.apartments?.median_price_per_sqm;
  const houses = latest?.houses?.median_price_per_sqm;
  if (latest && (apartments != null || houses != null)) {
    const parts = [
      apartments != null ? `appartements ${formatInteger(apartments)} €` : null,
      houses != null ? `maisons ${formatInteger(houses)} €` : null,
    ].filter(Boolean);
    facts.push({
      icon: "home",
      text: `Prix médian${parts.length > 1 ? "s" : ""} ${latest.reference_year} au m² : ${parts.join(" · ")}`,
    });
  }

  const apartmentsShare = findIndicator(indicators, "apartments_share")?.value;
  const householdSize = findIndicator(indicators, "average_household_size")?.value;
  const singleShare = findIndicator(indicators, "single_person_households_share")?.value;
  if (householdSize != null) {
    const single = singleShare != null ? `, dont ${formatDecimal(singleShare)} % de personnes seules` : "";
    facts.push({ icon: "people", text: `Ménages de ${formatDecimal(householdSize)} personne${householdSize >= 2 ? "s" : ""} en moyenne${single}` });
  }
  if (apartmentsShare != null) {
    facts.push({ icon: "home", text: `${formatDecimal(apartmentsShare)} % des logements sont des appartements` });
  }

  if (facts.length === 0) return null;

  return (
    <section className="key-facts" aria-labelledby="key-facts-title">
      <h2 id="key-facts-title">Les points clés</h2>
      <ul>
        {facts.slice(0, 6).map((fact) => (
          <li key={fact.text}>
            <span className="key-fact-icon"><Icon name={fact.icon} size={18} /></span>
            {fact.text}
          </li>
        ))}
      </ul>
    </section>
  );
}
