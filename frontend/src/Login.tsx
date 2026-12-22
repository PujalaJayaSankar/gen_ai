import { useState } from "react";
import { api, errorMessage, saveSession, type TokenResponse, type User } from "./api";

interface Props {
  onLogin: (user: User) => void;
}

const TEST_PHONES = [
  { label: "Rider", phone: "+910000000201" },
  { label: "Driver", phone: "+910000000101" },
  { label: "Admin", phone: "+910000000001" },
];

export default function Login({ onLogin }: Props) {
  const [phone, setPhone] = useState("+910000000201");
  const [otp, setOtp] = useState("");
  const [step, setStep] = useState<"phone" | "otp">("phone");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  async function requestOtp() {
    setBusy(true);
    setError("");
    setInfo("");
    try {
      await api("/auth/request-otp", { method: "POST", body: { phone } });
      setStep("otp");
      setInfo("OTP sent. Open gen_ai/server.log on the server and find the [OTP] line.");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  async function verifyOtp() {
    setBusy(true);
    setError("");
    try {
      const res = await api<TokenResponse>("/auth/verify-otp", {
        method: "POST",
        body: { phone, otp: otp.trim() },
      });
      saveSession(res);
      onLogin(res.user);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login-wrap">
      <div className="card login-card">
        <h1>Cargo Transport</h1>
        <p className="muted">Sign in with your phone number and OTP.</p>

        {step === "phone" ? (
          <>
            <div className="field">
              <label>Phone number</label>
              <input
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+91..."
                onKeyDown={(e) => e.key === "Enter" && requestOtp()}
              />
            </div>
            <p className="muted" style={{ marginTop: 12, marginBottom: 4 }}>
              Test accounts:
            </p>
            <div className="quick">
              {TEST_PHONES.map((t) => (
                <button
                  key={t.phone}
                  type="button"
                  className="btn btn-secondary btn-small"
                  onClick={() => setPhone(t.phone)}
                >
                  {t.label}
                </button>
              ))}
            </div>
            {error && <div className="error">{error}</div>}
            <div className="actions">
              <button className="btn" onClick={requestOtp} disabled={busy || !phone.trim()}>
                {busy ? "Sending..." : "Send OTP"}
              </button>
            </div>
          </>
        ) : (
          <>
            <p className="muted">
              Code sent to <b>{phone}</b>.{" "}
              <button
                type="button"
                className="btn btn-secondary btn-small"
                onClick={() => {
                  setStep("phone");
                  setOtp("");
                  setError("");
                }}
              >
                Change number
              </button>
            </p>
            {info && <div className="ok">{info}</div>}
            <div className="field">
              <label>OTP code</label>
              <input
                value={otp}
                onChange={(e) => setOtp(e.target.value.replace(/[^0-9]/g, "").slice(0, 8))}
                placeholder="6-digit code"
                onKeyDown={(e) => e.key === "Enter" && verifyOtp()}
                autoFocus
              />
            </div>
            {error && <div className="error">{error}</div>}
            <div className="actions">
              <button className="btn" onClick={verifyOtp} disabled={busy || otp.length < 4}>
                {busy ? "Verifying..." : "Verify and sign in"}
              </button>
              <button className="btn btn-secondary" onClick={requestOtp} disabled={busy}>
                Resend OTP
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
