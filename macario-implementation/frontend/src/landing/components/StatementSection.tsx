import { useEffect, useRef } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import SplitType from "split-type";

gsap.registerPlugin(ScrollTrigger);

export default function StatementSection({ reducedMotion }: { reducedMotion: boolean }) {
  const sectionRef = useRef<HTMLElement>(null);
  const headlineRef = useRef<HTMLHeadingElement>(null);
  const photoRef = useRef<HTMLImageElement>(null);
  const thumbRef = useRef<HTMLImageElement>(null);

  useEffect(() => {
    const section = sectionRef.current;
    const headline = headlineRef.current;
    if (!section || !headline) return;

    if (reducedMotion) return;

    const split = new SplitType(headline, { types: "lines,chars" });

    // Wrap each line with an overflow mask so letters rise cleanly from the baseline clip
    split.lines?.forEach((line) => {
      line.style.overflow = "hidden";
      line.style.display = "block";
      line.style.paddingBottom = "0.08em";
    });

    const ctx = gsap.context(() => {
      const chars = split.chars ?? [];
      if (chars.length > 0) {
        gsap.fromTo(
          chars,
          {
            yPercent: (i) => 115 + Math.sin(i * 0.65) * 38,
            opacity: 0,
          },
          {
            yPercent: 0,
            opacity: 1,
            stagger: { amount: 0.45, from: "start" },
            ease: "power3.out",
            scrollTrigger: {
              trigger: headline,
              start: "top 86%",
              end: "top 28%",
              scrub: true,
            },
          }
        );
      }

      if (photoRef.current) {
        gsap.fromTo(
          photoRef.current,
          { scale: 1.1 },
          {
            scale: 1.0,
            ease: "none",
            scrollTrigger: {
              trigger: photoRef.current,
              start: "top bottom",
              end: "center center",
              scrub: true,
            },
          }
        );
      }

      if (thumbRef.current) {
        gsap.fromTo(
          thumbRef.current,
          { scale: 1.1 },
          {
            scale: 1.0,
            ease: "none",
            scrollTrigger: {
              trigger: thumbRef.current,
              start: "top bottom",
              end: "center center",
              scrub: true,
            },
          }
        );
      }
    }, section);

    return () => {
      ctx.revert();
      split.revert();
    };
  }, [reducedMotion]);

  return (
    <section
      id="about"
      ref={sectionRef}
      aria-labelledby="statement-heading"
      className="relative z-20 -mt-12 bg-[#060606]/90 px-4 py-28 backdrop-blur-[2px] sm:px-6 md:px-10 md:py-44"
    >
      <div className="mx-auto max-w-[1440px]">
        <div className="mb-12 flex flex-wrap items-baseline justify-between gap-4 border-b border-white/12 pb-4 md:mb-20">
          <span className="mono-label text-white">02 / THE CAPSTONE SYSTEM</span>
          <span className="mono-label text-[#727272]">
            ACADEMIC SIMULATION · CHRIST UNIVERSITY BENGALURU
          </span>
        </div>

        {/* Big scrubbed wavy SplitType headline */}
        <h2
          id="statement-heading"
          ref={headlineRef}
          className="mb-16 max-w-[18ch] text-[clamp(40px,6.4vw,96px)] font-normal leading-[0.92] tracking-[-0.03em] text-white md:mb-28"
        >
          We simulate dispatch, traffic, and routing before anything is real.
        </h2>

        {/* Two-column editorial grid: large photo left, thumbnail + arrow + grey paragraphs right */}
        <div className="grid grid-cols-1 items-start gap-8 md:grid-cols-12 md:gap-4">
          <figure className="md:col-span-7">
            <div className="relative aspect-[16/11] w-full overflow-hidden rounded-[6px] border border-white/10 bg-[#111111]">
              <img
                ref={photoRef}
                src="/media/photos/bengaluru-night.webp"
                alt="Bengaluru streets and active traffic signals at night near Vidhana Soudha"
                loading="lazy"
                className="h-full w-full object-cover will-change-transform"
              />
            </div>
            <figcaption className="mono-label mt-3 text-[10px] text-[#727272]">
              BENGALURU NIGHT CORRIDOR — SIGNALIZED JUNCTION CONTEXT
            </figcaption>
          </figure>

          <div className="md:col-span-4 md:col-start-9">
            <div className="mb-8 flex items-center gap-4">
              <div className="relative aspect-[16/10] w-36 shrink-0 overflow-hidden rounded-[4px] border border-white/12 bg-[#111111]">
                <img
                  ref={thumbRef}
                  src="/media/work/work-live-dispatch.png"
                  alt="Control Centre live snapshot thumbnail"
                  loading="lazy"
                  className="h-full w-full object-cover object-top will-change-transform"
                />
              </div>
              <span aria-hidden="true" className="text-[22px] text-white">
                ⟵
              </span>
              <span className="mono-label text-[10px] text-[#727272]">
                LIVE LEAFLET ENGINE
              </span>
            </div>

            <div className="space-y-4 text-[16px] leading-[1.2] text-[#727272]">
              <p>
                Built by <span className="text-white">Ryan, Gowthami, and Macario</span> as a 10-week software engineering capstone, Emergency Sim connects a discrete-time road simulation directly to a real-time operator dashboard.
              </p>
              <p>
                Incidents arrive as a seeded Poisson process across a 199,287-node OpenStreetMap graph of Bengaluru, while rush-hour waves, sudden jams, and Moore finite-state traffic signals reshape travel times mid-route.
              </p>
              <p>
                Every dispatch is logged to PostgreSQL and scored against A* and residual Gradient Boosting ETA predictions—allowing naive and Hungarian strategies to be compared safely under repeatable seeds.
              </p>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
