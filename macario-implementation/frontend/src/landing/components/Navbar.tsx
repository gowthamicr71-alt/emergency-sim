import { useEffect, useState } from "react";
import { ArrowUpRight } from "lucide-react";
import { DASHBOARD_URL, REPO_URL } from "@/data/links";

const NAV_LINKS = [
  { label: "About", href: "#about" },
  { label: "Work", href: "#work" },
  { label: "Modules", href: "#modules" },
  { label: "Architecture", href: "#services" },
  { label: "Contact", href: "#contact" },
];

export default function Navbar({ reducedMotion }: { reducedMotion: boolean }) {
  // Starts collapsed so the card never covers the hero headline; opens on demand.
  const [expanded, setExpanded] = useState(false);
  const [scrolledPast, setScrolledPast] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolledPast(window.scrollY > 36);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  const scrollToSection = (href: string) => {
    const id = href.replace("#", "");
    const target = document.getElementById(id);
    if (target) {
      target.scrollIntoView({ behavior: reducedMotion ? "auto" : "smooth" });
    }
    setExpanded(false);
  };

  return (
    <>
      {/* Fixed top-left expandable/collapsible navigation card */}
      <aside
        aria-label="Primary navigation"
        className={`fixed left-4 top-4 z-50 rounded-[10px] border border-white/10 bg-[#111111]/90 backdrop-blur-md transition-all duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] sm:left-6 sm:top-6 ${
          expanded ? "w-[236px] sm:w-[252px]" : "w-[188px] sm:w-[202px]"
        }`}
      >
        {/* Top corner mono labels (expanded only) */}
        <div
          className={`flex items-center justify-between overflow-hidden px-3.5 text-[#727272] transition-all duration-500 ease-[cubic-bezier(0.16,1,0.3,1)] ${
            expanded ? "max-h-8 pt-3 opacity-100" : "max-h-0 pt-0 opacity-0"
          }`}
        >
          <span className="mono-label text-[9px]">ES / BLR</span>
          <span className="mono-label text-[9px]">2026</span>
        </div>

        {/* Wordmark + "··" menu toggle */}
        <div className="flex h-11 items-center justify-between px-3.5">
          <a
            href="#top"
            onClick={(e) => {
              e.preventDefault();
              window.scrollTo({ top: 0, behavior: reducedMotion ? "auto" : "smooth" });
            }}
            className="text-[13px] font-medium tracking-[-0.02em] text-white transition-opacity hover:opacity-80"
          >
            Emergency Sim
          </a>

          <button
            type="button"
            aria-expanded={expanded}
            aria-label={expanded ? "Collapse navigation menu" : "Expand navigation menu"}
            onClick={() => setExpanded((v) => !v)}
            className="flex h-7 w-7 items-center justify-center rounded-[6px] border border-white/12 bg-white/[0.04] font-mono text-[13px] tracking-[0.05em] text-white transition-colors hover:bg-white/10"
          >
            {expanded ? "×" : "··"}
          </button>
        </div>

        {/* Vertical link list */}
        <nav
          aria-label="Section links"
          className={`overflow-hidden px-3.5 transition-all duration-600 ease-[cubic-bezier(0.16,1,0.3,1)] ${
            expanded ? "max-h-64 pb-2 opacity-100" : "max-h-0 pb-0 opacity-0"
          }`}
        >
          <ul className="border-t border-white/10">
            {NAV_LINKS.map((item) => (
              <li key={item.label} className="border-b border-white/10 last:border-b-0">
                <a
                  href={item.href}
                  onClick={(e) => {
                    e.preventDefault();
                    scrollToSection(item.href);
                  }}
                  className="group flex items-center justify-between py-2 text-[13px] text-[#b4b4b4] transition-colors duration-300 hover:text-white"
                >
                  <span className="link-underline">{item.label}</span>
                  <ArrowUpRight className="h-3 w-3 opacity-0 transition-all duration-300 group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:opacity-80" />
                </a>
              </li>
            ))}
          </ul>
        </nav>

        {/* Bottom corner mono labels (expanded only) */}
        <div
          className={`flex items-center justify-between overflow-hidden px-3.5 text-[#727272] transition-all duration-500 ease-[cubic-bezier(0.16,1,0.3,1)] ${
            expanded ? "max-h-8 pb-3 opacity-100" : "max-h-0 pb-0 opacity-0"
          }`}
        >
          <span className="mono-label text-[9px]">CAPSTONE 01</span>
          <span className="mono-label text-[9px]">12.97°N</span>
        </div>
      </aside>

      {/* Top-right tiny social/project links */}
      <div className="fixed right-4 top-6 z-50 flex items-center gap-4 text-[#727272] sm:right-8 sm:top-7">
        {DASHBOARD_URL && (
          <a
            href={DASHBOARD_URL}
            className="mono-label link-underline text-[#b8b8b8] transition-colors hover:text-white"
          >
            Open the live simulator
          </a>
        )}
        <a
          href={REPO_URL}
          target="_blank"
          rel="noreferrer"
          className="mono-label link-underline text-[#727272] transition-colors hover:text-white"
        >
          GitHub
        </a>
      </div>

      {/* Bottom-left persistent scroll indicator (fades once scrolled into hero) */}
      <div
        aria-hidden="true"
        className={`pointer-events-none fixed bottom-6 left-4 z-40 transition-opacity duration-500 sm:left-6 ${
          scrolledPast ? "opacity-0" : "opacity-100"
        }`}
      >
        <span className="mono-label text-[#9a9a9a]">↓ SCROLL</span>
      </div>
    </>
  );
}
