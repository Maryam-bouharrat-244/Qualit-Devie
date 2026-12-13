import { essentialNeeds, hasAmenities, subcategoryLabel, walkingMinutes } from "@/lib/proximity";
import type { AmenitiesResponse } from "@/types/amenities";
import type { EnvironmentResponse } from "@/types/environment";
import type { GeographyResponse, IndicatorsResponse } from "@/types/geocoding";
import type { PropertyMarketResponse } from "@/types/property-market";

type Cell = string | number | null | undefined;

const decimal = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2, useGrouping: false });

function cell(value: Cell): string {
  if (value === null || value === undefined) return "";
  if (typeof value === "number") return decimal.format(value);
  // Neutralise spreadsheet formulas (CSV injection) before quoting.
  const text = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value;
  return /[";\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

export function buildNeighborhoodCsv(input: {
  label: string;
  geography: GeographyResponse | null;
  indicators: IndicatorsResponse | null;
  market: PropertyMarketResponse | null;
  amenities: AmenitiesResponse | null;
  environment: EnvironmentResponse | null;
}): string {
  const rows: Cell[][] = [["Rubrique", "Indicateur", "Valeur", "Unité", "Année", "Source"]];
  rows.push(["Adresse", "Adresse analysée", input.label, "", "", "Base Adresse Nationale"]);
  if (input.geography?.commune) rows.push(["Adresse", "Commune", input.geography.commune.name, "", "", "IGN"]);
  if (input.geography?.iris) rows.push(["Adresse", "Quartier (IRIS)", input.geography.iris.name ?? input.geography.iris.code, "", "", "INSEE"]);

  for (const year of input.market?.years ?? []) {
    const stats = year.all_properties;
    if (!stats) continue;
    rows.push(["Immobilier", "Prix médian au m² (tous biens)", stats.median_price_per_sqm, "€/m²", year.reference_year, "DVF"]);
    rows.push(["Immobilier", "Nombre de ventes", stats.transaction_count, "ventes", year.reference_year, "DVF"]);
    if (year.apartments?.median_price_per_sqm != null) {
      rows.push(["Immobilier", "Prix médian au m² (appartements)", year.apartments.median_price_per_sqm, "€/m²", year.reference_year, "DVF"]);
    }
    if (year.houses?.median_price_per_sqm != null) {
      rows.push(["Immobilier", "Prix médian au m² (maisons)", year.houses.median_price_per_sqm, "€/m²", year.reference_year, "DVF"]);
    }
  }

  for (const [category, values] of Object.entries(input.indicators?.categories ?? {})) {
    for (const indicator of values) {
      rows.push([`Population (${category})`, indicator.name, indicator.value, indicator.unit, indicator.reference_year, indicator.source_id]);
    }
  }

  if (input.amenities && hasAmenities(input.amenities)) {
    for (const need of essentialNeeds(input.amenities)) {
      const minutes = need.nearest ? walkingMinutes(need.nearest) : null;
      const place = need.nearest
        ? `${subcategoryLabel(need.nearest.subcategory)}${need.nearest.nearest_name ? ` · ${need.nearest.nearest_name}` : ""}`
        : "";
      rows.push(["Proximité", `${need.label} (le plus proche)`, minutes, "min à pied (estimation)", "", `OpenStreetMap ${place}`.trim()]);
    }
  }

  const risks = input.environment
    ? [...input.environment.natural_risks.observations, ...input.environment.technological_risks.observations]
    : [];
  for (const risk of risks) {
    rows.push(["Environnement", risk.phenomenon, risk.indicator ?? "Recensé", "", risk.source.reference_year, risk.source.dataset_name]);
  }

  return rows.map((row) => row.map(cell).join(";")).join("\r\n");
}

export function downloadCsv(filename: string, content: string): void {
  // BOM so Excel opens the UTF-8 file with accents intact.
  const blob = new Blob(["\uFEFF", content], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function slugify(label: string): string {
  return label
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "")
    .slice(0, 60);
}
