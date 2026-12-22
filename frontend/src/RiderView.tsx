import { useCallback, useEffect, useState } from "react";
import {
  api,
  errorMessage,
  formatDate,
  getToken,
  shortId,
  type Booking,
  type Category,
  type FareEstimate,
  type TrackingInfo,
  type TripEvent,
} from "./api";

export default function RiderView() {
  const [tab, setTab] = useState<"book" | "bookings">("book");
  const [categories, setCategories] = useState<Category[]>([]);
  const [categoryId, setCategoryId] = useState("");
  const [pickupLat, setPickupLat] = useState("28.6139");
  const [pickupLon, setPickupLon] = useState("77.2090");
  const [dropLat, setDropLat] = useState("28.7041");
  const [dropLon, setDropLon] = useState("77.1025");
  const [estimate, setEstimate] = useState<FareEstimate | null>(null);
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [tracking, setTracking] = useState<TrackingInfo | null>(null);
  const [ratingStars, setRatingStars] = useState(5);
  const [review, setReview] = useState("");
  const [issueType, setIssueType] = useState("fare_dispute");
  const [issueDesc, setIssueDesc] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadCategories = useCallback(async () => {
    try {
      const res = await api<{ categories: Category[] }>("/categories");
      const list = res.categories ?? [];
      setCategories(list);
      if (!categoryId && list.length > 0) setCategoryId(list[0].id);
    } catch (e) {
      setError(errorMessage(e));
    }
  }, [categoryId]);

  const loadBookings = useCallback(async () => {
    setBusy("list");
    try {
      const res = await api<{ bookings: Booking[]; total: number }>("/bookings", {
        params: { page: 1, limit: 20 },
      });
      setBookings(res.bookings ?? []);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }, []);

  useEffect(() => {
    void loadCategories();
  }, [loadCategories]);

  useEffect(() => {
    void loadBookings();
  }, [loadBookings]);

  const selected = bookings.find((b) => b.id === selectedId) ?? null;

  useEffect(() => {
    setError("");
    setMessage("");
    setRatingStars(5);
    setReview("");
    setIssueDesc("");
    if (!selected) {
      setTracking(null);
      return;
    }
    let cancelled = false;
    let ws: WebSocket | null = null;

    if (selected.driver_id) {
      api<TrackingInfo>(`/bookings/${selected.id}/tracking`)
        .then((t) => {
          if (!cancelled) setTracking(t);
        })
        .catch(() => {
          if (!cancelled) setTracking(null);
        });
    } else {
      setTracking(null);
    }

    if (selected.driver_id && (selected.status === "accepted" || selected.status === "en_route")) {
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      const token = getToken();
      ws = new WebSocket(
        `${proto}://${window.location.host}/ws/tracking/${selected.id}?token=${token}`
      );
      ws.onmessage = (ev) => {
        try {
          const msg = JSON.parse(ev.data as string) as TripEvent;
          if (msg.booking_id && msg.driver_latitude && msg.driver_longitude) {
            setTracking({
              booking_id: msg.booking_id,
              driver_id: selected.driver_id ?? "",
              driver_latitude: msg.driver_latitude,
              driver_longitude: msg.driver_longitude,
              eta_minutes: msg.eta_minutes,
              status: msg.status ?? selected.status,
              last_update: msg.last_update,
            });
          }
        } catch {
          // Ignore malformed messages.
        }
      };
    }

    return () => {
      cancelled = true;
      ws?.close();
    };
  }, [selectedId, selected?.status, selected?.driver_id]);

  function categoryName(id: string): string {
    return categories.find((c) => c.id === id)?.name ?? shortId(id);
  }

  function pointsBody() {
    return {
      item_category_id: categoryId,
      pickup_location_lat: pickupLat.trim(),
      pickup_location_lon: pickupLon.trim(),
      drop_off_location_lat: dropLat.trim(),
      drop_off_location_lon: dropLon.trim(),
    };
  }

  async function getEstimate() {
    setBusy("estimate");
    setError("");
    setMessage("");
    try {
      const res = await api<FareEstimate>("/fare/estimate", {
        params: pointsBody(),
      });
      setEstimate(res);
    } catch (e) {
      setEstimate(null);
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }

  async function createBooking() {
    setBusy("create");
    setError("");
    setMessage("");
    try {
      const res = await api<Booking>("/bookings", {
        method: "POST",
        body: pointsBody(),
      });
      setBookings((prev) => [res, ...prev]);
      setSelectedId(res.id);
      setTab("bookings");
      setMessage(`Booking created. ID: ${res.id}`);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }

  async function cancelBooking(id: string) {
    setBusy("cancel");
    setError("");
    setMessage("");
    try {
      const res = await api<Booking>(`/bookings/${id}/cancel`, {
        method: "POST",
        body: { reason: "changed_plan" },
      });
      setBookings((prev) => prev.map((b) => (b.id === id ? res : b)));
      setMessage("Booking cancelled.");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }

  async function rateDriver(id: string) {
    setBusy("rate");
    setError("");
    setMessage("");
    try {
      await api(`/bookings/${id}/rate-driver`, {
        method: "POST",
        body: { rating: ratingStars, review: review.trim() || null },
      });
      setMessage("Rating saved. Thank you.");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }

  async function reportIssue(id: string) {
    setBusy("issue");
    setError("");
    setMessage("");
    try {
      await api(`/bookings/${id}/report-issue`, {
        method: "POST",
        body: { issue_type: issueType, description: issueDesc.trim() },
      });
      setMessage("Issue reported. Support will review it.");
      setIssueDesc("");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }

  const activeStatuses = ["requested", "accepted", "en_route"];

  return (
    <div>
      <div className="nav" style={{ marginBottom: 14 }}>
        <button className={tab === "book" ? "active" : ""} onClick={() => setTab("book")}>
          New booking
        </button>
        <button
          className={tab === "bookings" ? "active" : ""}
          onClick={() => {
            setTab("bookings");
            void loadBookings();
          }}
        >
          My bookings ({bookings.length})
        </button>
      </div>

      {error && <div className="error">{error}</div>}
      {message && <div className="ok">{message}</div>}

      {tab === "book" && (
        <>
          <div className="card">
            <h2>Book a cargo trip</h2>
            <div className="row">
              <div className="field grow">
                <label>Item category</label>
                <select value={categoryId} onChange={(e) => setCategoryId(e.target.value)}>
                  {categories.length === 0 && <option value="">Loading...</option>}
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.vehicle_type}) · base ₹{c.base_fare} + ₹{c.per_km_rate}/km
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="row">
              <div className="field">
                <label>Pickup latitude</label>
                <input value={pickupLat} onChange={(e) => setPickupLat(e.target.value)} />
              </div>
              <div className="field">
                <label>Pickup longitude</label>
                <input value={pickupLon} onChange={(e) => setPickupLon(e.target.value)} />
              </div>
              <div className="field">
                <label>Drop latitude</label>
                <input value={dropLat} onChange={(e) => setDropLat(e.target.value)} />
              </div>
              <div className="field">
                <label>Drop longitude</label>
                <input value={dropLon} onChange={(e) => setDropLon(e.target.value)} />
              </div>
            </div>
            <div className="actions">
              <button
                className="btn btn-secondary"
                onClick={getEstimate}
                disabled={busy !== "" || !categoryId}
              >
                {busy === "estimate" ? "Checking..." : "Estimate fare"}
              </button>
              <button
                className="btn"
                onClick={createBooking}
                disabled={busy !== "" || !categoryId}
              >
                {busy === "create" ? "Creating..." : "Create booking"}
              </button>
            </div>
          </div>

          {estimate && (
            <div className="card">
              <h2>Fare estimate</h2>
              <div className="kv">
                <div className="k">Total estimate</div>
                <div>
                  <b>₹{estimate.fare_estimate}</b>
                </div>
                <div className="k">Distance</div>
                <div>{estimate.breakdown.distance_km} km</div>
                <div className="k">Base fare</div>
                <div>₹{estimate.breakdown.base_fare}</div>
                <div className="k">Distance cost</div>
                <div>
                  {estimate.breakdown.distance_km} km × ₹{estimate.breakdown.per_km_rate} = ₹
                  {estimate.breakdown.distance_cost}
                </div>
                <div className="k">Waiting charge</div>
                <div>₹{estimate.breakdown.waiting_charge}</div>
                <div className="k">Recommended vehicle</div>
                <div>{estimate.vehicle_recommendation}</div>
              </div>
            </div>
          )}
        </>
      )}

      {tab === "bookings" && (
        <>
          <div className="card">
            <div className="item-head" style={{ cursor: "default" }}>
              <h2 style={{ margin: 0 }}>My bookings</h2>
              <button className="btn btn-secondary btn-small" onClick={() => loadBookings()}>
                {busy === "list" ? "Loading..." : "Refresh"}
              </button>
            </div>
            {bookings.length === 0 && <p className="muted">No bookings yet.</p>}
            <div className="list" style={{ marginTop: 12 }}>
              {bookings.map((b) => (
                <div
                  key={b.id}
                  className={`item ${selectedId === b.id ? "selected" : ""}`}
                  onClick={() => setSelectedId(b.id)}
                >
                  <div className="item-head">
                    <div>
                      <b>#{shortId(b.id)}</b>{" "}
                      <span className="muted">
                        {categoryName(b.item_category_id)} · {b.distance_km} km
                      </span>
                    </div>
                    <div>
                      <span className={`badge ${b.status}`}>{b.status.replace("_", " ")}</span>{" "}
                      <b>₹{b.fare_estimate}</b>
                    </div>
                  </div>
                  <div className="muted" style={{ marginTop: 4 }}>
                    Requested: {formatDate(b.requested_at)}
                    {b.driver_id ? ` · Driver: ${shortId(b.driver_id)}` : ""}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {selected && (
            <div className="card">
              <h2>Booking #{shortId(selected.id)}</h2>
              <div className="kv">
                <div className="k">Full booking ID</div>
                <div style={{ wordBreak: "break-all" }}>{selected.id}</div>
                <div className="k">Status</div>
                <div>
                  <span className={`badge ${selected.status}`}>
                    {selected.status.replace("_", " ")}
                  </span>
                </div>
                <div className="k">Category</div>
                <div>{categoryName(selected.item_category_id)}</div>
                <div className="k">Pickup</div>
                <div>
                  {selected.pickup_location_lat}, {selected.pickup_location_lon}
                </div>
                <div className="k">Drop</div>
                <div>
                  {selected.drop_off_location_lat}, {selected.drop_off_location_lon}
                </div>
                <div className="k">Distance</div>
                <div>{selected.distance_km} km</div>
                <div className="k">Fare estimate</div>
                <div>₹{selected.fare_estimate}</div>
                <div className="k">Driver</div>
                <div>{selected.driver_id ?? "Not assigned yet"}</div>
                <div className="k">Requested at</div>
                <div>{formatDate(selected.requested_at)}</div>
                {selected.accepted_at && (
                  <>
                    <div className="k">Accepted at</div>
                    <div>{formatDate(selected.accepted_at)}</div>
                  </>
                )}
                {selected.completed_at && (
                  <>
                    <div className="k">Completed at</div>
                    <div>{formatDate(selected.completed_at)}</div>
                  </>
                )}
              </div>

              {activeStatuses.includes(selected.status) && (
                <div className="actions">
                  {(selected.status === "requested" || selected.status === "accepted") && (
                    <button
                      className="btn btn-danger btn-small"
                      onClick={() => cancelBooking(selected.id)}
                      disabled={busy !== ""}
                    >
                      {busy === "cancel" ? "Cancelling..." : "Cancel booking"}
                    </button>
                  )}
                  <button
                    className="btn btn-secondary btn-small"
                    onClick={() => loadBookings()}
                    disabled={busy !== ""}
                  >
                    Refresh status
                  </button>
                </div>
              )}

              {selected.driver_id && (
                <>
                  <h3>Live tracking</h3>
                  {tracking ? (
                    <div className="kv">
                      <div className="k">Driver location</div>
                      <div>
                        {tracking.driver_latitude}, {tracking.driver_longitude}
                      </div>
                      <div className="k">ETA</div>
                      <div>
                        {tracking.eta_minutes != null ? `${tracking.eta_minutes} min` : "-"}
                      </div>
                      <div className="k">Last update</div>
                      <div>{formatDate(tracking.last_update)}</div>
                    </div>
                  ) : (
                    <p className="muted">No location data yet.</p>
                  )}
                  <p className="muted" style={{ marginTop: 6 }}>
                    The page updates live while the driver is accepted or on the way.
                  </p>
                </>
              )}

              {selected.status === "completed" && (
                <>
                  <h3>Rate the driver</h3>
                  <div className="row">
                    <div className="stars">
                      {[1, 2, 3, 4, 5].map((n) => (
                        <button
                          key={n}
                          type="button"
                          className={`star ${n <= ratingStars ? "on" : ""}`}
                          onClick={() => setRatingStars(n)}
                          aria-label={`${n} stars`}
                        >
                          ★
                        </button>
                      ))}
                    </div>
                    <div className="field grow">
                      <label>Review (optional)</label>
                      <input
                        value={review}
                        onChange={(e) => setReview(e.target.value)}
                        placeholder="How was the trip?"
                      />
                    </div>
                    <button
                      className="btn btn-small"
                      onClick={() => rateDriver(selected.id)}
                      disabled={busy !== ""}
                    >
                      {busy === "rate" ? "Saving..." : "Submit rating"}
                    </button>
                  </div>

                  <h3>Report an issue</h3>
                  <div className="row">
                    <div className="field">
                      <label>Issue type</label>
                      <select value={issueType} onChange={(e) => setIssueType(e.target.value)}>
                        <option value="fare_dispute">Fare dispute</option>
                        <option value="damage">Damage</option>
                        <option value="delay">Delay</option>
                        <option value="driver_behaviour">Driver behaviour</option>
                        <option value="other">Other</option>
                      </select>
                    </div>
                    <div className="field grow">
                      <label>Description</label>
                      <textarea
                        value={issueDesc}
                        onChange={(e) => setIssueDesc(e.target.value)}
                        placeholder="Describe the problem"
                      />
                    </div>
                    <button
                      className="btn btn-secondary btn-small"
                      onClick={() => reportIssue(selected.id)}
                      disabled={busy !== "" || issueDesc.trim().length < 3}
                    >
                      {busy === "issue" ? "Sending..." : "Report issue"}
                    </button>
                  </div>
                </>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
