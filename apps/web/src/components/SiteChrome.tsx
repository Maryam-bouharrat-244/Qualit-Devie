import { PHOTO_CREDITS } from "@/lib/photos";

export function SiteHeader() {
  return (
    <header className="topbar">
      <div className="container topbar-inner">
        <a className="brand" href="/" aria-label="Adresia, accueil">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 32 32" width="36" height="36">
              <path d="M4 15L16 5l12 10v12a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z" fill="none" stroke="#1f6b49" strokeWidth="2.4" strokeLinejoin="round" />
              <path d="M11 25c0-7 4-11 11-11 0 7-4 11-11 11z" fill="#3fae6a" />
              <path d="M11 25l6-6" stroke="#fff" strokeWidth="1.6" strokeLinecap="round" />
            </svg>
          </span>
          <span className="brand-text">
            <span className="brand-name">Adresia</span>
            <span className="brand-tagline">Comprenez votre adresse, vivez mieux</span>
          </span>
        </a>
        <div className="topbar-greeting">
          <strong>Bienvenue sur Adresia</strong>
          <span>Explorez les données publiques de n’importe quelle adresse en France</span>
        </div>
        <nav className="topbar-nav" aria-label="Navigation principale">
          <a href="/">Analyser</a>
          <a href="/comparer">Comparer</a>
          <a href="/#favoris">Enregistrées</a>
        </nav>
      </div>
    </header>
  );
}

const TABS = [
  { href: "/", label: "Analyser", path: "M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14zM20 20l-4-4" },
  { href: "/comparer", label: "Comparer", path: "M12 3v18M5 7h4M5 7l-2 6a3 3 0 0 0 6 0zM19 7h-4M19 7l2 6a3 3 0 0 1-6 0zM8 21h8" },
  { href: "/#favoris", label: "Enregistrées", path: "M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z" },
];

export function MobileTabBar() {
  return (
    <nav className="tabbar" aria-label="Navigation mobile">
      {TABS.map((tab) => (
        <a key={tab.href} href={tab.href}>
          <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d={tab.path} />
          </svg>
          <span>{tab.label}</span>
        </a>
      ))}
    </nav>
  );
}

const SOURCES = [
  { href: "https://www.insee.fr", label: "INSEE — recensement et revenus" },
  { href: "https://www.data.gouv.fr/fr/datasets/demandes-de-valeurs-foncieres/", label: "DVF — ventes immobilières" },
  { href: "https://www.georisques.gouv.fr", label: "Géorisques — risques" },
  { href: "https://www.openstreetmap.org/copyright", label: "OpenStreetMap — équipements et carte" },
  { href: "https://adresse.data.gouv.fr", label: "Base Adresse Nationale" },
];

export function SiteFooter() {
  return (
    <footer className="footer">
      <div className="container footer-inner">
        <div className="footer-brand">
          <strong>Adresia</strong>
          <p>
            Comprenez votre adresse, vivez mieux. Les données officielles et les témoignages
            d’habitants sont présentés séparément : les avis sont des opinions subjectives, pas des
            statistiques vérifiées.
          </p>
        </div>
        <nav className="footer-sources" aria-label="Sources des données">
          <strong>Sources</strong>
          <ul>
            {SOURCES.map((source) => (
              <li key={source.href}>
                <a href={source.href} target="_blank" rel="noopener noreferrer">{source.label}</a>
              </li>
            ))}
          </ul>
        </nav>
      </div>
      <div className="container footer-bottom">
        <details className="photo-credits">
          <summary>Crédits photos (Wikimedia Commons)</summary>
          <ul>
            {PHOTO_CREDITS.map((item) => (
              <li key={item.key}>
                <a href={item.source} target="_blank" rel="noopener noreferrer">{item.title.replace(/\.(jpe?g|png)$/i, "")}</a>
                {" — "}
                {item.author}
                {" — "}
                <a href={item.licenseUrl} target="_blank" rel="noopener noreferrer">{item.license}</a>
                {", redimensionnée"}
              </li>
            ))}
          </ul>
        </details>
        © {new Date().getFullYear()} Adresia · Données publiques françaises sous licences ouvertes
      </div>
    </footer>
  );
}
