export interface AuthResponse {
  access_token: string;
  token_type: "bearer";
  email: string;
  role: "member" | "moderator";
}