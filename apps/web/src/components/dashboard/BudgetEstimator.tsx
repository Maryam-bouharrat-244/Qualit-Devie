"use client";

import { useId, useState } from "react";

import { formatInteger } from "@/lib/format";
import type { AnnualPropertyMarket, PropertyStatistics } from "@/types/property-market";

type PropertyKind = "all" | "apartments" | "houses";

const KIND_LABELS: Record<PropertyKind, string> = {
  all: "Tous biens",
  apartments: "Appartement",
  houses: "Maison",
};

function roundPrice(value: number): number {
  return Math.round(value / 1000) * 1000;
}

export function BudgetEstimator({ year }: { year: AnnualPropertyMarket }) {
  const id = useId();
  const options = (["all", "apartments", "houses"] as const).filter((kind) => {
    const stats = kind === "all" ? year.all_properties : year[kind];
    return stats?.median_price_per_sqm != null;
  });
  const defaultSurface = Math.round(year.all_properties?.average_built_surface ?? 50);
  const [kind, setKind] = useState<PropertyKind>(options[0] ?? "all");
  const [surface, setSurface] = useState(String(defaultSurface));

  const stats: PropertyStatistics | null = kind === "all" ? year.all_properties : year[kind];
  const area = Number(surface.replace(",", "."));
  const validArea = Number.isFinite(area) && area >= 9 && area <= 1000;

  if (options.length === 0 || stats?.median_price_per_sqm == null) return null;

  const median = validArea ? roundPrice(stats.median_price_per_sqm * area) : null;
  const low = validArea && stats.lower_quartile_price_per_sqm !== null ? roundPrice(stats.lower_quartile_price_per_sqm * area) : null;
  const high = validArea && stats.upper_quartile_price_per_sqm !== null ? roundPrice(stats.upper_quartile_price_per_sqm * area) : null;

  return (
    <div className="card budget">
      <h3 className="card-title">Estimer un budget</h3>
      <div className="budget-form">
        <label className="field" htmlFor={`${id}-surface`}>
          <span>Surface</span>
          <span className="input-suffix">
            <input
              id={`${id}-surface`}
              inputMode="decimal"
              value={surface}
              onChange={(event) => setSurface(event.target.value)}
              aria-invalid={!validArea}
              aria-describedby={`${id}-hint`}
            />
            <span aria-hidden="true">m²</span>
          </span>
        </label>
        {options.length > 1 && (
          <fieldset className="segmented">
            <legend className="sr-only">Type de bien</legend>
            {options.map((option) => (
              <label key={option} className={kind === option ? "is-active" : undefined}>
                <input
                  type="radio"
                  name={`${id}-kind`}
                  value={option}
                  checked={kind === option}
                  onChange={() => setKind(option)}
                />
                {KIND_LABELS[option]}
              </label>
            ))}
          </fieldset>
        )}
      </div>

      {validArea && median !== null ? (
        <div className="budget-result" aria-live="polite">
          <span className="budget-label">Prix au niveau médian du quartier</span>
          <strong className="budget-value">{formatInteger(median)} €</strong>
          {low !== null && high !== null && (
            <span className="budget-range">
              La moitié des ventes comparables : entre {formatInteger(low)} € et {formatInteger(high)} €
            </span>
          )}
        </div>
      ) : (
        <p className="feedback error" role="alert">Saisissez une surface entre 9 et 1 000 m².</p>
      )}
      <p id={`${id}-hint`} className="card-source">
        Ordre de grandeur calculé à partir des prix au m² des ventes {year.reference_year} du quartier.
        Ne remplace pas une estimation professionnelle (état, étage, extérieur…).
      </p>
    </div>
  );
}
