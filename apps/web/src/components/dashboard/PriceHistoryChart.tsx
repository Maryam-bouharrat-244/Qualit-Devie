"use client";

import { useState } from "react";

import { formatEurosPerSqm } from "@/lib/format";
import type { AnnualPropertyMarket } from "@/types/property-market";

const WIDTH = 640;
const HEIGHT = 240;
const PAD = { top: 16, right: 16, bottom: 28, left: 56 };

type Kind = "all_properties" | "apartments" | "houses";

const KIND_LABELS: Record<Kind, string> = {
  all_properties: "Tous biens",
  apartments: "Appartements",
  houses: "Maisons",
};

function seriesFor(years: AnnualPropertyMarket[], kind: Kind) {
  return years
    .filter((year) => year[kind]?.median_price_per_sqm != null)
    .map((year) => ({ year: year.reference_year, value: year[kind]?.median_price_per_sqm ?? 0 }))
    .sort((a, b) => a.year - b.year);
}

export function PriceHistoryChart({ years }: { years: AnnualPropertyMarket[] }) {
  const kinds = (["all_properties", "apartments", "houses"] as const).filter(
    (kind) => seriesFor(years, kind).length >= 2,
  );
  const [kind, setKind] = useState<Kind>("all_properties");
  const points = seriesFor(years, kinds.includes(kind) ? kind : "all_properties");

  if (points.length < 2) {
    return <p className="empty">Historique insuffisant pour tracer une évolution.</p>;
  }

  const values = points.map((point) => point.value);
  const step = Math.max(100, Math.ceil((Math.max(...values) * 1.08) / 3 / 100) * 100);
  const high = step * 3;
  const innerWidth = WIDTH - PAD.left - PAD.right;
  const innerHeight = HEIGHT - PAD.top - PAD.bottom;
  const slot = innerWidth / points.length;
  const barWidth = Math.min(44, slot * 0.62);
  const x = (index: number) => PAD.left + slot * index + (slot - barWidth) / 2;
  const y = (value: number) => PAD.top + (1 - value / high) * innerHeight;

  const ticks = [0, 1, 2, 3].map((index) => step * index);
  const labelEvery = points.length > 8 ? 2 : 1;
  const first = points[0];
  const last = points[points.length - 1];
  const lastIndex = points.length - 1;

  return (
    <figure>
      <figcaption className="chart-caption">
        <strong>Prix médian au m²</strong>
        <span>
          {first.year} – {last.year}
        </span>
      </figcaption>
      {kinds.length > 1 && (
        <div className="segmented chart-kinds" role="group" aria-label="Type de bien">
          {kinds.map((option) => (
            <button
              key={option}
              type="button"
              className={option === kind ? "is-active" : undefined}
              aria-pressed={option === kind}
              onClick={() => setKind(option)}
            >
              {KIND_LABELS[option]}
            </button>
          ))}
        </div>
      )}
      <svg
        className="chart-svg"
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label={`Prix médian au m² de ${first.year} (${formatEurosPerSqm(first.value)}) à ${last.year} (${formatEurosPerSqm(last.value)})`}
      >
        <defs>
          <pattern id="bar-hatch" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="6" height="6" fill="#1f6b49" />
            <line x1="0" y1="0" x2="0" y2="6" stroke="#3f8f68" strokeWidth="2.4" />
          </pattern>
        </defs>
        {ticks.map((tick) => (
          <g key={tick}>
            <line className="chart-grid" x1={PAD.left} x2={WIDTH - PAD.right} y1={y(tick)} y2={y(tick)} />
            <text className="chart-label" x={PAD.left - 8} y={y(tick) + 4} textAnchor="end">
              {Math.round(tick).toLocaleString("fr-FR")}
            </text>
          </g>
        ))}
        {points.map((point, index) => {
          const isLast = index === lastIndex;
          const top = y(point.value);
          return (
            <g key={point.year}>
              <rect
                className={isLast ? "chart-bar is-current" : "chart-bar"}
                x={x(index)}
                y={top}
                width={barWidth}
                height={PAD.top + innerHeight - top}
                rx={8}
                fill={isLast ? "url(#bar-hatch)" : undefined}
              >
                <title>{`${point.year} : ${formatEurosPerSqm(point.value)}`}</title>
              </rect>
              {index % labelEvery === 0 && (
                <text className="chart-label" x={x(index) + barWidth / 2} y={HEIGHT - 8} textAnchor="middle">
                  {point.year}
                </text>
              )}
            </g>
          );
        })}
        <g transform={`translate(${Math.min(x(lastIndex) + barWidth / 2, WIDTH - PAD.right - 52)}, ${y(last.value) - 14})`}>
          <rect className="chart-tip" x={-52} y={-24} width={104} height={26} rx={8} />
          <text className="chart-tip-text" x={0} y={-6} textAnchor="middle">
            {formatEurosPerSqm(last.value)}
          </text>
        </g>
      </svg>
    </figure>
  );
}
