// KpiCharts — live operational KPIs from the running engine, plus two charts over simulated time.
// Two measures with different units get two charts (never a dual axis).
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Label } from "recharts";

const axis = { stroke: "var(--text-secondary)", fontSize: 11, tickLine: false };
const fmtHour = (h) => {
  const m = Math.round((h % 24) * 60);
  return `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
};

function Metric({ label, value, unit, note }) {
  return (
    <div className="metric">
      <dt>{label}</dt>
      <dd>{value}{unit && <span className="metric-unit"> {unit}</span>}</dd>
      {note && <dd className="metric-note">{note}</dd>}
    </div>
  );
}

export default function KpiCharts({ kpis, history }) {
  return (
    <section className="panel kpis" aria-labelledby="kpi-title">
      <h2 id="kpi-title">Live operations</h2>
      <p className="scope">Live run in progress. Operational results for comparison are on the Results tab.</p>
      <dl className="metrics">
        <Metric label="Average response so far" value={kpis.avg_response_min.toFixed(1)} unit="min" />
        <Metric label="Units busy" value={kpis.units_busy} note="of all units" />
        <Metric label="Incidents waiting" value={kpis.incidents_waiting} note="no unit assigned" />
        <Metric label="Incidents closed" value={kpis.closed} note="since run start" />
      </dl>

      <h3>Average response time, by simulated hour</h3>
      <ResponsiveContainer width="100%" height={140}>
        <LineChart data={history} margin={{ top: 6, right: 12, bottom: 14, left: 0 }}>
          <CartesianGrid stroke="var(--grid)" vertical={false} />
          <XAxis dataKey="hour" type="number" domain={["dataMin", "dataMax"]} tickFormatter={fmtHour} {...axis}>
            <Label value="Simulated time" position="insideBottom" offset={-6} fill="var(--text-secondary)" fontSize={11} />
          </XAxis>
          <YAxis {...axis} allowDecimals width={44}>
            <Label value="min" angle={-90} position="insideLeft" fill="var(--text-secondary)" fontSize={11} />
          </YAxis>
          <Tooltip labelFormatter={fmtHour} formatter={(v) => [`${Number(v).toFixed(2)} min`, "Average response"]} />
          <Legend iconType="plainline" wrapperStyle={{ fontSize: 12 }} />
          <Line name="Average response" dataKey="avg_response_min" stroke="var(--series-1)" strokeWidth={2} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>

      <h3>Workload, by simulated hour</h3>
      <ResponsiveContainer width="100%" height={150}>
        <LineChart data={history} margin={{ top: 6, right: 12, bottom: 14, left: 0 }}>
          <CartesianGrid stroke="var(--grid)" vertical={false} />
          <XAxis dataKey="hour" type="number" domain={["dataMin", "dataMax"]} tickFormatter={fmtHour} {...axis}>
            <Label value="Simulated time" position="insideBottom" offset={-6} fill="var(--text-secondary)" fontSize={11} />
          </XAxis>
          <YAxis {...axis} allowDecimals={false} width={44}>
            <Label value="count" angle={-90} position="insideLeft" fill="var(--text-secondary)" fontSize={11} />
          </YAxis>
          <Tooltip labelFormatter={fmtHour} />
          <Legend iconType="plainline" wrapperStyle={{ fontSize: 12 }} />
          <Line name="Units busy" dataKey="units_busy" stroke="var(--series-1)" strokeWidth={2} dot={false} isAnimationActive={false} />
          <Line name="Incidents waiting" dataKey="incidents_waiting" stroke="var(--series-2)" strokeWidth={2} dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </section>
  );
}
