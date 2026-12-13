import { AddressAmenities } from "@/components/AddressAmenities";
import { AddressEnvironment } from "@/components/AddressEnvironment";
import { DashboardHeader } from "@/components/dashboard/DashboardHeader";
import { KeyFacts } from "@/components/dashboard/KeyFacts";
import { buildNeighborhoodCsv, downloadCsv, slugify } from "@/lib/exportCsv";
import { MarketSection } from "@/components/dashboard/MarketSection";
import { OverviewKpis } from "@/components/dashboard/OverviewKpis";
import { PopulationSection } from "@/components/dashboard/PopulationSection";
import { ReviewsSection } from "@/components/dashboard/ReviewsSection";
import { SectionNav } from "@/components/dashboard/SectionNav";
import type { NavItem } from "@/components/dashboard/SectionNav";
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

export interface DashboardProps {
  selected: GeocodingResult;
  geography: GeographyResponse | null;
  isResolving: boolean;
  saved: SavedLocation | null;
  isSaving: boolean;
  isFavorite: boolean;
  onSave: () => void;
  onRemoveFavorite: () => void;
  indicators: IndicatorsResponse | null;
  propertyMarket: PropertyMarketResponse | null;
  environment: EnvironmentResponse | null;
  amenities: AmenitiesResponse | null;
  reviews: ReviewsPage | null;
  reviewSummary: ReviewSummary | null;
}

export function NeighborhoodDashboard(props: DashboardProps) {
  const { geography, isResolving } = props;
  const irisCode = geography?.iris?.code ?? null;

  const items: NavItem[] = [{ id: "apercu", label: "Aperçu" }];
  if (!isResolving) {
    if (props.propertyMarket) items.push({ id: "immobilier", label: "Immobilier" });
    if (props.indicators) items.push({ id: "population", label: "Population et revenus" });
    if (props.environment) items.push({ id: "environnement", label: "Environnement" });
    if (props.amenities) items.push({ id: "proximite", label: "Proximité" });
    if (props.reviews && props.reviewSummary && irisCode) items.push({ id: "avis", label: "Avis" });
  }

  return (
    <div className="dashboard">
      <DashboardHeader
        selected={props.selected}
        geography={geography}
        isResolving={isResolving}
        saved={props.saved}
        isSaving={props.isSaving}
        isFavorite={props.isFavorite}
        onSave={props.onSave}
        onRemoveFavorite={props.onRemoveFavorite}
        onExport={() =>
          downloadCsv(
            `adresia-${slugify(props.selected.label)}.csv`,
            buildNeighborhoodCsv({
              label: props.selected.label,
              geography,
              indicators: props.indicators,
              market: props.propertyMarket,
              amenities: props.amenities,
              environment: props.environment,
            }),
          )
        }
      />

      {isResolving && (
        <div aria-live="polite">
          <p className="loading">Chargement des données du quartier…</p>
          <div className="skeleton-grid" aria-hidden="true">
            {[0, 1, 2, 3, 4, 5].map((index) => (
              <div className="skeleton" key={index} />
            ))}
          </div>
        </div>
      )}

      {!isResolving && geography !== null && geography.iris === null && (
        <p className="notice" role="status">
          Cette adresse n’est rattachée à aucun quartier IRIS dans les données importées. Les
          indicateurs INSEE, le marché immobilier et les avis ne sont donc pas disponibles ici.
        </p>
      )}

      {!isResolving && (
        <>
          <SectionNav items={items} />
          <OverviewKpis
            indicators={props.indicators}
            propertyMarket={props.propertyMarket}
            reviewSummary={props.reviewSummary}
            environment={props.environment}
            amenities={props.amenities}
          />
          <KeyFacts
            indicators={props.indicators}
            propertyMarket={props.propertyMarket}
            amenities={props.amenities}
          />
          {props.propertyMarket && (
            <MarketSection data={props.propertyMarket} inseeCode={geography?.commune?.insee_code ?? null} />
          )}
          {props.indicators && <PopulationSection data={props.indicators} />}
          {props.environment && <AddressEnvironment data={props.environment} />}
          {props.amenities && <AddressAmenities data={props.amenities} />}
          {props.reviews && props.reviewSummary && irisCode && (
            <ReviewsSection irisCode={irisCode} reviews={props.reviews} summary={props.reviewSummary} />
          )}
        </>
      )}
    </div>
  );
}
