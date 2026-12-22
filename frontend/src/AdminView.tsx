import { useCallback, useEffect, useState } from "react";
import {
  api,
  errorMessage,
  formatDate,
  shortId,
  type Booking,
  type Category,
} from "./api";

interface Dashboard {
  users: { total: number; by_role: Record<string, number> };
  drivers_online: number;
  bookings: { total: number; active: number; by_status: Record<string, number> };
  total_revenue: number;
  open_disputes: number;
}

interface AdminUser {
  id: string;
  phone: string;
  email?: string | null;
  full_name: string;
  role: string;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
}

export default function AdminView() {
  const [tab, setTab] = useState<"dashboard" | "users" | "bookings" | "rates">("dashboard");
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [roleFilter, setRoleFilter] = useState("");
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [categories, setCategories] = useState<Category[]>([]);
  const [rateEdits, setRateEdits] = useState<Record<string, { base_fare: string; per_km_rate: string }>>({});
  const [waitingCharge, setWaitingCharge] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const loadDashboard = useCallback(async () => {
    setBusy("dashboard");
    try {
      setDashboard(await api<Dashboard>("/admin/dashboard"));
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }, []);

  const loadUsers = useCallback(async (role: string) => {
    setBusy("users");
    try {
      const res = await api<{ users: AdminUser[]; total: number }>("/admin/users", {
        params: { role: role || undefined, page: 1, limit: 50 },
      });
      setUsers(res.users ?? []);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }, []);

  const loadBookings = useCallback(async (status: string) => {
    setBusy("bookings");
    try {
      const res = await api<{ bookings: Booking[]; total: number }>("/admin/bookings", {
        params: { status_filter: status || undefined, page: 1, limit: 50 },
      });
      setBookings(res.bookings ?? []);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }, []);

  const loadCategories = useCallback(async () => {
    setBusy("rates");
    try {
      const res = await api<{ categories: Category[] }>("/categories");
      const list = res.categories ?? [];
      setCategories(list);
      const edits: Record<string, { base_fare: string; per_km_rate: string }> = {};
      for (const c of list) {
        edits[c.id] = { base_fare: String(c.base_fare), per_km_rate: String(c.per_km_rate) };
      }
      setRateEdits(edits);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }, []);

  useEffect(() => {
    setError("");
    setMessage("");
    if (tab === "dashboard") void loadDashboard();
    if (tab === "users") void loadUsers(roleFilter);
    if (tab === "bookings") void loadBookings(statusFilter);
    if (tab === "rates") void loadCategories();
    // Only reload when the tab changes; filters have their own buttons.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  async function saveRate(categoryId: string) {
    const edit = rateEdits[categoryId];
    if (!edit) return;
    setBusy("save-" + categoryId);
    setError("");
    setMessage("");
    try {
      await api("/admin/rates", {
        method: "POST",
        body: {
          category_id: categoryId,
          base_fare: edit.base_fare,
          per_km_rate: edit.per_km_rate,
        },
      });
      setMessage("Category rate saved.");
      await loadCategories();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }

  async function saveWaitingCharge() {
    setBusy("waiting");
    setError("");
    setMessage("");
    try {
      await api("/admin/rates", {
        method: "POST",
        body: { waiting_charge_per_min: waitingCharge },
      });
      setMessage("Waiting charge saved.");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy("");
    }
  }

  return (
    <div>
      <div className="nav" style={{ marginBottom: 14 }}>
        {(
          [
            ["dashboard", "Dashboard"],
            ["users", "Users"],
            ["bookings", "Bookings"],
            ["rates", "Rates"],
          ] as const
        ).map(([id, label]) => (
          <button key={id} className={tab === id ? "active" : ""} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
      </div>

      {error && <div className="error">{error}</div>}
      {message && <div className="ok">{message}</div>}

      {tab === "dashboard" && (
        <div className="card">
          <div className="item-head" style={{ cursor: "default" }}>
            <h2 style={{ margin: 0 }}>System dashboard</h2>
            <button className="btn btn-secondary btn-small" onClick={() => loadDashboard()}>
              {busy === "dashboard" ? "Loading..." : "Refresh"}
            </button>
          </div>
          {!dashboard && busy !== "dashboard" && <p className="muted">No data.</p>}
          {dashboard && (
            <>
              <div className="stats" style={{ marginTop: 12 }}>
                <div className="stat">
                  <div className="value">{dashboard.users.total}</div>
                  <div className="label">Total users</div>
                </div>
                <div className="stat">
                  <div className="value">{dashboard.drivers_online}</div>
                  <div className="label">Drivers online</div>
                </div>
                <div className="stat">
                  <div className="value">{dashboard.bookings.total}</div>
                  <div className="label">Total bookings</div>
                </div>
                <div className="stat">
                  <div className="value">{dashboard.bookings.active}</div>
                  <div className="label">Active bookings</div>
                </div>
                <div className="stat">
                  <div className="value">₹{dashboard.total_revenue.toFixed(2)}</div>
                  <div className="label">Completed fare value</div>
                </div>
                <div className="stat">
                  <div className="value">{dashboard.open_disputes}</div>
                  <div className="label">Open disputes</div>
                </div>
              </div>
              <h3>Users by role</h3>
              <div className="kv">
                {Object.entries(dashboard.users.by_role).map(([role, count]) => (
                  <div key={role} style={{ display: "contents" }}>
                    <div className="k">{role}</div>
                    <div>{count}</div>
                  </div>
                ))}
              </div>
              <h3>Bookings by status</h3>
              <div className="kv">
                {Object.entries(dashboard.bookings.by_status).map(([status, count]) => (
                  <div key={status} style={{ display: "contents" }}>
                    <div className="k">{status.replace("_", " ")}</div>
                    <div>{count}</div>
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {tab === "users" && (
        <div className="card">
          <div className="item-head" style={{ cursor: "default" }}>
            <h2 style={{ margin: 0 }}>Users ({users.length})</h2>
            <div className="row" style={{ margin: 0 }}>
              <select
                value={roleFilter}
                onChange={(e) => setRoleFilter(e.target.value)}
                style={{ width: 160 }}
              >
                <option value="">All roles</option>
                <option value="rider">Rider</option>
                <option value="driver">Driver</option>
                <option value="admin">Admin</option>
                <option value="dept_admin">Dept admin</option>
              </select>
              <button
                className="btn btn-secondary btn-small"
                onClick={() => loadUsers(roleFilter)}
                disabled={busy !== ""}
              >
                {busy === "users" ? "Loading..." : "Apply"}
              </button>
            </div>
          </div>
          <div className="table-wrap" style={{ marginTop: 12 }}>
            <table>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Phone</th>
                  <th>Role</th>
                  <th>Active</th>
                  <th>Verified</th>
                  <th>Created</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td>{u.full_name}</td>
                    <td>{u.phone}</td>
                    <td>
                      <span className="badge">{u.role.replace("_", " ")}</span>
                    </td>
                    <td>{u.is_active ? "Yes" : "No"}</td>
                    <td>{u.is_verified ? "Yes" : "No"}</td>
                    <td>{formatDate(u.created_at)}</td>
                  </tr>
                ))}
                {users.length === 0 && (
                  <tr>
                    <td colSpan={6} className="muted">
                      No users found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "bookings" && (
        <div className="card">
          <div className="item-head" style={{ cursor: "default" }}>
            <h2 style={{ margin: 0 }}>Bookings ({bookings.length})</h2>
            <div className="row" style={{ margin: 0 }}>
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                style={{ width: 160 }}
              >
                <option value="">All statuses</option>
                <option value="requested">Requested</option>
                <option value="accepted">Accepted</option>
                <option value="en_route">En route</option>
                <option value="completed">Completed</option>
                <option value="cancelled">Cancelled</option>
              </select>
              <button
                className="btn btn-secondary btn-small"
                onClick={() => loadBookings(statusFilter)}
                disabled={busy !== ""}
              >
                {busy === "bookings" ? "Loading..." : "Apply"}
              </button>
            </div>
          </div>
          <div className="table-wrap" style={{ marginTop: 12 }}>
            <table>
              <thead>
                <tr>
                  <th>Booking</th>
                  <th>Rider</th>
                  <th>Driver</th>
                  <th>Status</th>
                  <th>Distance</th>
                  <th>Fare</th>
                  <th>Requested</th>
                </tr>
              </thead>
              <tbody>
                {bookings.map((b) => (
                  <tr key={b.id}>
                    <td>#{shortId(b.id)}</td>
                    <td>#{shortId(b.rider_id)}</td>
                    <td>{b.driver_id ? `#${shortId(b.driver_id)}` : "-"}</td>
                    <td>
                      <span className={`badge ${b.status}`}>{b.status.replace("_", " ")}</span>
                    </td>
                    <td>{b.distance_km} km</td>
                    <td>₹{b.fare_estimate}</td>
                    <td>{formatDate(b.requested_at)}</td>
                  </tr>
                ))}
                {bookings.length === 0 && (
                  <tr>
                    <td colSpan={7} className="muted">
                      No bookings found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "rates" && (
        <div className="card">
          <h2>Category fares</h2>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Category</th>
                  <th>Vehicle</th>
                  <th>Base fare (₹)</th>
                  <th>Per km rate (₹)</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {categories.map((c) => {
                  const edit = rateEdits[c.id] ?? { base_fare: "", per_km_rate: "" };
                  return (
                    <tr key={c.id}>
                      <td>{c.name}</td>
                      <td>{c.vehicle_type}</td>
                      <td>
                        <input
                          style={{ width: 100 }}
                          value={edit.base_fare}
                          onChange={(e) =>
                            setRateEdits({
                              ...rateEdits,
                              [c.id]: { ...edit, base_fare: e.target.value },
                            })
                          }
                        />
                      </td>
                      <td>
                        <input
                          style={{ width: 100 }}
                          value={edit.per_km_rate}
                          onChange={(e) =>
                            setRateEdits({
                              ...rateEdits,
                              [c.id]: { ...edit, per_km_rate: e.target.value },
                            })
                          }
                        />
                      </td>
                      <td>
                        <button
                          className="btn btn-small"
                          onClick={() => saveRate(c.id)}
                          disabled={busy !== ""}
                        >
                          {busy === "save-" + c.id ? "Saving..." : "Save"}
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <h3>Waiting charge per minute (₹)</h3>
          <div className="row">
            <div className="field">
              <input
                value={waitingCharge}
                onChange={(e) => setWaitingCharge(e.target.value)}
                placeholder="e.g. 0.50"
              />
            </div>
            <button
              className="btn btn-secondary"
              onClick={saveWaitingCharge}
              disabled={busy !== "" || !waitingCharge.trim()}
            >
              {busy === "waiting" ? "Saving..." : "Save waiting charge"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
