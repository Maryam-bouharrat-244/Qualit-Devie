import { Icon } from "@/components/Icon";
import type { IconName } from "@/components/Icon";
import { findIndicator, formatDecimal, formatInteger, formatSignedPercent, NOT_DISCLOSED } from "@/lib/format";
import { essentialNeeds, hasAmenities, needsWithinShortWalk, SHORT_WALK_MINUTES } from "@/lib/proximity";
import type { AmenitiesResponse } from "@/types/amenities";
import type { EnvironmentResponse } from "@/types/environment";
import type { IndicatorsResponse } from "@/types/geocoding";
import type { PropertyMarketResponse } from "@/types/property-market";
import type { ReviewSummary } from "@/types/reviews";

interface Kpi {
  label: string;
  href: string;
  tone: "sage" | "sky" | "sand" | "clay" | "plum";
  icon: IconName;
  value: string | null;
  emptyLabel?: string;
  unit?: string;
  delta?: string;
  detail?: string;
  source: string;
}

function KpiCard({ kpi }: { kpi: Kpi }) {
  return (
    <li>
      <a className="kpi" href={kpi.href} data-tone={kpi.tone}>
        <span className="kpi-head">
          <span className="kpi-icon"><Icon name={kpi.icon} size={20} /></span>
          <span className="kpi-label">{kpi.label}</span>
        </span>
        {kpi.value === null ? (
          <span className="kpi-value is-empty">{kpi.emptyLabel ?? NOT_DISCLOSED}</span>
        ) : (
          <span className="kpi-value">
            {kpi.value}
            {kpi.unit && <span className="kpi-unit"> {kpi.unit}</span>}
          </span>
        )}
        {(kpi.delta || kpi.detail) && (
          <span className="kpi-detail">
            {kpi.delta && <span className="kpi-delta">{kpi.delta}</span>}
            {kpi.detail}
          </span>
        )}
        <span className="kpi-source">{kpi.source}</span>
      </a>
    </li>
  );
}

export function OverviewKpis({
  indicators,
  propertyMarket,
  reviewSummary,
  environment,
  amenities,
}: {
  indicators: IndicatorsResponse | null;
  propertyMarket: PropertyMarketResponse | null;
  reviewSummary: ReviewSummary | null;
  environment: EnvironmentResponse | null;
  amenities: AmenitiesResponse | null;
}) {
  const latest = propertyMarket?.years[0];
  const stats = latest?.all_properties ?? null;
  const population = findIndicator(indicators, "population_total");
  const income = findIndicator(indicators, "median_income_per_consumption_unit");

  const marketDetail = stats && latest ? `${formatInteger(stats.transaction_count)} ventes en ${latest.reference_year}` : "";
  const marketDelta =
    latest?.price_evolution_percent != null ? `${formatSignedPercent(latest.price_evolution_percent)} sur un an` : undefined;

  const risks = environment
    ? [...environment.natural_risks.observations, ...environment.technological_risks.observations]
    : [];

  const essentials = amenities && hasAmenities(amenities) ? essentialNeeds(amenities) : null;
  const reviewCount = reviewSummary?.published_count ?? 0;

  const kpis: Kpi[] = [
    {
      label: "Prix médian",
      href: "#immobilier",
      tone: "sage",
      icon: "home",
      value: stats?.median_price_per_sqm != null ? formatInteger(stats.median_price_per_sqm) : null,
      emptyLabel: propertyMarket && propertyMarket.years.length > 0 ? "Trop peu de ventes" : "Pas encore disponible",
      unit: "€/m²",
      delta: marketDelta,
      detail: marketDetail || (propertyMarket && propertyMarket.years.length > 0 ? "moins de 5 ventes, chiffre non publié" : "département pas encore couvert"),
      source: latest ? `Ventes immobilières · ${latest.reference_year}` : "Ventes immobilières",
    },
    {
      label: "Habitants",
      href: "#population",
      tone: "sand",
      icon: "people",
      value: population?.value != null ? formatInteger(population.value) : null,
      detail: "dans le quartier",
      source: population ? `INSEE · ${population.reference_year}` : "INSEE",
    },
    {
      label: "Revenu médian",
      href: "#population",
      tone: "sand",
      icon: "euro",
      value: income?.value != null ? formatInteger(income.value) : null,
      unit: "€/an",
      detail: "par unité de consommation",
      source: income ? `INSEE · ${income.reference_year}` : "INSEE",
    },
    {
      label: "Essentiels à pied",
      href: "#proximite",
      tone: "sky",
      icon: "walk",
      value: essentials ? `${needsWithinShortWalk(essentials)} sur ${essentials.length}` : null,
      emptyLabel: "Pas encore disponible",
      detail: essentials ? `à moins de ${SHORT_WALK_MINUTES} min (estimation)` : "données non disponibles",
      source: "OpenStreetMap",
    },
    {
      label: "Risques recensés",
      href: "#environnement",
      tone: "clay",
      icon: "shield",
      value: risks.length > 0 ? String(risks.length) : null,
      emptyLabel: "Pas encore disponible",
      detail: risks.length > 0 ? "à l’échelle de la commune" : "aucune donnée importée",
      source: "Géorisques",
    },
    {
      label: "Avis d’habitants",
      href: "#avis",
      tone: "plum",
      icon: "chat",
      value: String(reviewCount),
      detail:
        reviewSummary?.overall_average != null
          ? `moyenne ${formatDecimal(reviewSummary.overall_average)} / 5`
          : reviewCount > 0
            ? "trop peu d’avis pour une moyenne"
            : "aucun avis publié",
      source: "Témoignages, non vérifiés",
    },
  ];

  return (
    <section id="apercu" aria-labelledby="overview-title">
      <h2 id="overview-title" className="sr-only">Résumé du quartier</h2>
      <ul className="kpi-grid">
        {kpis.map((kpi) => (
          <KpiCard key={kpi.label} kpi={kpi} />
        ))}
      </ul>
    </section>
  );
}
