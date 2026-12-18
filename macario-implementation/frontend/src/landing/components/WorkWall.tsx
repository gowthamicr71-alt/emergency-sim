import { useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { X } from "lucide-react";
import { WORK_TILES, type WorkTile } from "@/data/simulator";

gsap.registerPlugin(ScrollTrigger);

export default function WorkWall({ reducedMotion }: { reducedMotion: boolean }) {
  const sectionRef = useRef<HTMLElement>(null);
  const gridRef = useRef<HTMLDivElement>(null);
  const [selected, setSelected] = useState<WorkTile | null>(null);

  useEffect(() => {
    const section = sectionRef.current;
    const grid = gridRef.current;
    if (!section || !grid || reducedMotion) return;

    const ctx = gsap.context(() => {
      const tiles = gsap.utils.toArray<HTMLElement>(".work-tile-item");

      // Staggered multi-speed parallax drift per tile
      tiles.forEach((tile) => {
        const speed = Number(tile.dataset.speed ?? 0);
        gsap.to(tile, {
          y: speed,
          ease: "none",
          scrollTrigger: {
            trigger: section,
            start: "top bottom",
            end: "bottom top",
            scrub: true,
          },
        });

        const img = tile.querySelector("img");
        if (img) {
          gsap.fromTo(
            img,
            { scale: 1.1 },
            {
              scale: 1.0,
              ease: "none",
              scrollTrigger: {
                trigger: tile,
                start: "top 92%",
                end: "center center",
                scrub: true,
              },
            }
          );
        }
      });

      // Dim the entire work wall to ~20% opacity as the Statement section arrives
      gsap.to(grid, {
        opacity: 0.2,
        scale: 0.96,
        ease: "none",
        scrollTrigger: {
          trigger: "#about",
          start: "top bottom",
          end: "top 35%",
          scrub: true,
        },
      });
    }, section);

    return () => ctx.revert();
  }, [reducedMotion]);

  useEffect(() => {
    if (!selected) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSelected(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [selected]);

  return (
    <section
      id="work"
      ref={sectionRef}
      aria-labelledby="work-wall-heading"
      className="relative z-10 bg-[#060606] px-4 pb-28 pt-24 sm:px-6 md:px-10 md:pb-40 md:pt-36"
    >
      <div className="mx-auto max-w-[1440px]">
        <div className="mb-12 flex flex-wrap items-baseline justify-between gap-4 border-b border-white/12 pb-4 md:mb-16">
          <span className="mono-label text-white">01 / SIMULATOR INTERFACES &amp; TELEMETRY</span>
          <span className="mono-label text-[#727272]">VERIFIED BUILDS — BENGALURU GRAPH</span>
        </div>

        <h2
          id="work-wall-heading"
          className="mb-16 max-w-4xl text-[clamp(38px,5.6vw,78px)] font-normal leading-[0.94] tracking-[-0.03em] text-[#727272] md:mb-24"
        >
          Every layer of the{" "}
          <span className="text-white">simulation stack</span>, visible in one operational view.
        </h2>

        {/* Dense 12-column staggered work wall with small 12-16px gutters */}
        <div
          ref={gridRef}
          className="grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-12 md:gap-4 will-change-transform"
        >
          {WORK_TILES.map((tile, idx) => (
            <button
              key={tile.id}
              type="button"
              data-speed={tile.speed}
              data-cursor="View"
              onClick={() => setSelected(tile)}
              className={`work-tile-item group relative flex flex-col overflow-hidden rounded-[6px] border border-white/10 bg-[#0e0e0e] text-left transition-transform duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] hover:scale-[1.03] hover:border-white/30 ${
                tile.colSpan
              } ${idx % 3 === 1 ? "md:mt-8" : ""}`}
            >
              <div className="relative aspect-[16/10] w-full overflow-hidden bg-[#111111]">
                <img
                  src={tile.image}
                  alt={tile.alt}
                  loading="lazy"
                  className="h-full w-full object-cover object-top transition-transform duration-700 ease-[cubic-bezier(0.16,1,0.3,1)] group-hover:scale-[1.03]"
                />
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#060606]/90 via-transparent to-transparent"
                />
              </div>

              <div className="flex flex-1 items-end justify-between gap-3 p-4">
                <div>
                  <span className="mono-label block text-[9px] text-[#727272]">
                    {tile.category}
                  </span>
                  <span className="mt-1 block text-[18px] font-normal tracking-[-0.02em] text-white">
                    {tile.title}
                  </span>
                </div>
                <span className="mono-label shrink-0 text-[9px] text-[#9a9a9a]">
                  {tile.metric}
                </span>
              </div>
            </button>
          ))}
        </div>
      </div>

      {/* Lightbox modal for inspecting simulator screenshots */}
      {selected ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="tile-modal-title"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setSelected(null);
          }}
          className="fixed inset-0 z-[95] flex items-center justify-center bg-[#060606]/90 p-4 backdrop-blur-md sm:p-8"
        >
          <div className="relative w-full max-w-4xl overflow-hidden rounded-[10px] border border-white/15 bg-[#111111]">
            <div className="flex items-center justify-between border-b border-white/10 px-5 py-3.5">
              <span className="mono-label text-[#727272]">
                {selected.category} · {selected.metric}
              </span>
              <button
                type="button"
                aria-label="Close preview"
                onClick={() => setSelected(null)}
                className="flex h-8 w-8 items-center justify-center rounded-full border border-white/15 text-white transition-colors hover:bg-white hover:text-[#060606]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="bg-[#060606]">
              <img
                src={selected.image}
                alt={selected.alt}
                className="max-h-[64vh] w-full object-contain"
              />
            </div>
            <div className="p-5 sm:p-6">
              <h3
                id="tile-modal-title"
                className="text-[24px] font-normal tracking-[-0.03em] text-white"
              >
                {selected.title}
              </h3>
              <p className="mt-2 max-w-2xl text-[15px] leading-[1.3] text-[#727272]">
                {selected.summary}
              </p>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
