import { BENGALURU_COORDS } from "@/data/simulator";
import { Quaternion, Vector3 } from "three";

export const EARTH_TILT_RAD = (23.4 * Math.PI) / 180;

// Expo/Quart easing helpers for one continuous orbital descent
export function easeOutExpo(t: number): number {
  const x = Math.min(1, Math.max(0, t));
  return x === 1 ? 1 : 1 - Math.pow(2, -10 * x);
}

export function easeInOutQuart(t: number): number {
  const x = Math.min(1, Math.max(0, t));
  return x < 0.5 ? 8 * x * x * x * x : 1 - Math.pow(-2 * x + 2, 4) / 2;
}

export function clamp01(v: number): number {
  return Math.min(1, Math.max(0, v));
}

export function rangeProgress(p: number, start: number, end: number): number {
  if (end <= start) return 0;
  return clamp01((p - start) / (end - start));
}

/**
 * Converts geographic latitude/longitude (degrees) to a 3D point on a unit sphere
 * matching Three.js SphereGeometry's equirectangular UV seam (u=0.5 at lon=0, v=1 at +90N).
 */
export function latLonToSphereVec(latDeg: number, lonDeg: number, radius = 1): Vector3 {
  const lat = (latDeg * Math.PI) / 180;
  const lon = (lonDeg * Math.PI) / 180;
  return new Vector3(
    Math.cos(lat) * Math.cos(lon) * radius,
    Math.sin(lat) * radius,
    -Math.cos(lat) * Math.sin(lon) * radius
  );
}

/**
 * Computes the quaternion rotating the 23.4°-tilted globe so Bengaluru faces +Z (camera).
 */
export function computeBengaluruTargetQuaternion(): Quaternion {
  const local = latLonToSphereVec(BENGALURU_COORDS.lat, BENGALURU_COORDS.lon, 1);
  const tilted = local.clone().applyAxisAngle(new Vector3(0, 0, 1), EARTH_TILT_RAD).normalize();
  return new Quaternion().setFromUnitVectors(tilted, new Vector3(0, 0, 1));
}

export interface ZoomState {
  /** Phase 1 (0–30%): globe alignment toward India/Bengaluru */
  alignProgress: number;
  /** Phase 2 (30–70%): orbital dolly & cloud pass-through */
  dollyProgress: number;
  /** Phase 3 (70–90%): close-up Sentinel-2 crossfade & marker */
  closeupProgress: number;
  /** Phase 4 (90–100%): marker fade out as hero video rises */
  exitProgress: number;
  /** Camera distance from Earth center */
  cameraZ: number;
  /** Camera Y offset for "falling from orbit" downward tilt */
  cameraY: number;
  /** Camera X pitch angle (radians) */
  cameraPitch: number;
  /** Cloud opacity (fades as camera pierces cloud deck) */
  cloudOpacity: number;
  /** Atmosphere rim glow multiplier */
  atmoIntensity: number;
  /** Crossfade factor into high-res Bengaluru Sentinel-2 texture */
  cityTextureBlend: number;
  /** White marker & typed coordinate label visibility (0..1) */
  markerOpacity: number;
  /** Typed character count of "BENGALURU, KARNATAKA — 12.97°N 77.59°E" */
  typedChars: number;
}

export function evaluateBangaloreZoom(progress: number, isMobile: boolean): ZoomState {
  const p = clamp01(progress);

  // Phase 1: 0% -> 30%
  const alignProgress = easeInOutQuart(rangeProgress(p, 0.0, 0.30));

  // Phase 2: 30% -> 70%
  const dollyRaw = rangeProgress(p, 0.24, 0.72);
  const dollyProgress = easeInOutQuart(dollyRaw);

  // Phase 3: 70% -> 90%
  const closeupProgress = easeOutExpo(rangeProgress(p, 0.66, 0.88));

  // Phase 4: 90% -> 100%
  const exitProgress = easeInOutQuart(rangeProgress(p, 0.89, 1.0));

  // Dolly from orbit (z = 4.65 desktop / 5.1 mobile) into surface close-up (z = 1.052)
  const orbitZ = isMobile ? 5.15 : 4.55;
  const closeupZ = isMobile ? 1.085 : 1.052;
  const midZ = orbitZ + (closeupZ - orbitZ) * dollyProgress;
  const fineZ = midZ - closeupProgress * (isMobile ? 0.015 : 0.012);

  // Slight orbital descent curve ("falling from orbit" downward tilt)
  const arcTilt = Math.sin(dollyProgress * Math.PI) * 0.14;
  const cameraY = arcTilt * 0.22;
  const cameraPitch = -arcTilt * 0.26;

  // Clouds intensify briefly as we approach, then fade out cleanly as we pass through
  const cloudOpacity =
    p < 0.42 ? 0.46 : p < 0.68 ? 0.46 * (1 - rangeProgress(p, 0.42, 0.68)) : 0;

  // Atmosphere fresnel glow swells during orbital descent, softens at ground close-up
  const atmoIntensity = 1.0 + Math.sin(rangeProgress(p, 0.25, 0.78) * Math.PI) * 0.85;

  // Sentinel-2 close-up crossfade starts in late Phase 2 / Phase 3
  const cityTextureBlend = easeOutExpo(rangeProgress(p, 0.62, 0.82));

  // Marker & mono typewriter appear during Phase 3 and fade during Phase 4
  const markerIn = easeOutExpo(rangeProgress(p, 0.70, 0.77));
  const markerOut = 1 - easeInOutQuart(rangeProgress(p, 0.89, 0.96));
  const markerOpacity = clamp01(markerIn * markerOut);

  const labelLen = BENGALURU_COORDS.label.length;
  const typeProgress = clamp01(rangeProgress(p, 0.71, 0.84));
  const typedChars = Math.round(typeProgress * labelLen);

  return {
    alignProgress,
    dollyProgress,
    closeupProgress,
    exitProgress,
    cameraZ: fineZ,
    cameraY,
    cameraPitch,
    cloudOpacity,
    atmoIntensity,
    cityTextureBlend,
    markerOpacity,
    typedChars,
  };
}

interface BangaloreMarkerProps {
  visible: boolean;
  opacity: number;
  typedChars: number;
}

export function BangaloreZoomOverlay({ visible, opacity, typedChars }: BangaloreMarkerProps) {
  if (!visible && opacity <= 0.01) return null;

  const fullLabel = BENGALURU_COORDS.label;
  const shown = fullLabel.slice(0, typedChars);

  return (
    <div
      aria-live="polite"
      className="pointer-events-none absolute inset-0 z-20 flex items-center justify-center"
      style={{ opacity }}
    >
      {/* Target reticle centered over Bengaluru */}
      <div className="relative flex flex-col items-center">
        <div className="relative flex h-12 w-12 items-center justify-center">
          <span className="absolute inset-0 rounded-full border border-white/35" />
          <span className="target-dot h-2 w-2 rounded-full bg-white" />
        </div>

        {/* Mono typewriter label */}
        <div className="mt-5 flex items-center gap-2 rounded-full border border-white/15 bg-[#060606]/75 px-3.5 py-1.5 backdrop-blur-md">
          <span className="h-1.5 w-1.5 rounded-full bg-white" />
          <span className="mono-label whitespace-nowrap text-[10px] text-white sm:text-[11px]">
            {shown}
            <span className="ml-0.5 inline-block h-2.5 w-[5px] bg-white/80 align-middle" />
          </span>
        </div>
      </div>
    </div>
  );
}
