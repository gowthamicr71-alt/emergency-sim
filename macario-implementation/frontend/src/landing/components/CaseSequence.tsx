import { useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { CASE_SEQUENCE } from "@/data/simulator";

gsap.registerPlugin(ScrollTrigger);

export default function CaseSequence({ reducedMotion }: { reducedMotion: boolean }) {
  const trackRef = useRef<HTMLElement>(null);
  const [activeIdx, setActiveIdx] = useState(0);
  const [letterReveal, setLetterReveal] = useState(1);

  useEffect(() => {
    const track = trackRef.current;
    if (!track || reducedMotion) return;

    const ctx = gsap.context(() => {
      const mm = gsap.matchMedia();
      mm.add("(min-width: 768px)", () => {
        ScrollTrigger.create({
          trigger: track,
          start: "top top",
          end: "bottom bottom",
          scrub: true,
          onUpdate: (self) => {
            const total = CASE_SEQUENCE.length;
            const scaled = Math.min(total - 0.0001, self.progress * total);
            const idx = Math.floor(scaled);
            const local = scaled - idx; // 0..1 within current slide

            setActiveIdx((prev) => (prev === idx ? prev : idx));
            // Reveal letters left-to-right across the first 62% of each slide
            const reveal = Math.min(1, Math.max(0, local / 0.62));
            setLetterReveal(reveal);
          },
        });
      });
    }, track);

    return () => ctx.revert();
  }, [reducedMotion]);

  const current = CASE_SEQUENCE[activeIdx];
  const chars = Array.from(current.name);

  return (
    <section
      id="modules"
      ref={trackRef}
      aria-labelledby="modules-heading"
      className={`relative z-20 bg-[#060606] ${
        reducedMotion ? "py-24" : "md:h-[340vh]"
      }`}
    >
      {/* Desktop pinned sequence */}
      <div
        className={`${
          reducedMotion ? "hidden" : "hidden md:flex"
        } sticky top-0 h-[100svh] w-full flex-col justify-between overflow-hidden px-10 py-10`}
      >
        {/* Top corner mono meta labels */}
        <div className="flex items-start justify-between border-b border-white/12 pb-4">
          <div className="space-y-1">
            <span className="mono-label block text-white">{current.category}</span>
            <span className="mono-label block text-[#727272]">{current.owner}</span>
          </div>
          <div className="text-right space-y-1">
            <span className="mono-label block text-white">
              {current.id} / {String(CASE_SEQUENCE.length).padStart(2, "0")}
            </span>
            <span className="mono-label block text-[#727272]">{current.year}</span>
          </div>
        </div>

        {/* Short description top-left */}
        <div className="pointer-events-none max-w-xs pt-6">
          <p className="text-[15px] leading-[1.25] text-[#727272] transition-opacity duration-500">
            {current.description}
          </p>
        </div>

        {/* Centered giant module name revealing left-to-right from #222 to #FFF */}
        <div className="my-auto flex items-center justify-center py-8">
          <h2
            id="modules-heading"
            className="select-none text-center text-[clamp(64px,12.5vw,168px)] font-normal leading-[0.88] tracking-[-0.04em] whitespace-nowrap"
          >
            {chars.map((ch, idx) => {
              const threshold = (idx + 0.5) / chars.length;
              const lit = letterReveal >= threshold;
              return (
                <span
                  key={`${current.id}-${idx}`}
                  className="inline-block transition-colors duration-200"
                  style={{ color: lit ? "#FFFFFF" : "#222222" }}
                >
                  {ch === " " ? "\u00a0" : ch}
                </span>
              );
            })}
          </h2>
        </div>

        {/* Bottom indicator bar */}
        <div className="flex items-center justify-between border-t border-white/12 pt-4">
          <span className="mono-label text-[#727272]">CORE SYSTEM MODULES</span>
          <div className="flex items-center gap-2">
            {CASE_SEQUENCE.map((m, idx) => (
              <span
                key={m.id}
                className={`h-1 transition-all duration-300 ${
                  idx === activeIdx ? "w-8 bg-white" : "w-3 bg-white/20"
                }`}
              />
            ))}
          </div>
        </div>
      </div>

      {/* Mobile / reduced-motion stacked view */}
      <div className={`${reducedMotion ? "block" : "block md:hidden"} px-4 py-16 sm:px-6`}>
        <div className="mx-auto max-w-[1440px]">
          <div className="mb-10 flex items-baseline justify-between border-b border-white/12 pb-4">
            <span className="mono-label text-white">04 / CORE SYSTEM MODULES</span>
            <span className="mono-label text-[#727272]">ARCHITECTURE</span>
          </div>
          <div className="divide-y divide-white/12 border-b border-white/12">
            {CASE_SEQUENCE.map((item) => (
              <article key={item.id} className="py-8">
                <div className="mb-4 flex items-center justify-between">
                  <span className="mono-label text-[#727272]">{item.category}</span>
                  <span className="mono-label text-white">{item.id}</span>
                </div>
                <h3 className="text-[clamp(44px,12vw,76px)] font-normal leading-[0.9] tracking-[-0.03em] text-white">
                  {item.name}
                </h3>
                <p className="mt-4 max-w-md text-[15px] leading-[1.25] text-[#727272]">
                  {item.description}
                </p>
              </article>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
