export interface ReviewCategoryRating {
  category_code: string;
  rating: number;
}

export interface ReviewItem {
  id: string;
  iris_code: string;
  overall_rating: number;
  title: string;
  body: string;
  residence_status: string;
  published_at: string;
  category_ratings: ReviewCategoryRating[];
}

export interface ReviewsPage {
  items: ReviewItem[];
  page: number;
  page_size: number;
  total: number;
}

export interface RatingAverage {
  count: number;
  average: number | null;
}

export interface ReviewSummary {
  published_count: number;
  overall_average: number | null;
  rating_distribution: Record<string, number>;
  categories: Record<string, RatingAverage>;
  latest_published_at: string | null;
}

export interface OwnReview {
  id: string;
  iris_code: string;
  title: string;
  overall_rating: number;
  status: "pending" | "published" | "rejected" | "hidden";
  created_at: string;
  published_at: string | null;
}