import { useState } from "react";

import { Icon } from "@/components/Icon";
import { MapEmbed } from "@/components/MapEmbed";
import type { GeocodingResult, GeographyResponse, SavedLocation } from "@/types/geocoding";

interface DashboardHeaderProps {
  selected: GeocodingResult;
  geography: GeographyResponse | null;
  isResolving: boolean;
  saved: SavedLocation | null;
  isSaving: boolean;
  isFavorite: boolean;
  onSave: () => void;
  onRemoveFavorite: () => void;
  onExport?: () => void;
}

export function DashboardHeader({
  selected,
  geography,
  isResolving,
  saved,
  isSaving,
  isFavorite,
  onSave,
  onRemoveFavorite,
  onExport,
}: DashboardHeaderProps) {
  const trail = [
    geography?.region?.name,
    geography?.department?.name,
    geography?.commune?.name,
  ].filter((name): name is string => Boolean(name));
  const irisName = geography?.iris?.name ?? geography?.iris?.code ?? null;
  const [shareState, setShareState] = useState<"idle" | "copied" | "failed">("idle");

  async function share() {
    const url = window.location.href;
    try {
      if (navigator.share) {
        await navigator.share({ title: `${selected.label} — Adresia`, url });
        return;
      }
      await navigator.clipboard.writeText(url);
      setShareState("copied");
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return;
      setShareState("failed");
    }
    window.setTimeout(() => setShareState("idle"), 2500);
  }

  return (
    <header className="dash-header">
      <MapEmbed
        latitude={selected.latitude}
        longitude={selected.longitude}
        title={`Carte autour de ${selected.label}`}
      />
      <div className="dash-header-body">
        <p className="eyebrow"><Icon name="pin" size={15} /> Adresse analysée</p>
        <h1 className="dash-title">{selected.label}</h1>
        {isResolving ? (
          <p className="breadcrumb muted">Rattachement au territoire en cours…</p>
        ) : (
          <ol className="breadcrumb" aria-label="Rattachement territorial">
            {trail.map((name) => (
              <li key={name}>{name}</li>
            ))}
            {irisName !== null && <li className="current">Quartier {irisName}</li>}
          </ol>
        )}
        <div className="dash-actions" role="toolbar" aria-label="Actions sur cette adresse">
          <button
            type="button"
            className={`btn btn-primary btn-save${isFavorite ? " is-saved" : ""}`}
            onClick={isFavorite ? onRemoveFavorite : onSave}
            disabled={isSaving}
            aria-pressed={isFavorite}
            title={isFavorite ? "Retirer des adresses enregistrées" : undefined}
          >
            <Icon name="heart" size={18} />
            {isSaving ? "Enregistrement…" : isFavorite ? "Enregistrée" : "Enregistrer"}
          </button>
          <a className="btn btn-ghost" href={`/comparer?a=${encodeURIComponent(selected.label)}`}>
            <Icon name="compare" size={18} />
            <span>Comparer</span>
          </a>
          <button type="button" className="btn btn-ghost" onClick={() => void share()}>
            <Icon name="share" size={18} />
            <span aria-live="polite">
              {shareState === "copied" ? "Lien copié" : shareState === "failed" ? "Copie impossible" : "Partager"}
            </span>
          </button>
          <button type="button" className="btn btn-ghost" onClick={() => window.print()}>
            <Icon name="print" size={18} />
            <span>Imprimer</span>
          </button>
          {onExport && (
            <button type="button" className="btn btn-ghost" onClick={onExport} disabled={isResolving}>
              <Icon name="download" size={18} />
              <span>Exporter (CSV)</span>
            </button>
          )}
        </div>
        <details className="tech-details">
          <summary>Détails techniques</summary>
          <dl>
            <div>
              <dt>Quartier</dt>
              <dd>
                Unité statistique de l’INSEE (IRIS) d’environ 2 000 habitants
                {geography?.iris?.code ? `, code ${geography.iris.code}` : ""}.
              </dd>
            </div>
            <div><dt>Coordonnées</dt><dd>{selected.latitude}, {selected.longitude}</dd></div>
            {selected.ban_id !== null && (
              <div><dt>Base Adresse Nationale</dt><dd>{selected.ban_id}</dd></div>
            )}
          </dl>
        </details>
      </div>
    </header>
  );
}
