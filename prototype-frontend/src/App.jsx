import { useEffect, useState } from "react";
import "./App.css";

const API = "http://127.0.0.1:8000";

export default function App() {
  const [mode, setMode] = useState("login"); // "login" | "register"
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [authUser, setAuthUser] = useState("");
  const [tokens, setTokens] = useState({ access_token: "", refresh_token: "" });
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  const [data, setData] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [statusMsg, setStatusMsg] = useState("");

  const [name, setName] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("UPI AutoPay");

  const [month, setMonth] = useState("Dec 2026");
  const [itemLabel, setItemLabel] = useState("Base Plan");
  const [itemAmount, setItemAmount] = useState("");
  const [feeLabel, setFeeLabel] = useState("");
  const [feeAmount, setFeeAmount] = useState("");

  function buildHeaders(activeAccess = tokens.access_token) {
    const headers = { "Content-Type": "application/json" };
    if (activeAccess) {
      headers.token = activeAccess;
    }
    return headers;
  }

  async function loadDashboard(activeAccess = tokens.access_token) {
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API}/dashboard`, {
        headers: activeAccess ? { token: activeAccess } : {},
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      setData(json);
      if (json.subscriptions?.length > 0) {
        const exists = json.subscriptions.some((s) => s.id === selectedId);
        if (!exists) setSelectedId(json.subscriptions[0].id);
      } else {
        setSelectedId(null);
      }
    } catch (err) {
      setError(`Backend unreachable (${API}): ${err.message}`);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (isLoggedIn) {
      loadDashboard();
    }
  }, [isLoggedIn]);

  async function handleAuth(e) {
    e.preventDefault();
    const cleanUser = username.trim().toLowerCase();
    if (!cleanUser || !password) return;
    setError("");
    setStatusMsg("");
    try {
      if (mode === "register") {
        const regRes = await fetch(`${API}/auth/register`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ user_name: cleanUser, password }),
        });
        const regBody = await regRes.json();
        if (!regRes.ok) throw new Error(regBody.detail || `Register failed (${regRes.status})`);
      }

      const loginRes = await fetch(`${API}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username: cleanUser, password }),
      });
      const loginBody = await loginRes.json();
      if (!loginRes.ok) throw new Error(loginBody.detail || `Login failed (${loginRes.status})`);

      setTokens({
        access_token: loginBody.access_token,
        refresh_token: loginBody.refresh_token,
      });
      setAuthUser(cleanUser);
      setUsername(cleanUser);
      setPassword("");
      setIsLoggedIn(true);
      setStatusMsg(
        mode === "register"
          ? `Registered & logged in as ${cleanUser}`
          : `Logged in as ${cleanUser}`
      );
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleRefresh() {
    if (!tokens.refresh_token) {
      setError("No refresh token available.");
      return;
    }
    setError("");
    setStatusMsg("");
    try {
      const res = await fetch(`${API}/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ refresh_token: tokens.refresh_token }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.detail || `Refresh failed (${res.status})`);
      setTokens({
        access_token: body.access_token,
        refresh_token: body.refresh_token,
      });
      setStatusMsg("JWT access & refresh tokens rotated.");
    } catch (err) {
      setError(err.message);
    }
  }

  function handleLogout() {
    setIsLoggedIn(false);
    setAuthUser("");
    setTokens({ access_token: "", refresh_token: "" });
    setData(null);
    setSelectedId(null);
    setStatusMsg("");
    setError("");
  }

  async function handleAddSubscription(e) {
    e.preventDefault();
    if (!name.trim()) return;
    setError("");
    try {
      const res = await fetch(`${API}/subscriptions`, {
        method: "POST",
        headers: buildHeaders(),
        body: JSON.stringify({ name: name.trim(), payment_method: paymentMethod }),
      });
      if (!res.ok) throw new Error(`Failed to add service (${res.status})`);
      const created = await res.json();
      setName("");
      await loadDashboard();
      if (created?.id) setSelectedId(created.id);
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleAddBill(e) {
    e.preventDefault();
    const parsedItem = parseFloat(itemAmount);
    if (!selectedId || Number.isNaN(parsedItem)) {
      setError("Enter a valid numeric amount for line item 1.");
      return;
    }
    setError("");
    try {
      const items = [{ label: itemLabel.trim() || "Base Plan", amount: parsedItem }];
      const parsedFee = parseFloat(feeAmount);
      if (feeLabel.trim() && !Number.isNaN(parsedFee)) {
        items.push({ label: feeLabel.trim(), amount: parsedFee });
      }
      const res = await fetch(`${API}/subscriptions/${selectedId}/bills`, {
        method: "POST",
        headers: buildHeaders(),
        body: JSON.stringify({ billing_month: month.trim() || "Dec 2026", items }),
      });
      if (!res.ok) throw new Error(`Failed to log bill (${res.status})`);
      setItemAmount("");
      setFeeLabel("");
      setFeeAmount("");
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleStatusChange(subId, status) {
    setError("");
    try {
      const res = await fetch(`${API}/subscriptions/${subId}/action`, {
        method: "PATCH",
        headers: buildHeaders(),
        body: JSON.stringify({ status }),
      });
      if (!res.ok) throw new Error(`Failed to update status (${res.status})`);
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handleResetDemo() {
    setError("");
    try {
      const res = await fetch(`${API}/reset-demo`, {
        method: "POST",
        headers: tokens.access_token ? { token: tokens.access_token } : {},
      });
      if (!res.ok) throw new Error(`Failed to reset demo (${res.status})`);
      setSelectedId(null);
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  }

  async function handlePurge() {
    setError("");
    try {
      const res = await fetch(`${API}/purge`, {
        method: "DELETE",
        headers: tokens.access_token ? { token: tokens.access_token } : {},
      });
      if (!res.ok) throw new Error(`Failed to purge data (${res.status})`);
      setSelectedId(null);
      await loadDashboard();
    } catch (err) {
      setError(err.message);
    }
  }

  if (!isLoggedIn) {
    return (
      <div className="container" style={{ maxWidth: "420px", marginTop: "70px" }}>
        <div className="panel">
          <h1>Bill Creep Finder</h1>
          <p className="subtitle">
            {mode === "register" ? "Register a new account" : "Sign in to continue"}
          </p>

          <div style={{ display: "flex", gap: "8px", margin: "16px 0" }}>
            <button
              type="button"
              className={mode === "login" ? "btn-primary" : "btn-secondary"}
              onClick={() => {
                setMode("login");
                setError("");
              }}
            >
              Login
            </button>
            <button
              type="button"
              className={mode === "register" ? "btn-primary" : "btn-secondary"}
              onClick={() => {
                setMode("register");
                setError("");
              }}
            >
              Register
            </button>
          </div>

          {error && (
            <div className="warn-banner">
              <strong>Error:</strong> {error}
            </div>
          )}

          <form className="mini-form" style={{ borderTop: "none", paddingTop: 0 }} onSubmit={handleAuth}>
            <input
              type="text"
              placeholder="Username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            />
            <input
              type="password"
              placeholder="Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <button type="submit" className="btn-primary">
              {mode === "register" ? "Register" : "Login"}
            </button>
          </form>
        </div>
      </div>
    );
  }

  if (loading && !data) return <div className="container">Loading Bill Creep Finder...</div>;
  if (!data) {
    return (
      <div className="container">
        <p>{error || "No dashboard data."}</p>
        <button className="btn-primary" onClick={() => loadDashboard()}>Retry</button>
      </div>
    );
  }

  const selected = data.subscriptions.find((s) => s.id === selectedId) || data.subscriptions[0];

  return (
    <div className="container">
      <header className="topbar">
        <div>
          <h1>Bill Creep Finder</h1>
          <p className="subtitle">
            User: <b>{authUser}</b> • JWT Access & Refresh Ready
          </p>
        </div>
        <div className="privacy-controls">
          <button className="btn-secondary" onClick={handleRefresh}>Refresh JWT</button>
          <button className="btn-secondary" onClick={handleResetDemo}>Reset Demo Bills</button>
          <button className="btn-danger" onClick={handlePurge}>Purge All Data</button>
          <button className="btn-secondary" onClick={handleLogout}>Logout</button>
        </div>
      </header>

      {statusMsg && <div className="ok-banner">{statusMsg}</div>}
      {error && (
        <div className="warn-banner">
          <strong>Notice:</strong> {error}
        </div>
      )}

      <section className="kpi-grid">
        <div className="kpi-card highlight">
          <span className="kpi-label">Annualized Bill Leak</span>
          <strong className="kpi-value">₹{data.total_annual_leak.toLocaleString("en-IN")}/yr</strong>
          <small>Hidden yearly drain from active hikes</small>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Flagged Price Hikes</span>
          <strong className="kpi-value">{data.flagged_count}</strong>
          <small>Services with detected creep</small>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Avg Creep Score</span>
          <strong className="kpi-value">{data.average_creep_score} / 100</strong>
          <small>Severity across hiked bills</small>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Promo Step-Up Alerts</span>
          <strong className="kpi-value">{data.promo_warnings_count}</strong>
          <small>Intro offers expiring soon</small>
        </div>
      </section>

      <main className="main-grid">
        <div className="panel">
          <h2>1. Tracked Recurring Bills</h2>
          <div className="sub-list">
            {data.subscriptions.length === 0 && (
              <p className="muted">No records stored. Add a bill below or click Reset Demo Bills.</p>
            )}
            {data.subscriptions.map((sub) => (
              <div
                key={sub.id}
                className={`sub-item ${selected && selected.id === sub.id ? "active" : ""}`}
                onClick={() => setSelectedId(sub.id)}
              >
                <div>
                  <strong>{sub.name}</strong>
                  <div className="meta">
                    {sub.payment_method} • Status: <b>{sub.status}</b>
                  </div>
                </div>
                <div className="right-meta">
                  {sub.monthly_delta > 0 ? (
                    <span className="tag-hike">+₹{sub.monthly_delta}/mo</span>
                  ) : sub.promo_warning ? (
                    <span className="tag-warn">Promo ends in {sub.promo_warning.days_left}d</span>
                  ) : (
                    <span className="tag-ok">Stable</span>
                  )}
                </div>
              </div>
            ))}
          </div>

          <form className="mini-form" onSubmit={handleAddSubscription}>
            <h3>+ Add Recurring Service</h3>
            <input
              type="text"
              placeholder="Service name (e.g., JioFiber, Spotify)"
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
            <select value={paymentMethod} onChange={(e) => setPaymentMethod(e.target.value)}>
              <option value="UPI AutoPay">UPI AutoPay</option>
              <option value="Google Play">Google Play</option>
              <option value="Apple App Store">Apple App Store</option>
              <option value="Card / Direct">Card / Direct</option>
            </select>
            <button type="submit" className="btn-primary">Add Service</button>
          </form>

          {selected && (
            <form className="mini-form" onSubmit={handleAddBill}>
              <h3>+ Log New Monthly Bill for {selected.name}</h3>
              <input
                type="text"
                placeholder="Billing Month (e.g., Dec 2026)"
                value={month}
                onChange={(e) => setMonth(e.target.value)}
              />
              <div className="row-2">
                <input
                  type="text"
                  placeholder="Line item 1 (e.g., Base Plan)"
                  value={itemLabel}
                  onChange={(e) => setItemLabel(e.target.value)}
                />
                <input
                  type="number"
                  step="any"
                  placeholder="Amount (₹)"
                  value={itemAmount}
                  onChange={(e) => setItemAmount(e.target.value)}
                />
              </div>
              <div className="row-2">
                <input
                  type="text"
                  placeholder="Optional fee/discount label"
                  value={feeLabel}
                  onChange={(e) => setFeeLabel(e.target.value)}
                />
                <input
                  type="number"
                  step="any"
                  placeholder="Amount (₹ or -₹)"
                  value={feeAmount}
                  onChange={(e) => setFeeAmount(e.target.value)}
                />
              </div>
              <button type="submit" className="btn-primary">Compare Against Previous Bill</button>
            </form>
          )}
        </div>

        <div className="panel">
          {selected ? (
            <>
              <div className="detail-header">
                <div>
                  <h2>2. Line-Item Creep Breakdown — {selected.name}</h2>
                  <p className="muted">
                    {selected.previous_month
                      ? `Comparing ${selected.previous_month} (₹${selected.previous_total}) -> ${selected.latest_month} (₹${selected.latest_total})`
                      : `Latest bill: ${selected.latest_month || "None"} (₹${selected.latest_total || 0})`}
                  </p>
                </div>
                <div className="score-box">
                  <span>Creep Score</span>
                  <strong>{selected.creep_score} ({selected.creep_label})</strong>
                </div>
              </div>

              {selected.monthly_delta > 0 && (
                <div className="alert-banner">
                  <strong>
                    Bill increased by ₹{selected.monthly_delta}/mo (+{selected.pct_hike}%) = ₹
                    {selected.annual_leak.toLocaleString("en-IN")}/yr leak
                  </strong>
                  <ul>
                    {selected.line_diffs.map((d, idx) => (
                      <li key={idx}>{d.reason}</li>
                    ))}
                  </ul>
                </div>
              )}

              {selected.promo_warning && (
                <div className="warn-banner">
                  <strong>
                    Promo Step-Up Warning: Intro offer (₹{selected.promo_warning.promo_price}/mo) ends in{" "}
                    {selected.promo_warning.days_left} days!
                  </strong>
                  <p>
                    Next cycle jumps to ₹{selected.promo_warning.standard_price}/mo (+₹
                    {selected.promo_warning.step_up_monthly}/mo or +₹
                    {selected.promo_warning.step_up_annual.toLocaleString("en-IN")}/yr).
                  </p>
                </div>
              )}

              {selected.monthly_delta <= 0 && !selected.promo_warning && (
                <div className="ok-banner">
                  No price creep detected yet. Add two monthly bills to compare line-item changes.
                </div>
              )}

              <div className="action-center">
                <h3>3. Action Center ({selected.payment_method} Playbook)</h3>
                <ol>
                  {selected.playbook.map((step, i) => (
                    <li key={i}>{step}</li>
                  ))}
                </ol>

                <div className="decision-bar">
                  <span>Log Your Decision:</span>
                  <button
                    className={selected.status === "Active" ? "btn-active" : "btn-secondary"}
                    onClick={() => handleStatusChange(selected.id, "Active")}
                  >
                    Retain Plan
                  </button>
                  <button
                    className={selected.status === "Downgraded" ? "btn-active" : "btn-secondary"}
                    onClick={() => handleStatusChange(selected.id, "Downgraded")}
                  >
                    Downgraded
                  </button>
                  <button
                    className={selected.status === "Cancelled" ? "btn-active" : "btn-secondary"}
                    onClick={() => handleStatusChange(selected.id, "Cancelled")}
                  >
                    Cancelled
                  </button>
                </div>
              </div>
            </>
          ) : (
            <p className="muted">Select or add a subscription to view line-item findings.</p>
          )}
        </div>
      </main>
    </div>
  );
}