import { ArrowUp, ArrowUpRight } from "lucide-react";
import { DASHBOARD_URL, REPO_URL } from "@/data/links";

export default function Footer({ reducedMotion }: { reducedMotion: boolean }) {
  const scrollToTop = () => {
    window.scrollTo({ top: 0, behavior: reducedMotion ? "auto" : "smooth" });
  };

  return (
    <footer
      id="contact"
      aria-label="Project footer and credits"
      className="relative z-20 border-t border-white/12 bg-[#060606] px-4 pb-8 pt-20 sm:px-6 md:px-10 md:pt-28"
    >
      <div className="mx-auto max-w-[1440px]">
        {/* Contact & Live Demo CTA */}
        <div className="mb-20 grid grid-cols-1 gap-10 md:mb-28 md:grid-cols-12 md:gap-4">
          <div className="md:col-span-7">
            <span className="mono-label mb-4 block text-[#727272]">
              06 / DEMONSTRATION &amp; SOURCE
            </span>
            <h2 className="text-[clamp(36px,5.5vw,76px)] font-normal leading-[0.94] tracking-[-0.03em] text-[#727272]">
              {DASHBOARD_URL ? (
                <>Explore the <span className="text-white">live control centre</span> or inspect the repository.</>
              ) : (
                <>Inspect the <span className="text-white">source</span> behind the simulator.</>
              )}
            </h2>
          </div>

          <div className="flex flex-col justify-end gap-5 md:col-span-5 md:items-end md:text-right">
            {DASHBOARD_URL && (
              <a
                href={DASHBOARD_URL}
                className="link-underline inline-flex items-center gap-2 text-[22px] font-normal tracking-[-0.02em] text-white"
              >
                <span>Open the live simulator</span>
                <ArrowUpRight className="h-5 w-5" />
              </a>
            )}

            <a
              href={REPO_URL}
              target="_blank"
              rel="noreferrer"
              className={DASHBOARD_URL
                ? "link-underline mono-label text-[#727272] transition-colors hover:text-white"
                : "link-underline inline-flex items-center gap-2 text-[22px] font-normal tracking-[-0.02em] text-white"}
            >
              <span>View the repository on GitHub</span>
              {!DASHBOARD_URL && <ArrowUpRight className="h-5 w-5" />}
            </a>
          </div>
        </div>

        {/* Top meta bar above wordmark */}
        <div className="flex flex-wrap items-center justify-between gap-4 border-t border-white/12 pt-5 text-[#727272]">
          <span className="mono-label">RYAN · GOWTHAMI · MACARIO</span>
          <span className="mono-label">ACADEMIC SIMULATION ONLY — NOT A LIVE DISPATCH SERVICE</span>
          <button
            type="button"
            onClick={scrollToTop}
            className="link-underline mono-label inline-flex items-center gap-1.5 text-white"
          >
            <span>BACK TO TOP</span>
            <ArrowUp className="h-3 w-3" />
          </button>
        </div>

        {/* Oversized full-width wordmark */}
        <div className="my-8 overflow-hidden md:my-10">
          <p
            aria-hidden="true"
            className="select-none text-center text-[13.2vw] font-normal leading-[0.82] tracking-[-0.045em] text-white whitespace-nowrap"
          >
            EMERGENCY SIM
          </p>
        </div>

        {/* Bottom credits */}
        <div className="flex flex-col justify-between gap-3 border-t border-white/12 pt-5 text-[#727272] md:flex-row md:items-center">
          <span className="mono-label text-[9px]">
            © 2026 EMERGENCY DISPATCH &amp; TRAFFIC ROUTING SIMULATOR
          </span>
          <span className="mono-label text-[9px] leading-relaxed">
            EARTH: NASA EARTH OBSERVATORY BLUE &amp; BLACK MARBLE · SATELLITE: SENTINEL-2 CLOUDLESS – S2MAPS.EU BY EOX IT SERVICES GMBH (CONTAINS MODIFIED COPERNICUS SENTINEL DATA) · ROAD GRAPH: © OPENSTREETMAP CONTRIBUTORS (ODBL 1.0)
            <br />
            PHOTOS &amp; VIDEO VIA WIKIMEDIA COMMONS:{" "}
            <a className="link-underline" href="https://commons.wikimedia.org/wiki/File:Aerial_view_of_Bangalore_Palace_and_Palace_Grounds_(2).jpg" target="_blank" rel="noreferrer">AERIAL VIEW OF BANGALORE PALACE</a>{" "}
            — VINU THOMAS,{" "}
            <a className="link-underline" href="https://creativecommons.org/licenses/by-sa/2.0/" target="_blank" rel="noreferrer">CC BY-SA 2.0</a>
            {" "}·{" "}
            <a className="link-underline" href="https://commons.wikimedia.org/wiki/File:Vidhana_Soudha_in_night_3.jpg" target="_blank" rel="noreferrer">VIDHANA SOUDHA IN NIGHT 3</a>{" "}
            — GPKP,{" "}
            <a className="link-underline" href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer">CC BY-SA 4.0</a>
            {" "}·{" "}
            <a className="link-underline" href="https://commons.wikimedia.org/wiki/File:Timelapse_of_I-285_and_SR_400_interchange_construction_in_Georgia_USA.webm" target="_blank" rel="noreferrer">I-285 / SR 400 INTERCHANGE TIMELAPSE</a>{" "}
            — GEORGIA DOT,{" "}
            <a className="link-underline" href="https://creativecommons.org/licenses/by/3.0/" target="_blank" rel="noreferrer">CC BY 3.0</a>
            . IMAGES RESIZED AND CONVERTED TO WEBP.
          </span>
        </div>
      </div>
    </footer>
  );
}
