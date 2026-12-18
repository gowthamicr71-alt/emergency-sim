import { useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Lenis from "lenis";
import GrainOverlay from "./GrainOverlay";
import CustomCursor from "./CustomCursor";
import Navbar from "./Navbar";
import HeroSection from "./HeroSection";
import HeroVideoExpand from "./HeroVideoExpand";
import WorkWall from "./WorkWall";
import StatementSection from "./StatementSection";
import VideoBreak from "./VideoBreak";
import CaseSequence from "./CaseSequence";
import ServicesSection from "./ServicesSection";
import Footer from "./Footer";

gsap.registerPlugin(ScrollTrigger);

export default function LandingShell() {
  const [reducedMotion, setReducedMotion] = useState(false);
  const heroProgressRef = useRef(0);

  useEffect(() => {
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReducedMotion(mq.matches);
    const onChange = (e: MediaQueryListEvent) => setReducedMotion(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  useEffect(() => {
    if (reducedMotion) return;

    const lenis = new Lenis({
      lerp: 0.085,
      smoothWheel: true,
      syncTouch: false,
    });

    lenis.on("scroll", ScrollTrigger.update);

    const onTick = (time: number) => {
      lenis.raf(time * 1000);
    };

    gsap.ticker.add(onTick);
    gsap.ticker.lagSmoothing(0);
    ScrollTrigger.refresh();

    return () => {
      gsap.ticker.remove(onTick);
      lenis.destroy();
    };
  }, [reducedMotion]);

  return (
    <div className="relative min-h-screen bg-[#060606] text-white">
      <GrainOverlay />
      <CustomCursor />
      <Navbar reducedMotion={reducedMotion} />

      <main>
        <HeroSection reducedMotion={reducedMotion} heroProgressRef={heroProgressRef} />
        <HeroVideoExpand reducedMotion={reducedMotion} />
        <WorkWall reducedMotion={reducedMotion} />
        <StatementSection reducedMotion={reducedMotion} />
        <VideoBreak reducedMotion={reducedMotion} />
        <CaseSequence reducedMotion={reducedMotion} />
        <ServicesSection reducedMotion={reducedMotion} />
      </main>

      <Footer reducedMotion={reducedMotion} />
    </div>
  );
}
