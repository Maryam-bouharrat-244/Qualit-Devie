"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent, KeyboardEvent } from "react";

import { NeighborhoodDashboard } from "@/components/dashboard/NeighborhoodDashboard";
import { Icon } from "@/components/Icon";
import type { IconName } from "@/components/Icon";
import { creditLine, photo } from "@/lib/photos";
import {
  getAmenitiesByCoordinates,
  getEnvironmentByCoordinates,
  getIrisIndicators,
  getIrisPropertyMarket,
  getIrisReviewSummary,
  getIrisReviews,
  getLocationAmenities,
  getLocationEnvironment,
  getLocationIndicators,
  getLocationPropertyMarket,
  resolveGeography,
  saveLocation,
  searchAddresses,
} from "@/services/api";
import type { AmenitiesResponse } from "@/types/amenities";
import type { EnvironmentResponse } from "@/types/environment";
import type {
  GeocodingResult,
  GeographyResponse,
  IndicatorsResponse,
  SavedLocation,
} from "@/types/geocoding";
import type { PropertyMarketResponse } from "@/types/property-market";
import type { ReviewSummary, ReviewsPage } from "@/types/reviews";

// Examples point at communes whose data is actually imported, so a first try never lands on empty sections.
const EXAMPLE_ADDRESSES = [
  { label: "Paris — rue de Rivoli", query: "10 rue de Rivoli Paris" },
  { label: "Éragny-sur-Oise — rue du Chemin Vert", query: "17 rue du Chemin Vert Éragny" },
  { label: "Sète — quai de la République", query: "2 quai de la République Sète" },
];

const CATEGORIES: { icon: IconName; tone: string; title: string; text: string; photo?: string }[] = [
  { icon: "home", tone: "sage", title: "Immobilier", text: "Prix au m² et évolution sur dix ans", photo: "immobilier" },
  { icon: "people", tone: "sand", title: "Population et revenus", text: "Âges, ménages, logements, revenus", photo: "population" },
  { icon: "walk", tone: "sky", title: "Proximité à pied", text: "Pharmacie, courses, école, transports", photo: "proximite" },
  { icon: "leaf", tone: "mint", title: "Environnement", text: "Risques naturels et technologiques", photo: "environnement" },
  { icon: "chat", tone: "plum", title: "Avis d’habitants", text: "Témoignages modérés, présentés à part", photo: "avis" },
  { icon: "shield", tone: "clay", title: "Sources officielles", text: "INSEE, DVF, Géorisques, OpenStreetMap" },
];

const HERO_PHOTO = photo("hero-paris");
const RECENT_KEY = "adresia-recent";
const FAVORITES_KEY = "adresia-favorites";
const RECENT_LIMIT = 5;
const FAVORITES_LIMIT = 12;
const SUGGEST_DELAY_MS = 300;

function readList(key: string, limit: number): string[] {
  try {
    const parsed: unknown = JSON.parse(window.localStorage.getItem(key) ?? "[]");
    return Array.isArray(parsed) ? parsed.filter((item): item is string => typeof item === "string").slice(0, limit) : [];
  } catch {
    return [];
  }
}

function writeList(key: string, values: string[]) {
  try {
    window.localStorage.setItem(key, JSON.stringify(values));
  } catch {
    // Storage can be full or disabled (private mode); lists then live for the session only.
  }
}

function readRecent(): string[] {
  return readList(RECENT_KEY, RECENT_LIMIT);
}

function addressFromUrl(): string | null {
  const value = new URLSearchParams(window.location.search).get("adresse");
  return value && value.trim().length >= 3 ? value.trim() : null;
}

export function SearchWorkspace() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<GeocodingResult[]>([]);
  const [selected, setSelected] = useState<GeocodingResult | null>(null);
  const [saved, setSaved] = useState<SavedLocation | null>(null);
  const [geography, setGeography] = useState<GeographyResponse | null>(null);
  const [indicators, setIndicators] = useState<IndicatorsResponse | null>(null);
  const [propertyMarket, setPropertyMarket] = useState<PropertyMarketResponse | null>(null);
  const [environment, setEnvironment] = useState<EnvironmentResponse | null>(null);
  const [amenities, setAmenities] = useState<AmenitiesResponse | null>(null);
  const [reviews, setReviews] = useState<ReviewsPage | null>(null);
  const [reviewSummary, setReviewSummary] = useState<ReviewSummary | null>(null);
  const [isSearching, setIsSearching] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isResolving, setIsResolving] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [recent, setRecent] = useState<string[]>([]);
  const [favorites, setFavorites] = useState<string[]>([]);
  const requestId = useRef(0);
  const selectionId = useRef(0);
  const suggestTimer = useRef<number | undefined>(undefined);

  function resetDetails() {
    setSaved(null);
    setGeography(null);
    setIndicators(null);
    setPropertyMarket(null);
    setEnvironment(null);
    setAmenities(null);
    setReviews(null);
    setReviewSummary(null);
  }

  async function handleSearch(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await runSearch(query);
  }

  function goHome() {
    requestId.current += 1;
    selectionId.current += 1;
    window.clearTimeout(suggestTimer.current);
    setSelected(null);
    setResults([]);
    setHasSearched(false);
    setError(null);
    resetDetails();
    document.title = "Adresia — Comprenez votre adresse";
  }

  async function runSearch(rawQuery: string, openFirstResult = false, updateUrl = true) {
    const normalizedQuery = rawQuery.trim();
    if (normalizedQuery.length < 3) {
      setError("Saisissez une adresse d’au moins trois caractères, par exemple « 10 rue de Rivoli, Paris ».");
      return;
    }

    const current = ++requestId.current;
    selectionId.current += 1;
    window.clearTimeout(suggestTimer.current);
    setIsSearching(true);
    setError(null);
    setSelected(null);
    resetDetails();
    try {
      const response = await searchAddresses(normalizedQuery);
      if (current !== requestId.current) return;
      setResults(response.results);
      if (openFirstResult && response.results.length > 0) void handleSelection(response.results[0], updateUrl);
    } catch (searchError) {
      if (current !== requestId.current) return;
      setResults([]);
      setError(searchError instanceof Error ? searchError.message : "La recherche a échoué.");
    } finally {
      if (current === requestId.current) {
        setHasSearched(true);
        setIsSearching(false);
      }
    }
  }

  const suggest = useCallback(async (value: string) => {
    const current = ++requestId.current;
    try {
      const response = await searchAddresses(value);
      if (current === requestId.current) {
        setResults(response.results);
        setHasSearched(true);
      }
    } catch {
      // Suggestions are best-effort; an explicit search still reports errors.
    }
  }, []);

  function handleQueryChange(value: string) {
    setQuery(value);
    window.clearTimeout(suggestTimer.current);
    if (selected !== null) return;
    const trimmed = value.trim();
    if (trimmed.length < 3) {
      requestId.current += 1;
      setResults([]);
      setHasSearched(false);
      return;
    }
    suggestTimer.current = window.setTimeout(() => void suggest(trimmed), SUGGEST_DELAY_MS);
  }

  useEffect(() => {
    setRecent(readRecent());
    setFavorites(readList(FAVORITES_KEY, FAVORITES_LIMIT));
    const initial = addressFromUrl();
    if (initial) {
      setQuery(initial);
      void runSearch(initial, true, false);
    }
    function onPopState() {
      const address = addressFromUrl();
      if (address) {
        setQuery(address);
        void runSearch(address, true, false);
      } else {
        setQuery("");
        goHome();
      }
    }
    window.addEventListener("popstate", onPopState);
    return () => {
      window.removeEventListener("popstate", onPopState);
      window.clearTimeout(suggestTimer.current);
    };
    // Runs once: the URL is the source of truth on load and on history navigation.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function rememberAddress(label: string) {
    const next = [label, ...readRecent().filter((item) => item !== label)].slice(0, RECENT_LIMIT);
    writeList(RECENT_KEY, next);
    setRecent(next);
  }

  function updateFavorites(next: string[]) {
    const limited = next.slice(0, FAVORITES_LIMIT);
    writeList(FAVORITES_KEY, limited);
    setFavorites(limited);
  }

  function removeFavorite(label: string) {
    updateFavorites(favorites.filter((item) => item !== label));
  }

  async function handleSave() {
    if (selected === null) return;
    updateFavorites([selected.label, ...favorites.filter((item) => item !== selected.label)]);

    setIsSaving(true);
    setError(null);
    try {
      const location = await saveLocation(selected.selection_id);
      setSaved(location);
      setGeography(location.geography);
      const [locationIndicators, locationMarket, locationEnvironment, locationAmenities] =
        await Promise.all([
          getLocationIndicators(location.id),
          getLocationPropertyMarket(location.id),
          getLocationEnvironment(location.id),
          getLocationAmenities(location.id),
        ]);
      setIndicators(locationIndicators);
      setPropertyMarket(locationMarket);
      setEnvironment(locationEnvironment);
      setAmenities(locationAmenities);
    } catch (saveError) {
      setError(saveError instanceof Error ? saveError.message : "L’enregistrement a échoué.");
    } finally {
      setIsSaving(false);
    }
  }

  async function handleSelection(result: GeocodingResult, updateUrl = true) {
    const current = ++selectionId.current;
    const isCurrent = () => current === selectionId.current;
    window.clearTimeout(suggestTimer.current);
    setSelected(result);
    setQuery(result.label);
    resetDetails();
    setError(null);
    setIsResolving(true);
    rememberAddress(result.label);
    if (updateUrl) {
      window.history.pushState(null, "", `/?adresse=${encodeURIComponent(result.label)}`);
    }
    document.title = `${result.label} — Adresia`;
    window.scrollTo({ top: 0 });
    try {
      const resolved = await resolveGeography(result.latitude, result.longitude);
      if (!isCurrent()) return;
      setGeography(resolved);
      const environmentRequest = getEnvironmentByCoordinates(result.latitude, result.longitude);
      const amenitiesRequest = getAmenitiesByCoordinates(result.latitude, result.longitude);
      if (resolved.iris !== null) {
        const [irisIndicators, irisMarket, irisReviews, irisReviewSummary] = await Promise.all([
          getIrisIndicators(resolved.iris.code),
          getIrisPropertyMarket(resolved.iris.code),
          getIrisReviews(resolved.iris.code),
          getIrisReviewSummary(resolved.iris.code),
        ]);
        if (!isCurrent()) return;
        setIndicators(irisIndicators);
        setPropertyMarket(irisMarket);
        setReviews(irisReviews);
        setReviewSummary(irisReviewSummary);
      }
      const [environmentData, amenitiesData] = await Promise.all([environmentRequest, amenitiesRequest]);
      if (!isCurrent()) return;
      setEnvironment(environmentData);
      setAmenities(amenitiesData);
    } catch (resolveError) {
      if (!isCurrent()) return;
      setError(
        resolveError instanceof Error
          ? resolveError.message
          : "Le rattachement géographique a échoué.",
      );
    } finally {
      if (isCurrent()) setIsResolving(false);
    }
  }

  const compact = selected !== null;

  function moveFocus(event: KeyboardEvent<HTMLElement>) {
    const buttons = Array.from(
      document.querySelectorAll<HTMLButtonElement>(".search-results button"),
    );
    if (event.key === "Escape") {
      requestId.current += 1;
      setResults([]);
      document.getElementById("address-query")?.focus();
      return;
    }
    if (buttons.length === 0 || (event.key !== "ArrowDown" && event.key !== "ArrowUp")) return;
    event.preventDefault();
    const index = buttons.indexOf(document.activeElement as HTMLButtonElement);
    if (event.key === "ArrowDown") buttons[Math.min(index + 1, buttons.length - 1)]?.focus();
    else if (index <= 0) document.getElementById("address-query")?.focus();
    else buttons[index - 1]?.focus();
  }

  const resultList = (
    <ul className="search-results" aria-label="Résultats de recherche" onKeyDown={moveFocus}>
      {results.map((result) => (
        <li key={result.selection_id}>
          <button
            type="button"
            aria-current={selected?.selection_id === result.selection_id ? "true" : undefined}
            onClick={() => void handleSelection(result)}
          >
            <span>{result.label}</span>
            {result.score !== null && <small>Pertinence {Math.round(result.score * 100)} %</small>}
          </button>
        </li>
      ))}
    </ul>
  );

  const searchPanel = (
      <section
        className={`search-panel${compact ? " is-compact" : ""}`}
        aria-labelledby="address-search-title"
      >
        <h2 id="address-search-title" className={compact ? "sr-only" : "search-title"}>
          Rechercher une adresse
        </h2>
        <form onSubmit={handleSearch}>
          <label className="sr-only" htmlFor="address-query">
            Adresse
          </label>
          <div className="search-controls">
            <span className="search-icon"><Icon name="search" size={20} /></span>
            <input
              id="address-query"
              name="q"
              type="search"
              minLength={3}
              maxLength={200}
              value={query}
              onChange={(event) => handleQueryChange(event.target.value)}
              onKeyDown={moveFocus}
              aria-describedby="search-hint"
              placeholder="Rechercher une adresse… ex. 10 rue de Rivoli, Paris"
              autoComplete="street-address"
            />
            <button className="btn btn-primary search-submit" type="submit" disabled={isSearching}>
              {isSearching ? "Recherche…" : "Analyser"}
            </button>
          </div>
        </form>
        <p id="search-hint" className="sr-only">
          Des suggestions s’affichent pendant la saisie. Utilisez les flèches pour les parcourir.
        </p>
        <p className="sr-only" aria-live="polite">
          {!compact && hasSearched ? `${results.length} adresse${results.length > 1 ? "s" : ""} proposée${results.length > 1 ? "s" : ""}` : ""}
        </p>

        {!compact && results.length === 0 && (
          <div className="examples">
            <span className="examples-label">Essayer avec :</span>
            {EXAMPLE_ADDRESSES.map((example) => (
              <button
                key={example.query}
                type="button"
                className="example-chip"
                disabled={isSearching}
                onClick={() => {
                  setQuery(example.query);
                  void runSearch(example.query, true);
                }}
              >
                {example.label}
              </button>
            ))}
          </div>
        )}

        {!compact && results.length === 0 && recent.length > 0 && (
          <div className="examples recent">
            <span className="examples-label">Récemment consultées :</span>
            {recent.map((label) => (
              <button
                key={label}
                type="button"
                className="example-chip is-recent"
                disabled={isSearching}
                onClick={() => {
                  setQuery(label);
                  void runSearch(label, true);
                }}
              >
                <Icon name="pin" size={15} />
                {label}
              </button>
            ))}
          </div>
        )}

        {error !== null && <p className="feedback error" role="alert">{error}</p>}

        {hasSearched && !isSearching && results.length === 0 && error === null && (
          <p className="feedback">Aucun résultat pour cette recherche.</p>
        )}

        {results.length > 0 &&
          (compact ? (
            <details className="other-results">
              <summary>Autres adresses proposées ({results.length})</summary>
              {resultList}
            </details>
          ) : (
            resultList
          ))}
      </section>
  );

  return (
    <>
      {compact ? (
        searchPanel
      ) : (
        <div className="hero-band">
          <div className="hero-inner">
            <section className="hero" aria-labelledby="project-title">
              <p className="hero-eyebrow"><Icon name="pin" size={16} /> Analyse d’adresse · données publiques</p>
              <h1 id="project-title">
                Comprenez votre adresse, <span>vivez mieux.</span>
              </h1>
              <p className="hero-lead">
                Prix, population, environnement et services à pied : une vue claire d’un quartier en
                quelques secondes, avec la source de chaque chiffre.
              </p>
              {searchPanel}
              <ul className="trust-badges" aria-label="Engagements">
                <li><Icon name="shield" size={16} /> Sources officielles</li>
                <li><Icon name="heart" size={16} /> Analyse gratuite, sans inscription</li>
                <li><Icon name="leaf" size={16} /> Aucune note arbitraire</li>
              </ul>
            </section>

            <figure className="hero-photo">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={HERO_PHOTO.file}
                alt="Rue Soufflot et le Panthéon, Paris 5e : immeubles haussmanniens et commerces"
                width={1200}
                height={800}
                fetchPriority="high"
              />
              <div className="hero-photo-tag">
                <Icon name="pin" size={18} />
                <div>
                  <strong>Chaque rue a son histoire</strong>
                  <small>Prix, services et environnement en un coup d’œil</small>
                </div>
              </div>
              <figcaption className="photo-credit">
                <a href={HERO_PHOTO.source} target="_blank" rel="noopener noreferrer">{creditLine(HERO_PHOTO)}</a>
              </figcaption>
            </figure>
          </div>
        </div>
      )}

      {!compact && results.length === 0 && (
        <section id="favoris" className="favorites" aria-labelledby="favorites-title">
          <div className="favorites-head">
            <h2 id="favorites-title">
              <span className="panel-icon tone-clay"><Icon name="heart" /></span>
              Vos adresses enregistrées
            </h2>
            {favorites.length >= 2 && (
              <a
                className="btn btn-ghost"
                href={`/comparer?a=${encodeURIComponent(favorites[0])}&b=${encodeURIComponent(favorites[1])}`}
              >
                <Icon name="compare" size={18} />
                Comparer les deux dernières
              </a>
            )}
          </div>
          {favorites.length === 0 ? (
            <p className="favorites-empty">
              Aucune adresse enregistrée pour l’instant. Ouvrez une analyse puis cliquez sur
              « Enregistrer » pour la retrouver ici.
            </p>
          ) : (
          <ul className="favorites-grid">
            {favorites.map((label) => (
              <li key={label} className="favorite-card">
                <button
                  type="button"
                  className="favorite-open"
                  disabled={isSearching}
                  onClick={() => {
                    setQuery(label);
                    void runSearch(label, true);
                  }}
                >
                  <span className="favorite-pin"><Icon name="pin" size={18} /></span>
                  <span className="favorite-label">{label}</span>
                  <span className="favorite-go" aria-hidden="true"><Icon name="arrow" size={18} /></span>
                </button>
                <button
                  type="button"
                  className="favorite-remove"
                  aria-label={`Retirer ${label} des adresses enregistrées`}
                  onClick={() => removeFavorite(label)}
                >
                  ×
                </button>
              </li>
            ))}
          </ul>
          )}
          <p className="discover-note">Enregistrées sur cet appareil uniquement.</p>
        </section>
      )}

      {!compact && results.length === 0 && (
        <section className="discover" aria-labelledby="discover-title">
          <h2 id="discover-title" className="discover-title">Découvrez la qualité de vie à une adresse</h2>
          <ul className="discover-grid">
            {CATEGORIES.map((item) => {
              const picture = item.photo ? photo(item.photo) : null;
              return (
                <li key={item.title} className={`discover-card tone-${item.tone}${picture ? " has-photo" : ""}`}>
                  {picture && (
                    <div className="discover-photo">
                      {/* eslint-disable-next-line @next/next/no-img-element */}
                      <img src={picture.file} alt="" loading="lazy" width={1200} height={800} />
                      <a className="photo-credit" href={picture.source} target="_blank" rel="noopener noreferrer">
                        {creditLine(picture)}
                      </a>
                    </div>
                  )}
                  <div className="discover-body">
                    <span className="discover-icon"><Icon name={item.icon} size={22} /></span>
                    <h3>{item.title}</h3>
                    <p>{item.text}</p>
                  </div>
                </li>
              );
            })}
          </ul>
          <p className="discover-note">
            Chaque chiffre affiche sa source et son année. Les avis d’habitants sont des opinions,
            présentées séparément des données officielles.
          </p>
        </section>
      )}

      {selected !== null && (
        <NeighborhoodDashboard
          selected={selected}
          geography={geography}
          isResolving={isResolving}
          saved={saved}
          isSaving={isSaving}
          isFavorite={favorites.includes(selected.label)}
          onSave={() => void handleSave()}
          onRemoveFavorite={() => removeFavorite(selected.label)}
          indicators={indicators}
          propertyMarket={propertyMarket}
          environment={environment}
          amenities={amenities}
          reviews={reviews}
          reviewSummary={reviewSummary}
        />
      )}
    </>
  );
}
