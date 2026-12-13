import type { IndicatorValue, IndicatorsResponse } from "@/types/geocoding";

const integer = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });

export const NOT_DISCLOSED = "Non diffusé";

export function formatInteger(value: number): string {
  return integer.format(value);
}

export function formatDecimal(value: number): string {
  return decimal.format(value);
}

export function formatEurosPerSqm(value: number | null): string {
  return value === null ? NOT_DISCLOSED : `${integer.format(value)} €/m²`;
}

export function formatSignedPercent(value: number | null): string {
  if (value === null) return NOT_DISCLOSED;
  return `${value > 0 ? "+" : ""}${decimal.format(value)} %`;
}

export function indicatorFractionDigits(indicator: IndicatorValue): number {
  if (indicator.unit === "indice") return 3;
  if (
    indicator.code === "average_household_size" ||
    indicator.unit === "personnes/km²" ||
    indicator.unit === "%" ||
    indicator.unit === "pièces"
  ) {
    return 1;
  }
  return 0;
}

// Technical INSEE units translated into wording a non-specialist understands.
const UNIT_LABELS: Record<string, string> = {
  "€/UC": "€ par an",
  indice: "",
  "personnes/km²": "hab./km²",
};

export function formatIndicator(indicator: IndicatorValue): string {
  if (indicator.value === null) return NOT_DISCLOSED;
  const formatted = new Intl.NumberFormat("fr-FR", {
    maximumFractionDigits: indicatorFractionDigits(indicator),
  }).format(indicator.value);
  const unit = UNIT_LABELS[indicator.unit] ?? indicator.unit;
  return unit ? `${formatted} ${unit}` : formatted;
}

export function indicatorSourceLabel(indicator: IndicatorValue): string {
  const source = indicator.source_id.includes("FILOSOFI") ? "INSEE Filosofi" : "INSEE";
  return `${source} ${indicator.reference_year}`;
}

export function findIndicator(
  data: IndicatorsResponse | null,
  code: string,
): IndicatorValue | null {
  if (data === null) return null;
  for (const list of Object.values(data.categories)) {
    const match = list.find((indicator) => indicator.code === code);
    if (match !== undefined) return match;
  }
  return null;
}
