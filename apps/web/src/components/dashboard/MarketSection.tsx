import { BudgetEstimator } from "@/components/dashboard/BudgetEstimator";
import { CommuneComparison } from "@/components/dashboard/CommuneComparison";
import { PriceHistoryChart } from "@/components/dashboard/PriceHistoryChart";
import { Icon } from "@/components/Icon";
import {
  formatDecimal,
  formatEurosPerSqm,
  formatInteger,
  formatSignedPercent,
  NOT_DISCLOSED,
} from "@/lib/format";
import type { PropertyMarketResponse, PropertyStatistics } from "@/types/property-market";

function quarterLabel(periodStart: string, year: number): string {
  const month = Number(periodStart.slice(5, 7));
  return `T${Math.floor((month - 1) / 3) + 1} ${year}`;
}

function TypeRow({
  name,
  stats,
  share,
}: {
  name: string;
  stats: PropertyStatistics | null;
  share: number | null;
}) {
  return (
    <li>
      <div className="type-top">
        <span className="type-name">{name}</span>
        <strong>{stats ? formatEurosPerSqm(stats.median_price_per_sqm) : NOT_DISCLOSED}</strong>
      </div>
      {share !== null ? (
        <>
          <span className="share-track" aria-hidden="true">
            <span className="share-fill" style={{ width: `${Math.min(share, 100)}%` }} />
          </span>
          <span className="type-note">{formatDecimal(share)} % des ventes</span>
        </>
      ) : (
        <span className="type-note">Part non diffusée (moins de 5 ventes)</span>
      )}
    </li>
  );
}

export function MarketSection({ data, inseeCode }: { data: PropertyMarketResponse; inseeCode?: string | null }) {
  const latest = data.years[0];
  const stats = latest?.all_properties ?? null;
  const quarters = data.periods.filter((period) => period.period_type === "quarter").slice(0, 8);

  return (
    <section id="immobilier" className="panel" aria-labelledby="market-title">
      <div className="panel-head">
        <div className="panel-title">
          <span className="panel-icon tone-sage"><Icon name="home" /></span>
          <div>
            <p className="eyebrow">Marché immobilier</p>
            <h2 id="market-title">Prix et transactions du quartier</h2>
          </div>
        </div>
        {latest && <span className="panel-meta">Ventes immobilières · {latest.reference_year}</span>}
      </div>

      {stats === null || latest === undefined ? (
        <p className="empty">
          {data.years.length === 0
            ? "Les ventes immobilières de ce département ne sont pas encore intégrées. Sont couverts pour l’instant : l’Île-de-France, l’Hérault et l’Oise."
            : "Trop peu de ventes dans ce quartier l’an dernier : en dessous de 5 ventes, les chiffres ne sont pas publiés pour protéger la vie privée des vendeurs."}
        </p>
      ) : (
        <>
          <dl className="stat-row">
            <div className="stat">
              <dt>Fourchette de prix</dt>
              <dd>
                {stats.lower_quartile_price_per_sqm !== null && stats.upper_quartile_price_per_sqm !== null
                  ? `${formatInteger(stats.lower_quartile_price_per_sqm)} – ${formatEurosPerSqm(stats.upper_quartile_price_per_sqm)}`
                  : NOT_DISCLOSED}
              </dd>
              <dd className="stat-hint">la moitié des ventes se situe dans cet écart</dd>
            </div>
            <div className="stat">
              <dt>Prix moyen</dt>
              <dd>{formatEurosPerSqm(stats.average_price_per_sqm)}</dd>
            </div>
            <div className="stat">
              <dt>Surface moyenne</dt>
              <dd>{stats.average_built_surface === null ? NOT_DISCLOSED : `${formatDecimal(stats.average_built_surface)} m²`}</dd>
            </div>
          </dl>

          <div className="market-grid">
            <div className="card">
              <PriceHistoryChart years={data.years} />
            </div>
            <div className="card">
              <h3 className="card-title">Répartition par type de bien</h3>
              <ul className="type-list">
                <TypeRow name="Appartements" stats={latest.apartments} share={latest.apartment_share_percent} />
                <TypeRow name="Maisons" stats={latest.houses} share={latest.house_share_percent} />
              </ul>
              <p className="card-source">
                Terrains : {latest.lands ? `${formatInteger(latest.lands.transaction_count)} ventes` : NOT_DISCLOSED}
                {" · "}
                Autres biens : {latest.others ? `${formatInteger(latest.others.transaction_count)} ventes` : NOT_DISCLOSED}
              </p>
            </div>
          </div>

          <div className="market-extras">
            <BudgetEstimator year={latest} />
            {inseeCode && <CommuneComparison inseeCode={inseeCode} latest={latest} />}
          </div>

          <details className="disclosure">
            <summary>Historique annuel</summary>
            <div className="table-wrap">
              <table className="data-table">
                <caption className="sr-only">Historique annuel du marché immobilier</caption>
                <thead>
                  <tr>
                    <th scope="col">Année</th>
                    <th scope="col" className="num">Prix médian</th>
                    <th scope="col" className="num">Évolution</th>
                    <th scope="col" className="num">Ventes</th>
                  </tr>
                </thead>
                <tbody>
                  {data.years.map((year) => (
                    <tr key={year.reference_year}>
                      <th scope="row">{year.reference_year}</th>
                      <td className="num">{year.all_properties ? formatEurosPerSqm(year.all_properties.median_price_per_sqm) : NOT_DISCLOSED}</td>
                      <td className="num">{formatSignedPercent(year.price_evolution_percent)}</td>
                      <td className="num">{year.all_properties ? formatInteger(year.all_properties.transaction_count) : NOT_DISCLOSED}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>

          {quarters.length > 0 && (
            <details className="disclosure">
              <summary>Derniers trimestres</summary>
              <div className="table-wrap">
                <table className="data-table">
                  <caption className="sr-only">Historique trimestriel du marché immobilier</caption>
                  <thead>
                    <tr>
                      <th scope="col">Période</th>
                      <th scope="col" className="num">Prix médian</th>
                      <th scope="col" className="num">Ventes</th>
                      <th scope="col">Disponibilité</th>
                    </tr>
                  </thead>
                  <tbody>
                    {quarters.map((period) => (
                      <tr key={period.period_start}>
                        <th scope="row">{quarterLabel(period.period_start, period.reference_year)}</th>
                        <td className="num">{period.all_properties ? formatEurosPerSqm(period.all_properties.median_price_per_sqm) : NOT_DISCLOSED}</td>
                        <td className="num">{period.all_properties ? formatInteger(period.all_properties.transaction_count) : NOT_DISCLOSED}</td>
                        <td>{period.all_properties ? "5 ventes ou plus" : "Sous le seuil"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}

          <p className="source-note">
            Source : ventes immobilières enregistrées par l’administration fiscale (Cerema, DVF+).
            Statistiques calculées sur au moins 5 ventes ; aucune vente individuelle n’est affichée.
          </p>
        </>
      )}
    </section>
  );
}
