"use client";

import { useEffect, useMemo, useState } from "react";

import { MapEmbed, mapOffset } from "@/components/MapEmbed";
import { CATEGORY_LABELS, subcategoryLabel } from "@/lib/proximity";
import { getNearbyAmenities } from "@/services/api";
import type { NearbyAmenity } from "@/types/amenities";

const RADIUS_M = 600;
// Matches the API's default cap on /amenities/nearby results per request.
const RESULT_LIMIT = 100;
const CATEGORIES = [
  { key: "transport", color: "#2b5f99" },
  { key: "health", color: "#b3402e" },
  { key: "food", color: "#b07a1c" },
  { key: "education", color: "#6b4a8a" },
  { key: "leisure", color: "#1f7a4d" },
  { key: "services", color: "#4a524d" },
] as const;

type CategoryKey = (typeof CATEGORIES)[number]["key"];

function colorOf(category: string): string {
  return CATEGORIES.find((item) => item.key === category)?.color ?? "#4a524d";
}

function distanceLabel(distance: number): string {
  return distance >= 1000 ? `${(distance / 1000).toFixed(1).replace(".", ",")} km` : `${Math.round(distance)} m`;
}

export function NeighborhoodMap({ latitude, longitude }: { latitude: number; longitude: number }) {
  const [items, setItems] = useState<NearbyAmenity[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [active, setActive] = useState<Set<CategoryKey>>(new Set(["transport", "health", "food"]));
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    setItems(null);
    setFailed(false);
    Promise.allSettled(CATEGORIES.map((item) => getNearbyAmenities(latitude, longitude, item.key, RADIUS_M))).then(
      (results) => {
        if (cancelled) return;
        const merged = results.flatMap((result) => (result.status === "fulfilled" ? result.value.amenities : []));
        setFailed(results.every((result) => result.status === "rejected"));
        setItems(merged);
      },
    );
    return () => {
      cancelled = true;
    };
  }, [latitude, longitude]);

  const center = { latitude, longitude };
  const visible = useMemo(
    () =>
      (items ?? [])
        .filter((item) => active.has(item.category as CategoryKey))
        .sort((a, b) => a.distance_m - b.distance_m),
    [items, active],
  );
  const counts = useMemo(() => {
    const result = new Map<string, number>();
    for (const item of items ?? []) result.set(item.category, (result.get(item.category) ?? 0) + 1);
    return result;
  }, [items]);
  const current = visible.find((item) => item.source_id === selected) ?? null;

  function toggle(key: CategoryKey) {
    setActive((previous) => {
      const next = new Set(previous);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  if (failed) return null;

  const overlay = (
    <>
      {visible.map((item) => {
        const offset = mapOffset(center, item);
        const isSelected = item.source_id === selected;
        return (
          <button
            key={item.source_id}
            type="button"
            className={`map-marker${isSelected ? " is-selected" : ""}`}
            style={{
              left: `calc(50% + ${Math.round(offset.x)}px)`,
              top: `calc(50% + ${Math.round(offset.y)}px)`,
              background: colorOf(item.category),
            }}
            aria-label={`${subcategoryLabel(item.subcategory)}${item.name ? ` ${item.name}` : ""}, ${distanceLabel(item.distance_m)}`}
            title={item.name ?? subcategoryLabel(item.subcategory)}
            onClick={() => setSelected(isSelected ? null : item.source_id)}
          />
        );
      })}
      {current && (() => {
        const offset = mapOffset(center, current);
        return (
          <div
            className="map-popup"
            style={{ left: `calc(50% + ${Math.round(offset.x)}px)`, top: `calc(50% + ${Math.round(offset.y)}px)` }}
            role="status"
          >
            <strong>{current.name ?? subcategoryLabel(current.subcategory)}</strong>
            <span>
              {subcategoryLabel(current.subcategory)} · {distanceLabel(current.distance_m)}
              {current.walking_minutes !== null ? ` · ${Math.max(1, Math.round(current.walking_minutes))} min à pied` : ""}
            </span>
          </div>
        );
      })()}
    </>
  );

  return (
    <div className="card neighborhood-map">
      <div className="neighborhood-map-head">
        <h3 className="card-title">Carte des équipements à moins de {RADIUS_M} m</h3>
        <div className="map-filters" role="group" aria-label="Types d’équipements affichés">
          {CATEGORIES.map((item) => (
            <button
              key={item.key}
              type="button"
              className="map-filter"
              aria-pressed={active.has(item.key)}
              onClick={() => toggle(item.key)}
            >
              <span className="map-filter-dot" style={{ background: item.color }} aria-hidden="true" />
              {CATEGORY_LABELS[item.key] ?? item.key}
              {items && <small>{(counts.get(item.key) ?? 0) >= RESULT_LIMIT ? `${RESULT_LIMIT}+` : counts.get(item.key) ?? 0}</small>}
            </button>
          ))}
        </div>
      </div>

      <div className="neighborhood-map-body">
        <MapEmbed latitude={latitude} longitude={longitude} title="Carte des équipements autour de l’adresse" overlay={overlay} />
        <div className="map-list">
          {items === null ? (
            <p className="muted">Chargement des équipements…</p>
          ) : visible.length === 0 ? (
            <p className="muted">Aucun équipement de ces types à moins de {RADIUS_M} m dans les données importées.</p>
          ) : (
            <ol>
              {visible.slice(0, 12).map((item) => (
                <li key={item.source_id}>
                  <button
                    type="button"
                    className={item.source_id === selected ? "is-selected" : undefined}
                    onClick={() => setSelected(item.source_id === selected ? null : item.source_id)}
                  >
                    <span className="map-filter-dot" style={{ background: colorOf(item.category) }} aria-hidden="true" />
                    <span className="map-list-name">
                      {item.name ?? subcategoryLabel(item.subcategory)}
                      <small>{subcategoryLabel(item.subcategory)}</small>
                    </span>
                    <span className="map-list-distance">{distanceLabel(item.distance_m)}</span>
                  </button>
                </li>
              ))}
            </ol>
          )}
        </div>
      </div>
      <p className="card-source">Source : OpenStreetMap. Distances à vol d’oiseau ; certains équipements peuvent manquer.</p>
    </div>
  );
}
