// ResultsPage — per-strategy KPIs from GET /results (Gowthami's kpis_by_strategy()).
// Rate 6 incidents per hour is the operational result. Rate 25 is a separate overload test and is
// labelled as such, never mixed with the operational numbers.
import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis, Label } from "recharts";
import { api } from "../api.js";

const COLOR = { naive: "var(--series-2)", smart: "var(--series-1)" };
// Counts (runs, incidents) stay in the exact-values table; only the KPIs are charted.
const KPI_METRICS = ["avg_response_min", "p90_response_min", "within_8min", "avg_queue_wait_min",
  "eta_mae_s", "utilisation"];
const GROUPS = [
  { rate: 6, title: "Operational results: 6 incidents per hour", tone: "primary",
    note: "Normal load. These are the main results." },
  { rate: 25, title: "Overload test: 25 incidents per hour", tone: "overload",
    note: "Stress test above normal load. Not normal operational performance." },
];

const PERCENT_METRICS = new Set(["within_8min", "utilisation"]);
const formatValue = (metric, v) => (PERCENT_METRICS.has(metric)
  ? `${(Number(v) * 100).toFixed(1)}%` : Number(v).toFixed(1));

function MetricChart({ rows, metric }) {
  return (
    <div className="chart-card">
      <h3>{metric.replaceAll("_", " ")}</h3>
      <ResponsiveContainer width="100%" height={180}>
        <BarChart data={rows} margin={{ top: 18, right: 8, bottom: 14, left: 0 }}>
          <CartesianGrid stroke="var(--grid)" vertical={false} />
          <XAxis dataKey="strategy" stroke="var(--text-muted)" fontSize={12} tickLine={false} />
          <YAxis stroke="var(--text-muted)" fontSize={11} tickLine={false} width={44}>
            <Label value="value" angle={-90} position="insideLeft" fill="var(--text-muted)" fontSize={11} />
          </YAxis>
          <Tooltip formatter={(v) => [formatValue(metric, v), metric.replaceAll("_", " ")]} />
          <Bar dataKey={metric} radius={[4, 4, 0, 0]} maxBarSize={48} isAnimationActive={false}
            shape={(p) => <rect x={p.x} y={p.y} width={p.width} height={p.height} rx={4}
              fill={COLOR[p.payload.strategy] || "var(--series-3)"} />}>
            <LabelList dataKey={metric} position="top" fontSize={11} fill="var(--text)"
              formatter={(v) => formatValue(metric, v)} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export default function ResultsPage() {
  const [rows, setRows] = useState(null);
  const [error, setError] = useState(null);

  const load = () => {
    setError(null);
    api.results().then(setRows).catch((e) => setError(e.message));
  };
  useEffect(load, []);

  if (error) {
    return (
      <section className="panel" aria-labelledby="results-title">
        <h2 id="results-title">Results</h2>
        <p className="error" role="alert">Could not load results: {error}. Check that the backend is running.</p>
        <button type="button" onClick={load}>Try again</button>
      </section>
    );
  }
  if (rows === null) {
    return <section className="panel"><h2>Results</h2><p className="muted" role="status">Loading results…</p></section>;
  }

  const metrics = rows.length ? KPI_METRICS.filter((k) => typeof rows[0][k] === "number") : [];
  const cols = rows.length ? Object.keys(rows[0]) : [];

  return (
    <section className="panel results" aria-labelledby="results-title">
      <div className="results-head">
        <h2 id="results-title">Results by strategy</h2>
        <button type="button" onClick={load}>Refresh</button>
      </div>
      {rows.length === 0 ? (
        <div className="empty-state">
          <p><strong>No completed runs yet.</strong></p>
          <p className="muted">
            This page reads completed experiment runs from the database. It shows nothing until the server is
            configured with <code>RESULTS_SOURCE=gowthami</code> and at least one run has finished.
            Nothing is shown from the live run here, so the numbers are never mixed with simulated examples.
          </p>
        </div>
      ) : (
        <>
          {GROUPS.map((g) => {
            const grouped = rows.filter((r) => r.rate_per_hour === undefined || Number(r.rate_per_hour) === g.rate);
            if (grouped.length === 0) return null;
            return (
              <section key={g.rate} className="result-group" aria-label={g.title}>
                <span className={`rate-label ${g.tone}`}>{g.title}</span>
                <p className="scope">{g.note}</p>
                <div className="charts-grid">
                  {metrics.map((m) => <MetricChart key={m} rows={grouped} metric={m} />)}
                </div>
                <h3>Exact values</h3>
                <div className="table-scroll" tabIndex={0} role="region" aria-label={`${g.title} table, scrollable`}>
                  <table>
                    <thead><tr>{cols.map((k) => <th key={k} scope="col">{k.replaceAll("_", " ")}</th>)}</tr></thead>
                    <tbody>
                      {grouped.map((r, i) => (
                        <tr key={i}>{cols.map((k) => (
                          <td key={k}>{typeof r[k] === "number"
                            ? (Number.isInteger(r[k]) ? String(r[k]) : Number(r[k]).toFixed(2))
                            : String(r[k])}</td>
                        ))}</tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>
            );
          })}
        </>
      )}
    </section>
  );
}
