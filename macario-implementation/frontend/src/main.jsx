import React, { Suspense, lazy } from "react";
import ReactDOM from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

// One site, three addresses. Each page is its own lazy chunk: the 3D globe (three.js, GSAP) loads only
// on "/", and Leaflet and the dashboard only on /simulator and /results. Links between the landing
// page and the simulator are ordinary <a href> links (full page loads), so neither page's CSS
// ever reaches the other.
const LandingPage = lazy(() => import("./landing/LandingPage.jsx"));
const SimulatorPage = lazy(() => import("./SimulatorPage.jsx"));

const blank = <div style={{ minHeight: "100vh", background: "#060606" }} aria-busy="true" />;

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <BrowserRouter future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
      <Suspense fallback={blank}>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/simulator" element={<SimulatorPage />} />
          <Route path="/results" element={<SimulatorPage initialPage="results" />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  </React.StrictMode>,
);
