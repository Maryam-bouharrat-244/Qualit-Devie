"use client";

import { useEffect, useRef, useState } from "react";

import { Icon } from "@/components/Icon";
import type { IconName } from "@/components/Icon";
import { MapEmbed } from "@/components/MapEmbed";
import {
  findIndicator,
  formatDecimal,
  formatIndicator,
  formatInteger,
  formatSignedPercent,
} from "@/lib/format";
import { loadNeighborhood } from "@/lib/neighborhood";
import type { NeighborhoodData } from "@/lib/neighborhood";
import { creditLine, photo } from "@/lib/photos";
import { essentialNeeds, hasAmenities, needsWithinShortWalk, SHORT_WALK_MINUTES, walkingMinutes } from "@/lib/proximity";
import { searchAddresses } from "@/services/api";
import type { GeocodingResult } from "@/types/geocoding";

type Slot = "a" | "b";

interface SlotState {
  data: NeighborhoodData | null;
  loading: boolean;
  error: string | null;
}

const EMPTY: SlotState = { data: null, loading: false, error: null };
const COMPARE_PHOTO = photo("comparer");

interface Row {
  label: string;
  value: (data: NeighborhoodData) => string | null;
}

interface Group {
  title: string;
  icon: IconName;
  tone: string;
  rows: Row[];
}

function indicatorRow(label: string, code: string): Row {
  return {
    label,
    value: (data) => {
      const indicator = findIndicator(data.indicators, code);
      return indicator?.value != null ? formatIndicator(indicator) : null;
    },
  };
}

function essentialMinutes(data: NeighborhoodData, key: string): string | null {
  if (!hasAmenities(data.amenities) || data.amenities === null) return null;
  const need = essentialNeeds(data.amenities).find((item) => item.key === key);
  const minutes = need?.nearest ? walkingMinutes(need.nearest) : null;
  return minutes === null ? null : `${minutes} min`;
}

const GROUPS: Group[] = [
  {
    title: "Immobilier",
    icon: "home",
    tone: "sage",
    rows: [
      {
        label: "Prix médian au m²",
        value: (data) => {
          const price = data.market?.years[0]?.all_properties?.median_price_per_sqm;
          return price != null ? `${formatInteger(price)} €/m²` : null;
        },
      },
      {
        label: "Évolution sur un an",
        value: (data) => {
          const evolution = data.market?.years[0]?.price_evolution_percent;
          return evolution != null ? formatSignedPercent(evolution) : null;
        },
      },
      {
        label: "Ventes sur l’année",
        value: (data) => {
          const latest = data.market?.years[0];
          return latest?.all_properties ? `${formatInteger(latest.all_properties.transaction_count)} (${latest.reference_year})` : null;
        },
      },
    ],
  },
  {
    title: "Population et revenus",
    icon: "people",
    tone: "sand",
    rows: [
      indicatorRow("Habitants", "population_total"),
      indicatorRow("Densité", "population_density"),
      indicatorRow("Revenu médian", "median_income_per_consumption_unit"),
      indicatorRow("Taux de pauvreté", "poverty_rate"),
      indicatorRow("Taille moyenne des ménages", "average_household_size"),
      indicatorRow("Logements vacants", "vacancy_rate"),
    ],
  },
  {
    title: "Vie quotidienne à pied",
    icon: "walk",
    tone: "sky",
    rows: [
      {
        label: `Essentiels à moins de ${SHORT_WALK_MINUTES} min`,
        value: (data) => {
          if (!hasAmenities(data.amenities) || data.amenities === null) return null;
          const needs = essentialNeeds(data.amenities);
          return `${needsWithinShortWalk(needs)} sur ${needs.length}`;
        },
      },
      { label: "Santé (pharmacie, médecin…)", value: (data) => essentialMinutes(data, "health") },
      { label: "Courses", value: (data) => essentialMinutes(data, "groceries") },
      { label: "École", value: (data) => essentialMinutes(data, "school") },
      { label: "Transports en commun", value: (data) => essentialMinutes(data, "transit") },
    ],
  },
  {
    title: "Environnement et avis",
    icon: "leaf",
    tone: "mint",
    rows: [
      {
        label: "Risques recensés (commune)",
        value: (data) => {
          if (data.environment === null) return null;
          const count =
            data.environment.natural_risks.observations.length +
            data.environment.technological_risks.observations.length;
          return count > 0 ? String(count) : null;
        },
      },
      {
        label: "Avis d’habitants",
        value: (data) => {
          const summary = data.reviewSummary;
          if (summary === null) return null;
          if (summary.overall_average != null) {
            return `${formatDecimal(summary.overall_average)} / 5 (${summary.published_count})`;
          }
          return `${summary.published_count} avis`;
        },
      },
    ],
  },
];

function AddressPicker({
  slot,
  state,
  onPick,
}: {
  slot: Slot;
  state: SlotState;
  onPick: (result: GeocodingResult) => void;
}) {
  const [query, setQuery] = useState("");
  const [suggestions, setSuggestions] = useState<GeocodingResult[]>([]);
  const timer = useRef<number | undefined>(undefined);
  const latest = useRef(0);
  const inputId = `compare-${slot}`;

  function change(value: string) {
    setQuery(value);
    window.clearTimeout(timer.current);
    const trimmed = value.trim();
    if (trimmed.length < 3) {
      latest.current += 1;
      setSuggestions([]);
      return;
    }
    timer.current = window.setTimeout(async () => {
      const current = ++latest.current;
      try {
        const response = await searchAddresses(trimmed);
        if (current === latest.current) setSuggestions(response.results.slice(0, 5));
      } catch {
        if (current === latest.current) setSuggestions([]);
      }
    }, 300);
  }

  useEffect(() => () => window.clearTimeout(timer.current), []);

  const label = slot === "a" ? "Adresse A" : "Adresse B";

  return (
    <div className={`compare-slot slot-${slot}`}>
      <div className="compare-slot-head">
        <span className="compare-badge" aria-hidden="true">{slot.toUpperCase()}</span>
        <label htmlFor={inputId}>{label}</label>
      </div>
      <div className="search-controls compact-search">
        <span className="search-icon"><Icon name="search" size={18} /></span>
        <input
          id={inputId}
          type="search"
          value={query}
          maxLength={200}
          autoComplete="street-address"
          placeholder={state.data ? state.data.address.label : "Saisissez une adresse…"}
          onChange={(event) => change(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Escape") setSuggestions([]);
          }}
        />
      </div>
      {suggestions.length > 0 && (
        <ul className="search-results" aria-label={`Suggestions pour l’${label.toLowerCase()}`}>
          {suggestions.map((result) => (
            <li key={result.selection_id}>
              <button
                type="button"
                onClick={() => {
                  setSuggestions([]);
                  setQuery("");
                  onPick(result);
                }}
              >
                <span>{result.label}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      {state.loading && <p className="compare-status" role="status">Chargement des données…</p>}
      {state.error && <p className="feedback error" role="alert">{state.error}</p>}
      {state.data && !state.loading && (
        <div className="compare-selected">
          <MapEmbed
            latitude={state.data.address.latitude}
            longitude={state.data.address.longitude}
            title={`Carte autour de ${state.data.address.label}`}
          />
          <div>
            <strong>{state.data.address.label}</strong>
            <small>
              {[state.data.geography.commune?.name, state.data.geography.iris?.name ? `Quartier ${state.data.geography.iris.name}` : null]
                .filter(Boolean)
                .join(" · ")}
            </small>
            <a className="link-button" href={`/?adresse=${encodeURIComponent(state.data.address.label)}`}>
              Voir l’analyse complète
            </a>
          </div>
        </div>
      )}
    </div>
  );
}

function readParam(name: Slot): string | null {
  const value = new URLSearchParams(window.location.search).get(name);
  return value && value.trim().length >= 3 ? value.trim() : null;
}

export function CompareWorkspace() {
  const [slots, setSlots] = useState<Record<Slot, SlotState>>({ a: EMPTY, b: EMPTY });
  const tokens = useRef<Record<Slot, number>>({ a: 0, b: 0 });

  function update(slot: Slot, next: SlotState) {
    setSlots((previous) => ({ ...previous, [slot]: next }));
  }

  async function pick(slot: Slot, result: GeocodingResult, syncUrl = true) {
    const token = ++tokens.current[slot];
    update(slot, { data: null, loading: true, error: null });
    if (syncUrl) {
      const params = new URLSearchParams(window.location.search);
      params.set(slot, result.label);
      window.history.replaceState(null, "", `/comparer?${params.toString()}`);
    }
    try {
      const data = await loadNeighborhood(result);
      if (token === tokens.current[slot]) update(slot, { data, loading: false, error: null });
    } catch (error) {
      if (token === tokens.current[slot]) {
        update(slot, {
          data: null,
          loading: false,
          error: error instanceof Error ? error.message : "Les données n’ont pas pu être chargées.",
        });
      }
    }
  }

  async function pickFromLabel(slot: Slot, label: string) {
    update(slot, { data: null, loading: true, error: null });
    try {
      const response = await searchAddresses(label);
      const first = response.results[0];
      if (first) await pick(slot, first, false);
      else update(slot, { data: null, loading: false, error: `Adresse introuvable : ${label}` });
    } catch (error) {
      update(slot, { data: null, loading: false, error: error instanceof Error ? error.message : "Recherche impossible." });
    }
  }

  useEffect(() => {
    for (const slot of ["a", "b"] as const) {
      const label = readParam(slot);
      if (label) void pickFromLabel(slot, label);
    }
    // Initial load only: later changes come from the pickers.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const a = slots.a.data;
  const b = slots.b.data;
  const ready = a !== null || b !== null;

  return (
    <>
      <section className="hero-band compare-hero" aria-labelledby="compare-title">
        <div className="compare-intro">
          <div>
            <p className="hero-eyebrow"><Icon name="compare" size={16} /> Comparateur</p>
            <h1 id="compare-title">Comparez deux adresses, <span>côte à côte.</span></h1>
            <p className="hero-lead">
              Mêmes indicateurs, mêmes sources, sans note globale : vous pesez vous-même ce qui compte
              pour vous.
            </p>
          </div>
          <figure className="compare-photo">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={COMPARE_PHOTO.file} alt="Le canal de Sète et le quai Adolphe-Merle" width={1200} height={750} />
            <figcaption className="photo-credit">
              <a href={COMPARE_PHOTO.source} target="_blank" rel="noopener noreferrer">{creditLine(COMPARE_PHOTO)}</a>
            </figcaption>
          </figure>
        </div>
        <div className="compare-pickers">
          <AddressPicker slot="a" state={slots.a} onPick={(result) => void pick("a", result)} />
          <AddressPicker slot="b" state={slots.b} onPick={(result) => void pick("b", result)} />
        </div>
      </section>

      {ready ? (
        <section className="compare-table-wrap" aria-label="Comparaison des indicateurs">
          {GROUPS.map((group) => (
            <div key={group.title} className="compare-group">
              <h2 className="compare-group-title">
                <span className={`panel-icon tone-${group.tone}`}><Icon name={group.icon} /></span>
                {group.title}
              </h2>
              <table className="compare-table">
                <caption className="sr-only">{group.title} : adresse A et adresse B</caption>
                <thead>
                  <tr>
                    <th scope="col">Indicateur</th>
                    <th scope="col"><span className="compare-badge">A</span></th>
                    <th scope="col"><span className="compare-badge">B</span></th>
                  </tr>
                </thead>
                <tbody>
                  {group.rows.map((row) => {
                    const valueA = a ? row.value(a) : null;
                    const valueB = b ? row.value(b) : null;
                    return (
                      <tr key={row.label}>
                        <th scope="row">{row.label}</th>
                        <td className={valueA === null ? "is-empty" : undefined}>{a ? valueA ?? "Non disponible" : "—"}</td>
                        <td className={valueB === null ? "is-empty" : undefined}>{b ? valueB ?? "Non disponible" : "—"}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ))}
          <p className="source-note">
            Sources : INSEE, ventes immobilières (DVF), OpenStreetMap, Géorisques. Les temps de marche
            sont estimés à vol d’oiseau. « Non disponible » signifie que la donnée n’est pas publiée ou
            pas encore intégrée pour ce secteur.
          </p>
        </section>
      ) : (
        <p className="compare-empty">Choisissez deux adresses pour afficher la comparaison.</p>
      )}
    </>
  );
}
