import { useEffect, useRef } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { SERVICES_LIST } from "@/data/simulator";

gsap.registerPlugin(ScrollTrigger);

export default function ServicesSection({ reducedMotion }: { reducedMotion: boolean }) {
  const sectionRef = useRef<HTMLElement>(null);

  useEffect(() => {
    const section = sectionRef.current;
    if (!section || reducedMotion) return;

    const ctx = gsap.context(() => {
      const rows = gsap.utils.toArray<HTMLElement>(".service-row-item");
      rows.forEach((row) => {
        gsap.fromTo(
          row,
          { y: 40, opacity: 0 },
          {
            y: 0,
            opacity: 1,
            duration: 0.95,
            ease: "power4.out",
            scrollTrigger: {
              trigger: row,
              start: "top 86%",
              once: true,
            },
          }
        );
      });
    }, section);

    return () => ctx.revert();
  }, [reducedMotion]);

  return (
    <section
      id="services"
      ref={sectionRef}
      aria-labelledby="services-heading"
      className="relative z-20 bg-[#060606] px-4 py-28 sm:px-6 md:px-10 md:py-40"
    >
      <div className="mx-auto max-w-[1440px]">
        <div className="mb-12 flex flex-wrap items-baseline justify-between gap-4 border-b border-white/12 pb-4 md:mb-16">
          <span className="mono-label text-white">05 / SYSTEM CAPABILITIES</span>
          <span className="mono-label text-[#727272]">FOUR INTEGRATED LAYERS</span>
        </div>

        <h2
          id="services-heading"
          className="mb-16 max-w-4xl text-[clamp(38px,5.6vw,78px)] font-normal leading-[0.94] tracking-[-0.03em] text-[#727272] md:mb-24"
        >
          Built from{" "}
          <span className="text-white">first-principles algorithms</span> to live browser telemetry.
        </h2>

        <div className="divide-y divide-white/12 border-y border-white/12">
          {SERVICES_LIST.map((service) => (
            <article
              key={service.index}
              className="service-row-item grid grid-cols-1 items-start gap-6 py-9 md:grid-cols-12 md:items-center md:gap-4 md:py-12"
            >
              <span className="mono-label text-[#727272] md:col-span-1">
                {service.index}
              </span>

              <h3 className="text-[clamp(28px,3.2vw,44px)] font-normal leading-[1] tracking-[-0.03em] text-white md:col-span-4">
                {service.title}
              </h3>

              <p className="text-[16px] leading-[1.2] text-[#727272] md:col-span-4 md:pr-6">
                {service.description}
              </p>

              <div className="flex flex-wrap gap-1.5 md:col-span-3 md:justify-end">
                {service.tags.map((tag) => (
                  <span
                    key={tag}
                    className="mono-label rounded-full border border-white/14 px-3 py-1.5 text-[9px] text-[#b4b4b4]"
                  >
                    {tag}
                  </span>
                ))}
              </div>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
