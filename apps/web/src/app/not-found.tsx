export default function NotFound() {
  return (
    <main className="main container">
      <section className="hero-band status-page">
        <p className="hero-eyebrow">Erreur 404</p>
        <h1>Cette page n’existe pas.</h1>
        <p className="hero-lead">L’adresse demandée est introuvable. Revenez à l’accueil pour analyser un quartier.</p>
        <a className="btn btn-primary status-action" href="/">Retour à l’accueil</a>
      </section>
    </main>
  );
}
