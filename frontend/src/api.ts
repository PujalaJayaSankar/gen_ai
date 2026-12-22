export type Role = "rider" | "driver" | "admin" | "dept_admin";

export interface User {
  id: string;
  phone: string;
  full_name: string;
  role: Role;
  email?: string | null;
  is_active?: boolean;
  is_verified?: boolean;
}

export interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: User;
}

export interface Category {
  id: string;
  name: string;
  description?: string | null;
  vehicle_type: string;
  base_fare: string;
  per_km_rate: string;
  is_active: boolean;
}

export interface Booking {
  id: string;
  rider_id: string;
  driver_id: string | null;
  vehicle_id: string | null;
  item_category_id: string;
  pickup_location_lat: string;
  pickup_location_lon: string;
  drop_off_location_lat: string;
  drop_off_location_lon: string;
  distance_km: string;
  base_fare: string;
  per_km_rate: string;
  waiting_charge: string;
  fare_estimate: string;
  status: string;
  requested_at?: string | null;
  accepted_at?: string | null;
  en_route_at?: string | null;
  completed_at?: string | null;
  cancelled_at?: string | null;
  cancellation_reason?: string | null;
}

export interface FareEstimate {
  fare_estimate: string;
  breakdown: {
    base_fare: string;
    distance_km: string;
    per_km_rate: string;
    distance_cost: string;
    waiting_charge: string;
    total: string;
  };
  expires_in_minutes: number;
  vehicle_recommendation: string;
  item_category: string;
}

export interface TrackingInfo {
  booking_id: string;
  driver_id: string;
  driver_latitude: string;
  driver_longitude: string;
  eta_minutes?: number | null;
  status: string;
  last_update?: string | null;
}

export interface TripEvent {
  booking_id: string;
  driver_latitude?: string;
  driver_longitude?: string;
  eta_minutes?: number | null;
  status?: string;
  last_update?: string | null;
  type?: string;
  message?: string;
}

const TOKEN_KEY = "cargo_token";
const USER_KEY = "cargo_user";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser(): User | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

export function saveSession(res: TokenResponse): void {
  localStorage.setItem(TOKEN_KEY, res.access_token);
  localStorage.setItem(USER_KEY, JSON.stringify(res.user));
}

export function clearSession(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

interface ApiOptions {
  method?: string;
  body?: unknown;
  params?: Record<string, string | number | boolean | undefined | null>;
}

export async function api<T = unknown>(path: string, options: ApiOptions = {}): Promise<T> {
  const { method = "GET", body, params } = options;
  const url = new URL(`/api/v1${path}`, window.location.origin);
  if (params) {
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== null) url.searchParams.set(key, String(value));
    }
  }
  const headers: Record<string, string> = {};
  const token = getToken();
  if (token) headers["Authorization"] = `Bearer ${token}`;
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const res = await fetch(url.toString(), {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  let data: unknown = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }

  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    if (data && typeof data === "object") {
      const d = data as Record<string, unknown>;
      if (typeof d.error === "string") msg = d.error;
      else if (typeof d.detail === "string") msg = d.detail;
      else if (d.detail) msg = JSON.stringify(d.detail);
    }
    throw new ApiError(res.status, msg);
  }
  return data as T;
}

export function errorMessage(e: unknown): string {
  if (e instanceof Error) return e.message;
  return String(e);
}

export function shortId(id: string | null | undefined): string {
  if (!id) return "-";
  return id.length > 8 ? id.slice(0, 8) : id;
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return "-";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleString();
}
