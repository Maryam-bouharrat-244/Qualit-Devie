import { Icon } from "@/components/Icon";
import type {
  AvailabilityStatus,
  EnvironmentObservation,
  EnvironmentResponse,
  EnvironmentSection,
} from "@/types/environment";

const decimal = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 });

const STATUS_LABELS: Record<AvailabilityStatus, string> = {
  available: "Disponible",
  not_available: "Non disponible",
  insufficient_data: "Données insuffisantes",
  confidential: "Confidentiel",
  not_applicable: "Non applicable",
  error: "Erreur",
};

function statusLabel(status: AvailabilityStatus): string {
  return STATUS_LABELS[status] ?? status;
}

function periodLabel(observation: EnvironmentObservation): string | null {
  if (observation.observation_date) return observation.observation_date;
  if (observation.period_start && observation.period_end) {
    return `${observation.period_start} → ${observation.period_end}`;
  }
  return `Millésime ${observation.source.reference_year}`;
}

function valueLabel(observation: EnvironmentObservation): string {
  if (observation.value !== null) {
    const unit = observation.unit ? ` ${observation.unit}` : "";
    return `${decimal.format(observation.value)}${unit}`;
  }
  if (observation.text) return observation.text;
  return statusLabel(observation.status);
}

function distanceLabel(observation: EnvironmentObservation): string | null {
  if (observation.distance_m === null) return null;
  if (observation.distance_m >= 1000) {
    return `à environ ${decimal.format(observation.distance_m / 1000)} km`;
  }
  return `à environ ${Math.round(observation.distance_m)} m`;
}

function ObservationRow({ observation }: { observation: EnvironmentObservation }) {
  const distance = distanceLabel(observation);
  return (
    <li className="environment-observation">
      <div className="environment-observation-head">
        <strong>{observation.phenomenon}</strong>
        {observation.indicator && <span className="environment-indicator">{observation.indicator}</span>}
      </div>
      <div className="environment-observation-value">
        <span>{valueLabel(observation)}</span>
        {distance && <small>{distance}</small>}
      </div>
      {observation.original_classification && (
        <small className="environment-classification">
          Classification source : {observation.original_classification}
        </small>
      )}
      <small className="environment-provenance">
        {observation.source.provider} · {observation.source.dataset_name} · {periodLabel(observation)}
      </small>
    </li>
  );
}

function SectionBlock({
  title,
  section,
  emptyLabel,
}: {
  title: string;
  section: EnvironmentSection;
  emptyLabel: string;
}) {
  return (
    <div className="environment-block">
      <div className="environment-block-head">
        <h3>{title}</h3>
        <span className="environment-status" data-status={section.status}>
          {statusLabel(section.status)}
        </span>
      </div>
      {section.observations.length > 0 ? (
        <ul className="environment-observations">
          {section.observations.map((observation, index) => (
            <ObservationRow key={`${observation.phenomenon}-${index}`} observation={observation} />
          ))}
        </ul>
      ) : (
        <p className="feedback">{emptyLabel}</p>
      )}
    </div>
  );
}

export function AddressEnvironment({ data }: { data: EnvironmentResponse }) {
  const themes = [
    { title: "Qualité de l’air", section: data.air_quality, isRisk: false },
    { title: "Bruit", section: data.noise, isRisk: false },
    { title: "Risques naturels", section: data.natural_risks, isRisk: true },
    { title: "Risques technologiques", section: data.technological_risks, isRisk: true },
  ];
  const available = themes.filter((theme) => theme.section.observations.length > 0);
  const missing = themes.filter((theme) => theme.section.observations.length === 0);

  return (
    <section id="environnement" className="panel" aria-labelledby="environment-title">
      <div className="panel-head">
        <div className="panel-title">
          <span className="panel-icon tone-clay"><Icon name="leaf" /></span>
          <div>
            <p className="eyebrow">Environnement</p>
            <h2 id="environment-title">Air, bruit et risques</h2>
          </div>
        </div>
        <span className="panel-meta">Sources officielles</span>
      </div>

      {available.length > 0 && (
        <div className="environment-grid">
          {available.map((theme) => (
            <SectionBlock key={theme.title} title={theme.title} section={theme.section} emptyLabel="" />
          ))}
        </div>
      )}

      {missing.length > 0 && (
        <p className="empty">
          Pas encore de données pour ce secteur : {missing.map((theme) => theme.title.toLowerCase()).join(", ")}.
          {missing.some((theme) => theme.isRisk) && " L’absence de données ne signifie pas l’absence de risque."}
        </p>
      )}

      <p className="source-note">
        Les risques sont recensés à l’échelle de la commune : leur présence ne signifie pas que
        cette adresse précise y est exposée. Source : Géorisques (ministère de la Transition écologique).
      </p>
    </section>
  );
}
