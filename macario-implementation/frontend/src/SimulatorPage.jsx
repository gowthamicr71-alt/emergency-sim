// The simulator dashboard (/simulator and /results). Its stylesheet is imported here, not in main.jsx,
// so the landing page never loads the dashboard CSS (and the other way round).
// Order matters: App (which pulls in leaflet.css) first, then styles.css, so the dashboard's overrides
// of Leaflet's defaults win, exactly as in the original main.jsx.
import App from "./App.jsx";
import "./styles.css";
import { usePageMeta } from "./usePageMeta.js";

export default function SimulatorPage({ initialPage = "live" }) {
  usePageMeta({ title: "Emergency Dispatch Simulator", themeColor: "#14110f" });
  return <App initialPage={initialPage} />;
}
