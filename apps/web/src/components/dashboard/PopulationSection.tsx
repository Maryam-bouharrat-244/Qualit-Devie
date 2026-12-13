import { Icon } from "@/components/Icon";
import { formatDecimal, formatIndicator, indicatorSourceLabel, NOT_DISCLOSED } from "@/lib/format";
import type { IndicatorValue, IndicatorsResponse } from "@/types/geocoding";

const AGE_BANDS = [
  { code: "population_0_14", label: "0–14 ans" },
  { code: "population_15_29", label: "15–29 ans" },
  { code: "population_30_44", label: "30–44 ans" },
  { code: "population_45_59", label: "45–59 ans" },
  { code: "population_60_74", label: "60–74 ans" },
  { code: "population_75_plus", label: "75 ans et +" },
] as const;

const CARDS = [
  { category: "population", title: "Population", codes: ["population_total", "population_density"], note: null },
  { category: "housing", title: "Logement", codes: ["housing_total", "main_residences", "vacant_housing", "vacancy_rate", "houses_share", "apartments_share"], note: null },
  {
    category: "income",
    title: "Revenus",
    codes: ["median_income_per_consumption_unit", "poverty_rate", "income_inequality"],
    note: "Revenu annuel après impôts et aides, rapporté à chaque membre du foyer (le premier adulte compte pour 1, les autres adultes pour 0,5, les enfants de moins de 14 ans pour 0,3). Indice de Gini : 0 = revenus tous égaux, 1 = inégalité maximale.",
  },
  { category: "households", title: "Ménages", codes: ["average_household_size", "single_person_households_share", "families_share", "single_parent_families_share"], note: null },
] as const;

function distinct(values: string[]): string[] {
  return Array.from(new Set(values));
}

export function PopulationSection({ data }: { data: IndicatorsResponse }) {
  const all = Object.values(data.categories).flat();
  const byCode = new Map(all.map((indicator) => [indicator.code, indicator]));
  const total = byCode.get("population_total")?.value ?? null;
  const bands: Array<{ label: string; value: number }> = [];
  for (const band of AGE_BANDS) {
    const value = byCode.get(band.code)?.value;
    if (value != null) bands.push({ label: band.label, value });
  }

  const sources = distinct(all.map(indicatorSourceLabel));

  return (
    <section id="population" className="panel" aria-labelledby="population-title">
      <div className="panel-head">
        <div className="panel-title">
          <span className="panel-icon tone-sand"><Icon name="people" /></span>
          <div>
            <p className="eyebrow">Population, logement et revenus</p>
            <h2 id="population-title">Profil du quartier</h2>
          </div>
        </div>
        {sources.length > 0 && <span className="panel-meta">{sources.join(" · ")}</span>}
      </div>

      <div className="indicator-grid">
        {CARDS.map((card) => {
          const indicators = card.codes
            .map((code) => byCode.get(code))
            .filter((item): item is IndicatorValue => item !== undefined);
          if (indicators.length === 0) return null;
          const cardSources = distinct(indicators.map(indicatorSourceLabel));
          return (
            <div className="card" key={card.category}>
              <h3 className="card-title">{card.title}</h3>
              {card.category === "population" && total !== null && bands.length > 0 && (
                <div className="bars" role="list" aria-label="Répartition par tranche d’âge">
                  {bands.map((band) => {
                    const share = total > 0 ? (band.value / total) * 100 : 0;
                    return (
                      <div className="bar-row" role="listitem" key={band.label}>
                        <span>{band.label}</span>
                        <span className="bar-track" aria-hidden="true">
                          <span className="bar-fill" style={{ width: `${share}%` }} />
                        </span>
                        <span className="bar-value">{formatDecimal(share)} %</span>
                      </div>
                    );
                  })}
                </div>
              )}
              <dl className="metric-list">
                {indicators.map((indicator) => (
                  <div key={`${indicator.source_id}-${indicator.code}`}>
                    <dt>{indicator.name}</dt>
                    <dd className={indicator.value === null ? "is-empty" : undefined}>
                      {indicator.value === null ? NOT_DISCLOSED : formatIndicator(indicator)}
                    </dd>
                  </div>
                ))}
              </dl>
              {card.note && <p className="card-note">{card.note}</p>}
              <p className="card-source">Source : {cardSources.join(" · ")}</p>
            </div>
          );
        })}
      </div>
    </section>
  );
}
