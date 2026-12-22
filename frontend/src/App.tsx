import { useState } from "react";
import { api, clearSession, getStoredUser, type User } from "./api";
import Login from "./Login";
import RiderView from "./RiderView";
import DriverView from "./DriverView";
import AdminView from "./AdminView";

export default function App() {
  const [user, setUser] = useState<User | null>(() => getStoredUser());

  async function logout() {
    try {
      await api("/auth/logout", { method: "POST" });
    } catch {
      // Ignore logout errors; clear the local session anyway.
    }
    clearSession();
    setUser(null);
  }

  if (!user) {
    return <Login onLogin={setUser} />;
  }

  return (
    <div>
      <div className="topbar">
        <div>
          <span className="brand">Cargo Transport</span>
          <span className="brand-sub">Web console</span>
        </div>
        <div className="nav" />
        <span className="chip">{user.role}</span>
        <span className="muted">
          {user.full_name} · {user.phone}
        </span>
        <button className="btn btn-secondary btn-small" onClick={logout}>
          Logout
        </button>
      </div>
      <div className="container">
        {user.role === "rider" && <RiderView />}
        {user.role === "driver" && <DriverView />}
        {(user.role === "admin" || user.role === "dept_admin") && <AdminView />}
      </div>
    </div>
  );
}
