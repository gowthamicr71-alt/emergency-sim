import { useEffect, useRef, useState } from "react";
import type { MutableRefObject } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import EarthScene from "./EarthScene";
import { BangaloreZoomOverlay, evaluateBangaloreZoom } from "./BangaloreZoom";

gsap.registerPlugin(ScrollTrigger);

interface HeroSectionProps {
  reducedMotion: boolean;
  heroProgressRef: MutableRefObject<number>;
}

export default function HeroSection({ reducedMotion, heroProgressRef }: HeroSectionProps) {
  const sectionRef = useRef<HTMLElement>(null);
  const taglineRef = useRef<HTMLDivElement>(null);
  const videoPreviewRef = useRef<HTMLDivElement>(null);

  const [isMobile, setIsMobile] = useState(false);
  const [inView, setInView] = useState(true);
  const [markerState, setMarkerState] = useState({ opacity: 0, typed: 0 });
  const [phase4Progress, setPhase4Progress] = useState(0);

  useEffect(() => {
    const check = () => setIsMobile(window.innerWidth < 768);
    check();
    window.addEventListener("resize", check);
    return () => window.removeEventListener("resize", check);
  }, []);

  // Pause WebGL rendering when the hero scrolls completely out of viewport
  useEffect(() => {
    const el = sectionRef.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => setInView(entry.isIntersecting),
      { threshold: 0.01 }
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    const el = sectionRef.current;
    if (!el || reducedMotion) return;

    const ctx = gsap.context(() => {
      ScrollTrigger.create({
        trigger: el,
        start: "top top",
        end: "bottom bottom",
        scrub: true,
        onUpdate: (self) => {
          const p = self.progress;
          heroProgressRef.current = p;

          const z = evaluateBangaloreZoom(p, window.innerWidth < 768);
          setMarkerState((prev) =>
            Math.abs(prev.opacity - z.markerOpacity) < 0.015 &&
            prev.typed === z.typedChars
              ? prev
              : { opacity: z.markerOpacity, typed: z.typedChars }
          );

          setPhase4Progress((prev) =>
            Math.abs(prev - z.exitProgress) < 0.015 ? prev : z.exitProgress
          );

          if (taglineRef.current) {
            const fade = Math.max(0, 1 - p / 0.24);
            taglineRef.current.style.opacity = String(fade);
            taglineRef.current.style.transform = `translate3d(0, ${-p * 60}px, 0)`;
          }
        },
      });
    }, el);

    return () => ctx.revert();
  }, [reducedMotion, heroProgressRef]);

  return (
    <section
      id="top"
      ref={sectionRef}
      aria-label="Emergency Sim orbital hero"
      className={`relative w-full bg-[#060606] ${
        reducedMotion ? "min-h-screen" : isMobile ? "h-[240vh]" : "h-[400vh]"
      }`}
    >
      <div
        className={`${
          reducedMotion ? "relative min-h-screen" : "sticky top-0 h-[100svh]"
        } w-full overflow-hidden`}
      >
        {/* 3D Earth in deep space */}
        <div className="absolute inset-0 z-0">
          <EarthScene
            progressRef={heroProgressRef}
            reduced={reducedMotion}
            isMobile={isMobile}
            inView={inView}
          />
        </div>

        {/* Subtle radial edge vignette so space blends seamlessly into #060606 */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 z-10 bg-[radial-gradient(circle_at_center,transparent_46%,#060606_96%)]"
        />

        {/* Top-left 3-line tagline (grey + white key words) */}
        <div
          ref={taglineRef}
          className="pointer-events-none absolute left-4 top-[13rem] z-20 max-w-[460px] will-change-transform sm:left-10 sm:top-[22%] md:left-[12vw]"
        >
          <p className="mono-label mb-3 text-[#727272]">
            ACADEMIC DISPATCH &amp; ROUTING SIMULATOR
          </p>
          <h1 className="text-[clamp(26px,3.1vw,42px)] font-normal leading-[0.98] tracking-[-0.03em] text-[#727272]">
            When <span className="text-white">every minute</span>
            <br />
            changes <span className="text-white">the route</span>
            <br />
            across <span className="text-white">Bengaluru.</span>
          </h1>
        </div>

        {/* Phase 3: Bengaluru reticle & typed coordinates */}
        <BangaloreZoomOverlay
          visible={markerState.opacity > 0.01}
          opacity={markerState.opacity}
          typedChars={markerState.typed}
        />

        {/* Phase 4: Preview card edge rising from bottom at 90-100% */}
        {!reducedMotion && phase4Progress > 0.01 ? (
          <div
            ref={videoPreviewRef}
            aria-hidden="true"
            className="pointer-events-none absolute bottom-0 left-1/2 z-30 w-[86vw] max-w-[960px] overflow-hidden rounded-t-[14px] border border-b-0 border-white/15 bg-[#0a0a0a]"
            style={{
              height: `${Math.round(phase4Progress * 22)}vh`,
              transform: "translate3d(-50%, 0, 0)",
              opacity: Math.min(1, phase4Progress * 1.4),
            }}
          >
            <img
              src="/media/video/hero-video-poster.webp"
              alt=""
              className="h-full w-full object-cover opacity-80"
            />
          </div>
        ) : null}

        {/* Bottom-right subtle source coordinate stamp */}
        <div className="pointer-events-none absolute bottom-6 right-4 z-20 hidden text-right sm:right-8 sm:block">
          <span className="mono-label text-[9px] text-[#727272]">
            12.9716° N · 77.5946° E · OSM + SENTINEL-2
          </span>
        </div>
      </div>
    </section>
  );
}
