"use client";

export default function ErrorPage({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main className="main container">
      <section className="hero-band status-page" role="alert">
        <p className="hero-eyebrow">Incident temporaire</p>
        <h1>Une erreur est survenue.</h1>
        <p className="hero-lead">
          L’affichage n’a pas pu se terminer. Vos données ne sont pas perdues : réessayez dans un instant.
        </p>
        <div className="status-actions">
          <button type="button" className="btn btn-primary" onClick={reset}>Réessayer</button>
          <a className="btn btn-secondary" href="/">Retour à l’accueil</a>
        </div>
      </section>
    </main>
  );
}
