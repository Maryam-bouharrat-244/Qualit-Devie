"use client";

import { useEffect, useState } from "react";

import { formatInteger } from "@/lib/format";
import { getCommunePropertyMarket } from "@/services/api";
import type { AnnualPropertyMarket, CommunePropertyMarket } from "@/types/property-market";

type Row = { label: string; neighborhood: number | null; commune: number | null };

function differenceLabel(neighborhood: number, commune: number): string {
  const percent = Math.round((neighborhood / commune - 1) * 100);
  if (percent === 0) return "au niveau de la commune";
  return `${Math.abs(percent)} % ${percent > 0 ? "au-dessus" : "en dessous"} de la commune`;
}

// Neutral context only: being above or below the commune median is not presented as good or bad.
export function CommuneComparison({ inseeCode, latest }: { inseeCode: string; latest: AnnualPropertyMarket }) {
  const [commune, setCommune] = useState<CommunePropertyMarket | null>(null);

  useEffect(() => {
    let cancelled = false;
    getCommunePropertyMarket(inseeCode)
      .then((data) => {
        if (!cancelled) setCommune(data);
      })
      .catch(() => undefined);
    return () => {
      cancelled = true;
    };
  }, [inseeCode]);

  const year = commune?.years.find((item) => item.reference_year === latest.reference_year);
  if (!commune || !year) return null;

  const rows: Row[] = [
    { label: "Tous biens", neighborhood: latest.all_properties?.median_price_per_sqm ?? null, commune: year.all_properties?.median_price_per_sqm ?? null },
    { label: "Appartements", neighborhood: latest.apartments?.median_price_per_sqm ?? null, commune: year.apartments?.median_price_per_sqm ?? null },
    { label: "Maisons", neighborhood: latest.houses?.median_price_per_sqm ?? null, commune: year.houses?.median_price_per_sqm ?? null },
  ].filter((row) => row.neighborhood !== null && row.commune !== null);
  if (rows.length === 0) return null;

  const scale = Math.max(...rows.flatMap((row) => [row.neighborhood ?? 0, row.commune ?? 0]));

  return (
    <div className="card commune-compare">
      <h3 className="card-title">Le quartier face à {commune.name}</h3>
      <ul>
        {rows.map((row) => (
          <li key={row.label}>
            <div className="commune-compare-head">
              <strong>{row.label}</strong>
              <span>{differenceLabel(row.neighborhood as number, row.commune as number)}</span>
            </div>
            <div className="commune-bar">
              <span className="commune-bar-label">Quartier</span>
              <span className="commune-bar-track">
                <span className="commune-bar-fill is-neighborhood" style={{ width: `${((row.neighborhood as number) / scale) * 100}%` }} />
              </span>
              <span className="commune-bar-value">{formatInteger(row.neighborhood as number)} €/m²</span>
            </div>
            <div className="commune-bar">
              <span className="commune-bar-label">Commune</span>
              <span className="commune-bar-track">
                <span className="commune-bar-fill" style={{ width: `${((row.commune as number) / scale) * 100}%` }} />
              </span>
              <span className="commune-bar-value">{formatInteger(row.commune as number)} €/m²</span>
            </div>
          </li>
        ))}
      </ul>
      <p className="card-source">
        Prix médians au m² des ventes {latest.reference_year} · commune entière :{" "}
        {formatInteger(year.all_properties?.transaction_count ?? 0)} ventes.
      </p>
    </div>
  );
}
