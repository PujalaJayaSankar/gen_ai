import { useCallback, useEffect, useState } from "react";
import {
  api,
  errorMessage,
  formatDate,
  shortId,
  type Booking,
} from "./api";

interface DriverProfile {
  id: string;
  license_number?: string;
  vehicle_type?: string;
  is_online?: boolean;
  background_check_status?: string;
  vehicle_inspection_status?: string;
  current_location_lat?: string | null;
  current_location_lon?: string | null;
}

interface Earnings {
  total_trips: number;
  total_earnings: number;
  avg_rating: number;
}

interface RatingRow {
  booking_id: string;
  rating: number;
  review?: string | null;
  created_at: string;
}

interface RatingsResponse {
  average_rating: number;
  total_ratings: number;
  ratings: RatingRow[];
}

export default function DriverView() {
  const [tab, setTab] = useState<"trips" | "earnings">("trips");
  const [profile, setProfile] = useState<DriverProfile | null>(null);
  const [trips, setTrips] = useState<Booking[]>([]);
  const [earnings, setEarnings] = useState<Earnings | null>(null);
  const [ratings, setRatings] = useState<RatingsResponse | null>(null);
  const [lat, setLat] = useState("28.6139");
  const [lon, setLon] = useState("77.2090");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadAll = useCallback(async () => {
    setBusy("load");
    setError("");
    try {
      const [me, list, earn, rate] = await Promise.all([
        api<DriverProfile>("/driver/me"),
        api<Booking[]>("/driver/trips"),
        api<Earnings>("/driver/earnings"),
        api<RatingsResponse>("/driver/ratings"),
      ]);
      setProfile(me);
      setTrips(list ?? []);
      setEarnings(earn);
      setRatings(rate);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function toggleOnline() {
    if (!profile) return;
    setBusy("status");
    setError("");
    setMessage("");
    try {
      await api("/driver/status", {
        method: "POST",
        body: { is_online: !profile.is_online },
      });
      await loadAll();
      setMessage(profile.is_online ? "You are now offline." : "You are now online.");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }

  async function updateLocation() {
    setBusy("location");
    setError("");
    setMessage("");
    try {
      await api("/driver/location", {
        method: "POST",
        body: { latitude: lat.trim(), longitude: lon.trim() },
      });
      await loadAll();
      setMessage("Location updated.");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }

  async function tripAction(bookingId: string, action: string, label: string) {
    setBusy(action);
    setError("");
    setMessage("");
    try {
      await api(`/driver/trips/${bookingId}/${action}`, { method: "POST" });
      await loadAll();
      setMessage(`${label} done.`);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }

  async function sendGps(bookingId: string) {
    setBusy("gps");
    setError("");
    setMessage("");
    try {
      await api("/tracking/location", {
        method: "POST",
        body: {
          booking_id: bookingId,
          latitude: Number(lat).toFixed(6),
          longitude: Number(lon).toFixed(6),
        },
      });
      setMessage("Live location sent to the rider.");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }

  return (
    <div>
      <div className="nav" style={{ marginBottom: 14 }}>
        <button className={tab === "trips" ? "active" : ""} onClick={() => setTab("trips")}>
          Trips
        </button>
        <button className={tab === "earnings" ? "active" : ""} onClick={() => setTab("earnings")}>
          Earnings and ratings
        </button>
      </div>

      {error && <div className="error">{error}</div>}
      {message && <div className="ok">{message}</div>}

      {tab === "trips" && (
        <>
          <div className="card">
            <div className="item-head" style={{ cursor: "default" }}>
              <h2 style={{ margin: 0 }}>Driver status</h2>
              <button className="btn btn-secondary btn-small" onClick={() => loadAll()}>
                {busy === "load" ? "Loading..." : "Refresh"}
              </button>
            </div>
            {profile && (
              <div className="kv" style={{ marginTop: 10 }}>
                <div className="k">Driver ID</div>
                <div style={{ wordBreak: "break-all" }}>{profile.id}</div>
                <div className="k">License</div>
                <div>{profile.license_number ?? "-"}</div>
                <div className="k">Vehicle type</div>
                <div>{profile.vehicle_type ?? "-"}</div>
                <div className="k">Status</div>
                <div>
                  <span className={`badge ${profile.is_online ? "completed" : "cancelled"}`}>
                    {profile.is_online ? "Online" : "Offline"}
                  </span>
                </div>
                <div className="k">Last known location</div>
                <div>
                  {profile.current_location_lat ?? "-"}, {profile.current_location_lon ?? "-"}
                </div>
              </div>
            )}
            <div className="actions">
              <button
                className="btn"
                onClick={toggleOnline}
                disabled={busy !== "" || !profile}
              >
                {busy === "status"
                  ? "Saving..."
                  : profile?.is_online
                    ? "Go offline"
                    : "Go online"}
              </button>
            </div>
          </div>

          <div className="card">
            <h2>My trips</h2>
            <p className="muted">Active trips assigned to you. New trip requests appear here.</p>
            {trips.length === 0 && <p className="muted">No active trips.</p>}
            <div className="list">
              {trips.map((t) => (
                <div key={t.id} className="item">
                  <div className="item-head" style={{ cursor: "default" }}>
                    <div>
                      <b>#{shortId(t.id)}</b>{" "}
                      <span className="muted">
                        {t.distance_km} km · Rider {shortId(t.rider_id)}
                      </span>
                    </div>
                    <div>
                      <span className={`badge ${t.status}`}>{t.status.replace("_", " ")}</span>{" "}
                      <b>₹{t.fare_estimate}</b>
                    </div>
                  </div>
                  <div className="muted" style={{ marginTop: 4 }}>
                    Pickup: {t.pickup_location_lat}, {t.pickup_location_lon} → Drop:{" "}
                    {t.drop_off_location_lat}, {t.drop_off_location_lon}
                  </div>
                  <div className="muted">Requested: {formatDate(t.requested_at)}</div>
                  <div className="actions">
                    {t.status === "requested" && (
                      <>
                        <button
                          className="btn btn-small"
                          onClick={() => tripAction(t.id, "accept", "Accept")}
                          disabled={busy !== ""}
                        >
                          Accept
                        </button>
                        <button
                          className="btn btn-danger btn-small"
                          onClick={() => tripAction(t.id, "reject", "Reject")}
                          disabled={busy !== ""}
                        >
                          Reject
                        </button>
                      </>
                    )}
                    {t.status === "accepted" && (
                      <>
                        <button
                          className="btn btn-small"
                          onClick={() => tripAction(t.id, "en-route", "En-route")}
                          disabled={busy !== ""}
                        >
                          Start trip (en-route)
                        </button>
                        <button
                          className="btn btn-secondary btn-small"
                          onClick={() => sendGps(t.id)}
                          disabled={busy !== ""}
                        >
                          Send live location
                        </button>
                      </>
                    )}
                    {t.status === "en_route" && (
                      <>
                        <button
                          className="btn btn-small"
                          onClick={() => tripAction(t.id, "complete", "Complete")}
                          disabled={busy !== ""}
                        >
                          Complete trip
                        </button>
                        <button
                          className="btn btn-secondary btn-small"
                          onClick={() => sendGps(t.id)}
                          disabled={busy !== ""}
                        >
                          Send live location
                        </button>
                      </>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <h2>My location</h2>
            <div className="row">
              <div className="field">
                <label>Latitude</label>
                <input value={lat} onChange={(e) => setLat(e.target.value)} />
              </div>
              <div className="field">
                <label>Longitude</label>
                <input value={lon} onChange={(e) => setLon(e.target.value)} />
              </div>
              <button className="btn btn-secondary" onClick={updateLocation} disabled={busy !== ""}>
                {busy === "location" ? "Saving..." : "Update my location"}
              </button>
            </div>
            <p className="muted">
              Use "Send live location" on an accepted trip to push this point to the rider.
            </p>
          </div>
        </>
      )}

      {tab === "earnings" && (
        <div className="card">
          <h2>Earnings and ratings</h2>
          {earnings && (
            <div className="stats" style={{ marginBottom: 16 }}>
              <div className="stat">
                <div className="value">{earnings.total_trips}</div>
                <div className="label">Completed trips</div>
              </div>
              <div className="stat">
                <div className="value">₹{earnings.total_earnings.toFixed(2)}</div>
                <div className="label">Total earnings</div>
              </div>
              <div className="stat">
                <div className="value">{earnings.avg_rating.toFixed(2)}</div>
                <div className="label">Average rating</div>
              </div>
            </div>
          )}
          {ratings && (
            <>
              <h3>
                Recent ratings ({ratings.total_ratings}, average {ratings.average_rating})
              </h3>
              {ratings.ratings.length === 0 && <p className="muted">No ratings yet.</p>}
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Booking</th>
                      <th>Stars</th>
                      <th>Review</th>
                      <th>Date</th>
                    </tr>
                  </thead>
                  <tbody>
                    {ratings.ratings.map((r) => (
                      <tr key={r.booking_id + r.created_at}>
                        <td>#{shortId(r.booking_id)}</td>
                        <td>{"★".repeat(r.rating)}</td>
                        <td>{r.review ?? "-"}</td>
                        <td>{formatDate(r.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
}
