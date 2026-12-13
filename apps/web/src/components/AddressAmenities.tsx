import { NeighborhoodMap } from "@/components/dashboard/NeighborhoodMap";
import { Icon } from "@/components/Icon";
import {
  CATEGORY_LABELS,
  essentialNeeds,
  hasAmenities,
  SHORT_WALK_MINUTES,
  subcategoryLabel,
  walkingMinutes,
} from "@/lib/proximity";
import type { AmenitiesResponse } from "@/types/amenities";

const decimal = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });

function distanceLabel(distanceM: number | null): string {
  if (distanceM === null) return "—";
  if (distanceM >= 1000) return `${decimal.format(distanceM / 1000)} km`;
  return `${Math.round(distanceM)} m`;
}

export function AddressAmenities({ data }: { data: AmenitiesResponse }) {
  const essentials = essentialNeeds(data);
  const populated = data.categories.filter((category) => category.subcategories.length > 0);

  return (
    <section id="proximite" className="panel" aria-labelledby="amenities-title">
      <div className="panel-head">
        <div className="panel-title">
          <span className="panel-icon tone-sky"><Icon name="walk" /></span>
          <div>
            <p className="eyebrow">Services et proximité</p>
            <h2 id="amenities-title">L’essentiel à pied</h2>
          </div>
        </div>
        <span className="panel-meta">Source : OpenStreetMap</span>
      </div>

      {hasAmenities(data) ? (
        <>
          <ul className="essentials-grid">
            {essentials.map((need) => {
              const minutes = need.nearest ? walkingMinutes(need.nearest) : null;
              const close = minutes !== null && minutes <= SHORT_WALK_MINUTES;
              return (
                <li key={need.key} className="essential">
                  <span className="essential-label">{need.label}</span>
                  {need.nearest && minutes !== null ? (
                    <>
                      <span className="essential-time" data-close={close}>
                        {minutes} <small>min à pied</small>
                      </span>
                      <span className="essential-place">
                        {subcategoryLabel(need.nearest.subcategory)}
                        {need.nearest.nearest_name ? ` · ${need.nearest.nearest_name}` : ""}
                      </span>
                      <span className="essential-distance">{distanceLabel(need.nearest.nearest_distance_m)}</span>
                      {need.otherModes.length > 0 && (
                        <ul className="essential-modes" aria-label="Autres modes">
                          {need.otherModes.map((mode) => (
                            <li key={mode.subcategory}>
                              {subcategoryLabel(mode.subcategory)} · {walkingMinutes(mode) ?? "—"} min
                            </li>
                          ))}
                        </ul>
                      )}
                    </>
                  ) : (
                    <span className="essential-none">
                      Aucun trouvé à moins de {distanceLabel(data.max_radius_m)}
                    </span>
                  )}
                </li>
              );
            })}
          </ul>

          <NeighborhoodMap latitude={data.latitude} longitude={data.longitude} />

          <details className="disclosure">
            <summary>Voir tous les équipements par type</summary>
            <div className="table-wrap">
              <table className="data-table">
                <caption className="sr-only">Équipements les plus proches par type</caption>
                <thead>
                  <tr>
                    <th scope="col">Type</th>
                    <th scope="col">Le plus proche</th>
                    <th scope="col" className="num">À pied</th>
                    <th scope="col" className="num">À moins de 500 m</th>
                    <th scope="col" className="num">À moins d’1 km</th>
                  </tr>
                </thead>
                {populated.map((category) => (
                  <tbody key={category.category}>
                    <tr className="table-group">
                      <th scope="rowgroup" colSpan={5}>{CATEGORY_LABELS[category.category] ?? category.category}</th>
                    </tr>
                    {category.subcategories.map((summary) => {
                      const minutes = walkingMinutes(summary);
                      return (
                        <tr key={summary.subcategory}>
                          <th scope="row">{subcategoryLabel(summary.subcategory)}</th>
                          <td>{summary.nearest_name ?? "Sans nom"} · {distanceLabel(summary.nearest_distance_m)}</td>
                          <td className="num">{minutes === null ? "—" : `${minutes} min`}</td>
                          <td className="num">{summary.counts_by_radius["500"] ?? 0}</td>
                          <td className="num">{summary.counts_by_radius["1000"] ?? 0}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                ))}
              </table>
            </div>
          </details>
        </>
      ) : (
        <p className="empty">
          Les équipements de proximité ne sont pas encore disponibles pour cette commune. Cette
          absence ne signifie pas qu’aucun service n’existe.
        </p>
      )}

      <p className="source-note">
        Temps de marche estimés à partir de la distance à vol d’oiseau (environ 80 m par minute) :
        le trajet réel peut être plus long. Données © contributeurs OpenStreetMap (ODbL).
      </p>
    </section>
  );
}
