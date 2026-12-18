import { useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { ArrowUpRight, Pause, Play } from "lucide-react";
import { DASHBOARD_URL, REPO_URL } from "@/data/links";

gsap.registerPlugin(ScrollTrigger);

export default function HeroVideoExpand({ reducedMotion }: { reducedMotion: boolean }) {
  const wrapRef = useRef<HTMLElement>(null);
  const cardRef = useRef<HTMLDivElement>(null);
  const mediaRef = useRef<HTMLVideoElement>(null);
  const [shouldLoad, setShouldLoad] = useState(false);
  const [paused, setPaused] = useState(false);

  useEffect(() => {
    const el = wrapRef.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setShouldLoad(true);
          io.disconnect();
        }
      },
      { rootMargin: "300px" }
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    const wrap = wrapRef.current;
    const card = cardRef.current;
    const media = mediaRef.current;
    if (!wrap || !card || reducedMotion) return;

    const ctx = gsap.context(() => {
      const mm = gsap.matchMedia();

      mm.add("(min-width: 768px)", () => {
        gsap.fromTo(
          card,
          {
            width: "60%",
            borderRadius: "18px",
            y: 48,
          },
          {
            width: "100%",
            borderRadius: "0px",
            y: 0,
            ease: "none",
            scrollTrigger: {
              trigger: wrap,
              start: "top 85%",
              end: "center center",
              scrub: true,
            },
          }
        );

        if (media) {
          gsap.fromTo(
            media,
            { scale: 1.1 },
            {
              scale: 1.0,
              ease: "none",
              scrollTrigger: {
                trigger: wrap,
                start: "top bottom",
                end: "bottom top",
                scrub: true,
              },
            }
          );
        }
      });
    }, wrap);

    return () => ctx.revert();
  }, [reducedMotion]);

  const togglePlay = () => {
    const vid = mediaRef.current;
    if (!vid) return;
    if (vid.paused) {
      vid.play().catch(() => {});
      setPaused(false);
    } else {
      vid.pause();
      setPaused(true);
    }
  };

  return (
    <section
      ref={wrapRef}
      aria-label="Simulation motion reel"
      className="relative z-20 -mt-[14vh] bg-transparent pb-20 pt-6 md:-mt-[18vh] md:pb-32"
    >
      <div className="mx-auto flex w-full justify-center px-4 md:px-0">
        <div
          ref={cardRef}
          className="relative aspect-[16/9] w-full overflow-hidden rounded-[12px] border border-white/12 bg-[#0c0c0c] will-change-transform md:w-[60%]"
        >
          <video
            ref={mediaRef}
            className="h-full w-full object-cover grayscale contrast-125 brightness-75 will-change-transform"
            src={shouldLoad ? "/media/video/traffic-interchange.webm" : undefined}
            poster="/media/video/hero-video-poster.webp"
            autoPlay={!reducedMotion}
            muted
            loop
            playsInline
            preload="none"
          />

          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#060606]/85 via-transparent to-[#060606]/45"
          />

          {/* Top bar metadata */}
          <div className="absolute left-4 right-4 top-4 flex items-center justify-between sm:left-6 sm:right-6 sm:top-5">
            <span className="mono-label text-white/80">
              00 / REAL-TIME SIMULATION STREAM
            </span>
            <span className="mono-label hidden text-[#999999] sm:inline">
              1 HZ WEBSOCKET SNAPSHOTS · BENGALURU OSM
            </span>
          </div>

          {/* Bottom actions */}
          <div className="absolute bottom-4 left-4 right-4 flex flex-wrap items-end justify-between gap-4 sm:bottom-6 sm:left-6 sm:right-6">
            <div>
              <p className="mono-label mb-1 text-[#9a9a9a]">SYSTEM PREVIEW</p>
              <p className="max-w-md text-[14px] leading-[1.2] text-white sm:text-[16px]">
                Every tick evaluates traffic congestion, signal states, and optimal dispatch across 18 units.
              </p>
            </div>

            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={togglePlay}
                aria-label={paused ? "Play background video" : "Pause background video"}
                className="inline-flex h-9 items-center gap-2 rounded-full border border-white/25 bg-[#060606]/70 px-3.5 text-white backdrop-blur-md transition-colors hover:border-white"
              >
                {paused ? <Play className="h-3.5 w-3.5" /> : <Pause className="h-3.5 w-3.5" />}
                <span className="mono-label text-[10px]">{paused ? "Play" : "Pause"}</span>
              </button>

              <a
                href={DASHBOARD_URL}
                className="inline-flex h-9 items-center gap-1.5 rounded-full bg-white px-4 text-[#060606] transition-opacity hover:opacity-90"
              >
                <span className="mono-label text-[10px] font-medium">Open the live simulator</span>
                <ArrowUpRight className="h-3.5 w-3.5" />
              </a>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
