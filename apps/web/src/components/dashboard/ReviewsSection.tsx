"use client";

import { useEffect, useState } from "react";

import { Icon } from "@/components/Icon";
import { formatDecimal } from "@/lib/format";
import { getIrisReviews, getMyReviews, login, register, reportReview, SessionExpiredError, submitReview } from "@/services/api";
import type { AuthResponse } from "@/types/auth";
import type { OwnReview, ReviewSummary, ReviewsPage } from "@/types/reviews";

const STATUS_LABELS: Record<OwnReview["status"], string> = {
  pending: "En attente de modération",
  published: "Publié",
  rejected: "Refusé",
  hidden: "Masqué",
};

const RESIDENCE_LABELS: Record<string, string> = {
  resident: "Habite dans le quartier",
  former_resident: "Ancien habitant",
  worker: "Y travaille",
  visitor: "Visiteur",
  other: "Autre lien déclaré",
};

const CATEGORY_LABELS: Record<string, string> = {
  atmosphere: "Ambiance",
  noise: "Bruit",
  cleanliness: "Propreté",
  perceived_safety: "Sécurité ressentie",
  transport: "Transports",
  shops: "Commerces",
  green_spaces: "Espaces verts",
  neighbourhood: "Voisinage",
  traffic: "Circulation",
  parking: "Stationnement",
  family_life: "Vie familiale",
  accessibility: "Accessibilité",
  positive_points: "Points positifs",
  negative_points: "Points négatifs",
};

const SESSION_KEY = "quality-life-auth";
const dateFormatter = new Intl.DateTimeFormat("fr-FR", { dateStyle: "medium" });

function ratingLabel(value: number | null): string {
  return value === null ? "Non représentative" : `${formatDecimal(value)} / 5`;
}

export function ReviewsSection({
  irisCode,
  summary,
  reviews,
}: {
  irisCode: string;
  summary: ReviewSummary;
  reviews: ReviewsPage;
}) {
  const [auth, setAuth] = useState<AuthResponse | null>(null);
  const [registerMode, setRegisterMode] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [current, setCurrent] = useState<ReviewsPage>(reviews);
  const [category, setCategory] = useState("");
  const [isLoading, setIsLoading] = useState(false);

  async function loadReviews(nextCategory: string, nextPage: number) {
    setIsLoading(true);
    try {
      const result = await getIrisReviews(irisCode, { page: nextPage, category: nextCategory });
      setCurrent(result);
      setCategory(nextCategory);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Les avis n’ont pas pu être chargés.");
    } finally {
      setIsLoading(false);
    }
  }

  const pageCount = Math.max(1, Math.ceil(current.total / current.page_size));
  const [ownReviews, setOwnReviews] = useState<OwnReview[] | null>(null);

  function logout(notice: string | null = null) {
    window.sessionStorage.removeItem(SESSION_KEY);
    setAuth(null);
    setOwnReviews(null);
    setMessage(notice);
  }

  async function refreshOwnReviews(token: string) {
    try {
      setOwnReviews(await getMyReviews(token));
    } catch (error) {
      if (error instanceof SessionExpiredError) logout(error.message);
    }
  }

  useEffect(() => {
    const stored = window.sessionStorage.getItem(SESSION_KEY);
    if (stored) setAuth(JSON.parse(stored) as AuthResponse);
  }, []);

  useEffect(() => {
    if (auth) void refreshOwnReviews(auth.access_token);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [auth]);

  async function handleAuth(formData: FormData) {
    const email = String(formData.get("email") ?? "");
    const password = String(formData.get("password") ?? "");
    try {
      const response = registerMode ? await register(email, password) : await login(email, password);
      window.sessionStorage.setItem(SESSION_KEY, JSON.stringify(response));
      setAuth(response);
      setMessage(null);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Connexion impossible.");
    }
  }

  async function handleReview(formData: FormData) {
    if (!auth) return;
    try {
      await submitReview(irisCode, auth.access_token, {
        overall_rating: Number(formData.get("overall_rating")),
        title: String(formData.get("title") ?? ""),
        body: String(formData.get("body") ?? ""),
        residence_status: String(formData.get("residence_status") ?? "resident"),
        category_ratings: [
          {
            category_code: String(formData.get("category")),
            rating: Number(formData.get("category_rating")),
          },
        ],
      });
      setMessage("Votre avis a été envoyé. Il sera visible après modération.");
      void refreshOwnReviews(auth.access_token);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Votre avis n’a pas pu être envoyé.");
    }
  }

  async function handleReport(reviewId: string) {
    if (!auth) {
      setMessage("Connectez-vous pour signaler un avis.");
      return;
    }
    try {
      await reportReview(reviewId, auth.access_token, "other");
      setMessage("Signalement enregistré. Il sera examiné par la modération.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Le signalement n’a pas pu être envoyé.");
    }
  }

  const maxCount = Math.max(1, ...Object.values(summary.rating_distribution));

  return (
    <section id="avis" className="panel" aria-labelledby="reviews-title">
      <div className="panel-head">
        <div className="panel-title">
          <span className="panel-icon tone-plum"><Icon name="chat" /></span>
          <div>
            <p className="eyebrow">Avis des habitants</p>
            <h2 id="reviews-title">Témoignages sur le quartier</h2>
          </div>
        </div>
        <span className="panel-meta">Opinions subjectives</span>
      </div>

      <p className="reviews-disclaimer">
        Ces avis sont des témoignages personnels, non vérifiés. Ils ne constituent ni des données
        officielles ni une preuve de résidence.
      </p>

      {summary.published_count > 0 ? (
        <>
          <div className="reviews-top">
            <div className="card">
              <dl className="reviews-summary">
                <div>
                  <dt>Moyenne générale</dt>
                  <dd>{ratingLabel(summary.overall_average)}</dd>
                </div>
                <div>
                  <dt>Avis publiés</dt>
                  <dd>{summary.published_count}</dd>
                </div>
                <div>
                  <dt>Dernier avis</dt>
                  <dd>
                    {summary.latest_published_at
                      ? dateFormatter.format(new Date(summary.latest_published_at))
                      : "—"}
                  </dd>
                </div>
              </dl>
            </div>
            <div className="card">
              <h3 className="card-title">Répartition des notes</h3>
              <div className="dist-list">
                {[5, 4, 3, 2, 1].map((level) => {
                  const count = summary.rating_distribution[String(level)] ?? 0;
                  return (
                    <div className="dist-row" key={level}>
                      <span>{level} ★</span>
                      <span className="bar-track" aria-hidden="true">
                        <span className="bar-fill" style={{ width: `${(count / maxCount) * 100}%` }} />
                      </span>
                      <span className="bar-value">{count}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          {Object.keys(summary.categories).length > 0 && (
            <ul className="review-categories">
              {Object.entries(summary.categories).map(([category, value]) => (
                <li key={category}>
                  <span>{CATEGORY_LABELS[category] ?? category}</span>
                  <strong>{ratingLabel(value.average)}</strong>
                  <small>{value.count} avis</small>
                </li>
              ))}
            </ul>
          )}
        </>
      ) : (
        <p className="empty">Aucun avis publié pour ce quartier. Soyez le premier à partager votre expérience.</p>
      )}

      {summary.published_count > 0 && (
        <div className="review-toolbar">
          <label className="field">
            <span>Filtrer par thème</span>
            <select
              value={category}
              disabled={isLoading}
              onChange={(event) => void loadReviews(event.target.value, 1)}
            >
              <option value="">Tous les thèmes</option>
              {Object.entries(CATEGORY_LABELS).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
          </label>
          <p className="muted small">
            {current.total} avis {category ? "pour ce thème" : "publiés"}
          </p>
        </div>
      )}

      {summary.published_count > 0 && current.items.length === 0 && (
        <p className="empty">Aucun avis publié pour ce thème.</p>
      )}

      {current.items.length > 0 && (
        <div className="review-list" aria-live="polite" aria-busy={isLoading}>
          {current.items.map((review) => (
            <article key={review.id} className="review-item">
              <header>
                <h3>{review.title}</h3>
                <strong>{review.overall_rating} / 5</strong>
              </header>
              <p>{review.body}</p>
              <footer>
                {RESIDENCE_LABELS[review.residence_status] ?? "Lien non précisé"} · Publié le{" "}
                {dateFormatter.format(new Date(review.published_at))}
                {" · "}
                <button className="link-button" type="button" onClick={() => void handleReport(review.id)}>
                  Signaler
                </button>
              </footer>
            </article>
          ))}
        </div>
      )}

      {pageCount > 1 && (
        <nav className="pager" aria-label="Pagination des avis">
          <button
            className="btn btn-secondary"
            type="button"
            disabled={isLoading || current.page <= 1}
            onClick={() => void loadReviews(category, current.page - 1)}
          >
            Précédent
          </button>
          <span className="muted small">Page {current.page} sur {pageCount}</span>
          <button
            className="btn btn-secondary"
            type="button"
            disabled={isLoading || current.page >= pageCount}
            onClick={() => void loadReviews(category, current.page + 1)}
          >
            Suivant
          </button>
        </nav>
      )}

      <div className="review-compose">
        <h3>Partagez votre expérience</h3>
        {auth === null ? (
          <form action={handleAuth}>
            <div className="form-grid">
              <label className="field">
                <span>Adresse e-mail</span>
                <input name="email" type="email" autoComplete="email" required />
              </label>
              <label className="field">
                <span>Mot de passe (12 caractères minimum)</span>
                <input
                  name="password"
                  type="password"
                  minLength={12}
                  autoComplete={registerMode ? "new-password" : "current-password"}
                  required
                />
              </label>
            </div>
            <div className="form-actions" style={{ marginTop: 14 }}>
              <button className="btn btn-primary" type="submit">
                {registerMode ? "Créer un compte" : "Se connecter"}
              </button>
              <button className="link-button" type="button" onClick={() => setRegisterMode(!registerMode)}>
                {registerMode ? "J’ai déjà un compte" : "Pas encore de compte ? S’inscrire"}
              </button>
            </div>
          </form>
        ) : (
          <form action={handleReview}>
            <div className="session-bar">
              <p className="feedback" style={{ marginTop: 0 }}>
                Connecté en tant que {auth.email}. Votre avis sera soumis à modération avant publication.
              </p>
              <button className="link-button" type="button" onClick={() => logout()}>
                Se déconnecter
              </button>
            </div>
            {ownReviews !== null && ownReviews.length > 0 && (
              <div className="own-reviews">
                <h4>Mes avis</h4>
                <ul>
                  {ownReviews.map((review) => (
                    <li key={review.id}>
                      <span>{review.title}</span>
                      <span className="status-badge" data-status={review.status}>
                        {STATUS_LABELS[review.status]}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
            <div className="form-grid">
              <label className="field">
                <span>Note générale</span>
                <select name="overall_rating" defaultValue="4">
                  {[1, 2, 3, 4, 5].map((value) => (
                    <option key={value} value={value}>{value} / 5</option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span>Votre lien avec le quartier</span>
                <select name="residence_status" defaultValue="resident">
                  {Object.entries(RESIDENCE_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </label>
              <label className="field full">
                <span>Titre</span>
                <input name="title" minLength={3} maxLength={120} required />
              </label>
              <label className="field full">
                <span>Votre témoignage</span>
                <textarea name="body" minLength={20} maxLength={4000} required />
              </label>
              <label className="field">
                <span>Thème principal</span>
                <select name="category" defaultValue="atmosphere">
                  {Object.entries(CATEGORY_LABELS).map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span>Note du thème</span>
                <select name="category_rating" defaultValue="4">
                  {[1, 2, 3, 4, 5].map((value) => (
                    <option key={value} value={value}>{value} / 5</option>
                  ))}
                </select>
              </label>
            </div>
            <div className="form-actions" style={{ marginTop: 14 }}>
              <button className="btn btn-primary" type="submit">Envoyer pour modération</button>
            </div>
          </form>
        )}
        {message && <p className="feedback" role="status">{message}</p>}
      </div>
    </section>
  );
}
