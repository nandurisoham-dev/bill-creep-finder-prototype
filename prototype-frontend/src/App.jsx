import { useEffect, useState } from "react";
import "./App.css";

const API = "http://127.0.0.1:8000";

export default function App() {
  const [data, setData] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [loading, setLoading] = useState(true);

  // Add subscription form
  const [name, setName] = useState("");
  const [paymentMethod, setPaymentMethod] = useState("UPI AutoPay");

  // Add bill comparison form
  const [month, setMonth] = useState("Dec 2026");
  const [itemLabel, setItemLabel] = useState("Base Plan");
  const [itemAmount, setItemAmount] = useState("");
  const [feeLabel, setFeeLabel] = useState("");
  const [feeAmount, setFeeAmount] = useState("");

  async function loadDashboard() {
    setLoading(true);
    const res = await fetch(`${API}/dashboard`);
    const json = await res.json();
    setData(json);
    if (!selectedId && json.subscriptions.length > 0) {
      setSelectedId(json.subscriptions[0].id);
    }
    setLoading(false);
  }

  useEffect(() => {
    loadDashboard();
  }, []);

  async function handleAddSubscription(e) {
    e.preventDefault();
    if (!name.trim()) return;
    const res = await fetch(`${API}/subscriptions`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ name, payment_method: paymentMethod }),
    });
    const created = await res.json();
    setName("");
    await loadDashboard();
    setSelectedId(created.id);
  }

  async function handleAddBill(e) {
    e.preventDefault();
    if (!selectedId || !itemAmount) return;
    const items = [{ label: itemLabel || "Base Plan", amount: parseFloat(itemAmount) }];
    if (feeLabel.trim() && feeAmount !== "") {
      items.push({ label: feeLabel.trim(), amount: parseFloat(feeAmount) });
    }
    await fetch(`${API}/subscriptions/${selectedId}/bills`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ billing_month: month, items }),
    });
    setItemAmount("");
    setFeeLabel("");
    setFeeAmount("");
    await loadDashboard();
  }

  async function handleStatusChange(subId, status) {
    await fetch(`${API}/subscriptions/${subId}/action`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    });
    await loadDashboard();
  }

  async function handlePurge() {
    await fetch(`${API}/purge`, { method: "DELETE" });
    setSelectedId(null);
    await loadDashboard();
  }

  async function handleResetDemo() {
    await fetch(`${API}/reset-demo`, { method: "POST" });
    setSelectedId(null);
    await loadDashboard();
  }

  if (loading || !data) {
    return <div className="container">Loading Bill Creep Finder Prototype...</div>;
  }

  const selected = data.subscriptions.find((s) => s.id === selectedId) || data.subscriptions[0];

  return (
    <div className="container">
      <header className="topbar">
        <div>
          <h1>Bill Creep Finder</h1>
          <p className="subtitle">Privacy-first recurring bill & UPI AutoPay leak detector (Prototype v0.1)</p>
        </div>
        <div className="privacy-controls">
          <span className="badge-privacy">No Bank Login • Local SQLite</span>
          <button className="btn-secondary" onClick={handleResetDemo}>Reset Demo Bills</button>
          <button className="btn-danger" onClick={handlePurge}>Purge All Data</button>
        </div>
      </header>

      {/* Screen 1: Annual Leak Overview */}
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
        {/* Left Column: Subscriptions & Bill Entry */}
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
                  placeholder="Amount (₹ or -₹)"
                  value={feeAmount}
                  onChange={(e) => setFeeAmount(e.target.value)}
                />
              </div>
              <button type="submit" className="btn-primary">Compare Against Previous Bill</button>
            </form>
          )}
        </div>

        {/* Right Column: Line-Item Diff & Action Center */}
        <div className="panel">
          {selected ? (
            <>
              <div className="detail-header">
                <div>
                  <h2>2. Line-Item Creep Breakdown — {selected.name}</h2>
                  <p className="muted">
                    {selected.previous_month
                      ? `Comparing ${selected.previous_month} (₹${selected.previous_total}) → ${selected.latest_month} (₹${selected.latest_total})`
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

              {/* Screen 4: Action Center & Decision Log */}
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