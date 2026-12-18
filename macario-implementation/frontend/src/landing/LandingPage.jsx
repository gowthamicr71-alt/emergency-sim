// The landing page ("/"). Ported from the Next.js site in C:\dispatch\landing:
// next/font -> @fontsource packages, app/layout.tsx metadata -> usePageMeta, "use client" removed.
import "@fontsource/inter-tight/400.css";
import "@fontsource/inter-tight/500.css";
import "@fontsource/geist-mono/400.css";
import "@fontsource/geist-mono/500.css";
import "./landing.css";
import LandingShell from "./components/LandingShell";
import { usePageMeta } from "../usePageMeta.js";

export default function LandingPage() {
  usePageMeta({
    title: "EMERGENCY SIM — Real-Time Dispatch & Traffic Routing Simulator",
    description:
      "Academic emergency dispatch and traffic-aware routing simulator built on Bengaluru's OpenStreetMap road graph, signal state machines, FastAPI WebSockets, and ML ETA prediction.",
    themeColor: "#060606",
    htmlClass: "dark",
    bodyClass: "bg-[#060606] text-white antialiased selection:bg-white selection:text-[#060606]",
  });
  return <LandingShell />;
}
