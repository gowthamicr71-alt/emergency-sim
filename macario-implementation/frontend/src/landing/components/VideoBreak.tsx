import { useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

gsap.registerPlugin(ScrollTrigger);

export default function VideoBreak({ reducedMotion }: { reducedMotion: boolean }) {
  const sectionRef = useRef<HTMLElement>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const [shouldLoad, setShouldLoad] = useState(false);

  useEffect(() => {
    const el = sectionRef.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setShouldLoad(true);
          io.disconnect();
        }
      },
      { rootMargin: "350px" }
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  useEffect(() => {
    const section = sectionRef.current;
    const video = videoRef.current;
    if (!section || !video || reducedMotion) return;

    const ctx = gsap.context(() => {
      gsap.fromTo(
        video,
        { scale: 1.12, yPercent: -4 },
        {
          scale: 1.0,
          yPercent: 4,
          ease: "none",
          scrollTrigger: {
            trigger: section,
            start: "top bottom",
            end: "bottom top",
            scrub: true,
          },
        }
      );
    }, section);

    return () => ctx.revert();
  }, [reducedMotion]);

  return (
    <section
      ref={sectionRef}
      aria-label="Urban traffic corridor motion study"
      className="relative z-20 h-[62vh] min-h-[400px] w-full overflow-hidden border-y border-white/10 bg-[#060606] md:h-[78vh]"
    >
      <video
        ref={videoRef}
        className="h-full w-full object-cover grayscale contrast-125 brightness-75 will-change-transform"
        src={shouldLoad ? "/media/video/traffic-interchange.webm" : undefined}
        poster="/media/video/city-break-poster.webp"
        autoPlay={!reducedMotion}
        muted
        loop
        playsInline
        preload="none"
      />

      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#060606] via-[#060606]/25 to-[#060606]"
      />

      <div className="absolute left-4 right-4 top-6 flex items-center justify-between sm:left-6 sm:right-6 md:left-10 md:right-10">
        <span className="mono-label text-white/80">03 / CONGESTION IN MOTION</span>
        <span className="mono-label text-[#727272]">DYNAMIC EDGE WEIGHTS · C(E, T) ≥ 1.0</span>
      </div>

      <div className="absolute bottom-8 left-4 right-4 mx-auto max-w-[1440px] sm:left-6 sm:right-6 md:bottom-14 md:left-10 md:right-10">
        <p className="max-w-3xl text-[clamp(32px,5vw,68px)] font-normal leading-[0.94] tracking-[-0.03em] text-[#727272]">
          A short road in a jam can be{" "}
          <span className="text-white">slower than a long clear avenue.</span>
        </p>
      </div>
    </section>
  );
}
