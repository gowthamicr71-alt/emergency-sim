import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import type { MutableRefObject } from "react";
import { Canvas, useFrame, useLoader, useThree } from "@react-three/fiber";
import {
  AdditiveBlending,
  BackSide,
  BufferAttribute,
  BufferGeometry,
  Group,
  Mesh,
  Quaternion,
  ShaderMaterial,
  SRGBColorSpace,
  Texture,
  TextureLoader,
  Vector2,
  Vector3,
} from "three";
import {
  EARTH_TILT_RAD,
  computeBengaluruTargetQuaternion,
  evaluateBangaloreZoom,
} from "./BangaloreZoom";
import { BENGALURU_COORDS } from "@/data/simulator";

const BLR_U = (BENGALURU_COORDS.lon + 180) / 360; // 0.71554
const BLR_V = (BENGALURU_COORDS.lat + 90) / 180; // 0.572064
// Wide Sentinel-2 tile spans ±0.55° around Bengaluru (1.1° × 1.1°)
const PATCH_DU = 1.1 / 360;
const PATCH_DV = 1.1 / 180;

const EARTH_VERTEX_SHADER = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vWorldNormal;
  varying vec3 vWorldPosition;

  void main() {
    vUv = uv;
    vec4 worldPos = modelMatrix * vec4(position, 1.0);
    vWorldPosition = worldPos.xyz;
    vWorldNormal = normalize(mat3(modelMatrix) * normal);
    gl_Position = projectionMatrix * viewMatrix * worldPos;
  }
`;

const EARTH_FRAGMENT_SHADER = /* glsl */ `
  uniform sampler2D uDayMap;
  uniform sampler2D uNightMap;
  uniform sampler2D uSpecularMap;
  uniform sampler2D uBumpMap;
  uniform sampler2D uCityMap;
  uniform float uHasCityMap;
  uniform float uCityBlend;
  uniform vec3 uSunDir;
  uniform vec2 uCityCenterUv;
  uniform vec2 uCitySpanUv;

  varying vec2 vUv;
  varying vec3 vWorldNormal;
  varying vec3 vWorldPosition;

  void main() {
    vec3 N = normalize(vWorldNormal);
    vec3 L = normalize(uSunDir);
    vec3 V = normalize(cameraPosition - vWorldPosition);

    // Subtle procedural micro-bump from topology heightmap
    float hC = texture2D(uBumpMap, vUv).r;
    float hR = texture2D(uBumpMap, vUv + vec2(0.0005, 0.0)).r;
    float hU = texture2D(uBumpMap, vUv + vec2(0.0, 0.001)).r;
    vec3 bumpOffset = vec3((hC - hR) * 0.28, (hC - hU) * 0.28, 0.0);
    vec3 Nb = normalize(N + bumpOffset);

    float ndotl = dot(Nb, L);
    float dayFactor = smoothstep(-0.18, 0.28, ndotl);
    float nightFactor = smoothstep(0.10, -0.25, ndotl);

    vec3 dayColor = texture2D(uDayMap, vUv).rgb;
    vec3 nightColor = texture2D(uNightMap, vUv).rgb;
    float waterMask = texture2D(uSpecularMap, vUv).r;

    // Crossfade into Copernicus Sentinel-2 close-up around Bengaluru
    if (uHasCityMap > 0.5 && uCityBlend > 0.001) {
      vec2 rel = (vUv - uCityCenterUv) / uCitySpanUv + 0.5;
      if (rel.x > 0.0 && rel.x < 1.0 && rel.y > 0.0 && rel.y < 1.0) {
        vec2 distCenter = (rel - 0.5) * 2.0;
        float radialMask = 1.0 - smoothstep(0.55, 0.98, length(distCenter));
        vec3 cityColor = texture2D(uCityMap, rel).rgb;
        dayColor = mix(dayColor, cityColor, uCityBlend * radialMask);
      }
    }

    // No ocean specular highlight: at this camera angle it showed as a white glare over the Pacific.
    // Direct sun illumination + soft ambient + warm emissive city lights on dark hemisphere
    vec3 litDay = dayColor * (0.045 + 1.08 * max(ndotl, 0.0));
    vec3 emissiveNight = nightColor * vec3(1.45, 1.25, 0.95) * nightFactor * 1.35;

    vec3 color = mix(emissiveNight, litDay, dayFactor) + emissiveNight * 0.35;

    gl_FragColor = vec4(color, 1.0);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

const ATMO_VERTEX_SHADER = /* glsl */ `
  varying vec3 vNormal;
  varying vec3 vViewDir;

  void main() {
    vec4 worldPos = modelMatrix * vec4(position, 1.0);
    vNormal = normalize(mat3(modelMatrix) * normal);
    vViewDir = normalize(cameraPosition - worldPos.xyz);
    gl_Position = projectionMatrix * viewMatrix * worldPos;
  }
`;

const ATMO_FRAGMENT_SHADER = /* glsl */ `
  uniform float uIntensity;
  varying vec3 vNormal;
  varying vec3 vViewDir;

  void main() {
    float rim = clamp(1.0 - max(dot(-vNormal, vViewDir), 0.0), 0.0, 1.0);
    float glow = pow(rim, 3.6) * 0.58 * uIntensity;
    gl_FragColor = vec4(0.38, 0.64, 0.98, glow);
  }
`;

const STAR_VERTEX_SHADER = /* glsl */ `
  attribute float aSize;
  attribute float aPhase;
  uniform float uTime;
  varying float vAlpha;

  void main() {
    vec4 mvPos = modelViewMatrix * vec4(position, 1.0);
    gl_Position = projectionMatrix * mvPos;
    // Capped: stars that drift close to the camera otherwise grow into a large white glare
    gl_PointSize = min(aSize * (220.0 / max(-mvPos.z, 1.0)), 6.0);
    vAlpha = 0.35 + 0.65 * (0.5 + 0.5 * sin(uTime * 1.35 + aPhase));
  }
`;

const STAR_FRAGMENT_SHADER = /* glsl */ `
  varying float vAlpha;
  void main() {
    float d = length(gl_PointCoord - vec2(0.5));
    if (d > 0.5) discard;
    float falloff = smoothstep(0.5, 0.05, d);
    gl_FragColor = vec4(0.88, 0.91, 0.96, falloff * vAlpha * 0.8);
  }
`;

function Starfield({
  reduced,
  milkyWayMap,
}: {
  reduced: boolean;
  milkyWayMap: Texture;
}) {
  const matRef = useRef<ShaderMaterial>(null);
  const groupRef = useRef<Group>(null);

  const geometry = useMemo(() => {
    const count = 3200;
    const positions = new Float32Array(count * 3);
    const sizes = new Float32Array(count);
    const phases = new Float32Array(count);

    // Deterministic pseudo-random for hydration stability
    let seed = 4219;
    const rand = () => {
      seed = (seed * 16807) % 2147483647;
      return (seed - 1) / 2147483646;
    };

    for (let i = 0; i < count; i++) {
      const radius = 14 + rand() * 34;
      const theta = rand() * Math.PI * 2;
      const phi = Math.acos(2 * rand() - 1);
      positions[i * 3] = radius * Math.sin(phi) * Math.cos(theta);
      positions[i * 3 + 1] = radius * Math.sin(phi) * Math.sin(theta);
      positions[i * 3 + 2] = radius * Math.cos(phi);
      sizes[i] = 0.6 + Math.pow(rand(), 3.0) * 2.6;
      phases[i] = rand() * Math.PI * 2;
    }

    const geo = new BufferGeometry();
    geo.setAttribute("position", new BufferAttribute(positions, 3));
    geo.setAttribute("aSize", new BufferAttribute(sizes, 1));
    geo.setAttribute("aPhase", new BufferAttribute(phases, 1));
    return geo;
  }, []);

  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
    }),
    []
  );

  useFrame((_, delta) => {
    if (reduced) return;
    if (matRef.current) matRef.current.uniforms.uTime.value += delta;
    if (groupRef.current) groupRef.current.rotation.y += delta * 0.0025;
  });

  return (
    <group ref={groupRef}>
      <mesh scale={48}>
        <sphereGeometry args={[1, 32, 24]} />
        <meshBasicMaterial
          map={milkyWayMap}
          side={BackSide}
          transparent
          opacity={0.08}
          depthWrite={false}
        />
      </mesh>
      <points geometry={geometry}>
        <shaderMaterial
          ref={matRef}
          vertexShader={STAR_VERTEX_SHADER}
          fragmentShader={STAR_FRAGMENT_SHADER}
          uniforms={uniforms}
          transparent
          depthWrite={false}
          blending={AdditiveBlending}
        />
      </points>
    </group>
  );
}

interface EarthRigProps {
  progressRef: MutableRefObject<number>;
  mouseRef: MutableRefObject<{ x: number; y: number }>;
  reduced: boolean;
  isMobile: boolean;
}

function EarthRig({ progressRef, mouseRef, reduced, isMobile }: EarthRigProps) {
  const res = isMobile ? "1k" : "2k";
  const [dayMap, nightMap, bumpMap, specularMap, cloudsMap, milkyWayMap] = useLoader(
    TextureLoader,
    [
      `/textures/earth/earth-day-${res}.webp`,
      `/textures/earth/earth-night-${res}.webp`,
      `/textures/earth/earth-bump-${res}.webp`,
      `/textures/earth/earth-specular-${res}.webp`,
      `/textures/earth/earth-clouds-${res}.webp`,
      "/textures/earth/milky-way.webp",
    ]
  );

  // Lazy-load Sentinel-2 close-up texture only once scroll zoom starts
  const [cityMap, setCityMap] = useState<Texture | null>(null);
  const cityRequestedRef = useRef(false);

  useEffect(() => {
    dayMap.colorSpace = SRGBColorSpace;
    nightMap.colorSpace = SRGBColorSpace;
    milkyWayMap.colorSpace = SRGBColorSpace;
    dayMap.anisotropy = 8;
  }, [dayMap, nightMap, milkyWayMap]);

  const earthUniforms = useMemo(
    () => ({
      uDayMap: { value: dayMap },
      uNightMap: { value: nightMap },
      uSpecularMap: { value: specularMap },
      uBumpMap: { value: bumpMap },
      uCityMap: { value: dayMap },
      uHasCityMap: { value: 0 },
      uCityBlend: { value: 0 },
      // Sun positioned upper-left-front so India is brightly sunlit at zoom end
      uSunDir: { value: new Vector3(-0.55, 0.42, 0.72).normalize() },
      uCityCenterUv: { value: new Vector2(BLR_U, BLR_V) },
      uCitySpanUv: { value: new Vector2(PATCH_DU, PATCH_DV) },
    }),
    [dayMap, nightMap, specularMap, bumpMap]
  );

  const atmoUniforms = useMemo(
    () => ({
      uIntensity: { value: 1.0 },
    }),
    []
  );

  const globeGroup = useRef<Group>(null);
  const cloudMesh = useRef<Mesh>(null);
  const earthMatRef = useRef<ShaderMaterial>(null);
  const atmoMatRef = useRef<ShaderMaterial>(null);

  const targetQuat = useMemo(() => computeBengaluruTargetQuaternion(), []);
  const identityQuat = useMemo(() => new Quaternion(), []);
  const idleAngleRef = useRef(0.35);

  const { camera } = useThree();

  useFrame((_, delta) => {
    const p = reduced ? 0 : progressRef.current;

    // Lazy-load high-res Bengaluru Sentinel-2 texture as soon as scroll zoom begins
    if (p > 0.02 && !cityRequestedRef.current) {
      cityRequestedRef.current = true;
      const loader = new TextureLoader();
      loader.load(`/textures/earth/bengaluru-sentinel2-${res}.webp`, (tex) => {
        tex.colorSpace = SRGBColorSpace;
        tex.anisotropy = 8;
        setCityMap(tex);
      });
    }

    if (cityMap && earthMatRef.current && earthMatRef.current.uniforms.uHasCityMap.value === 0) {
      earthMatRef.current.uniforms.uCityMap.value = cityMap;
      earthMatRef.current.uniforms.uHasCityMap.value = 1;
    }

    const z = evaluateBangaloreZoom(p, isMobile);

    // Idle axial spin fades smoothly to 0 once user starts scrolling
    if (!reduced) {
      const spinWeight = Math.max(0, 1 - p / 0.08);
      idleAngleRef.current += delta * 0.055 * spinWeight;
    }

    if (globeGroup.current) {
      const idleQuat = new Quaternion().setFromAxisAngle(
        new Vector3(0, 1, 0),
        idleAngleRef.current
      );
      const startQuat = identityQuat.clone().multiply(idleQuat);
      globeGroup.current.quaternion.copy(startQuat).slerp(targetQuat, z.alignProgress);
    }

    // Cloud layer rotates slightly faster than planet and fades out on orbital entry
    if (cloudMesh.current) {
      if (!reduced) cloudMesh.current.rotation.y += delta * 0.012;
      const mat = cloudMesh.current.material as { opacity: number };
      mat.opacity = z.cloudOpacity;
    }

    if (earthMatRef.current) {
      earthMatRef.current.uniforms.uCityBlend.value = z.cityTextureBlend;
    }
    if (atmoMatRef.current) {
      atmoMatRef.current.uniforms.uIntensity.value = z.atmoIntensity;
    }

    // Camera dolly + gentle mouse parallax tilt when in orbit
    const parallaxFactor = Math.max(0, 1 - p / 0.35);
    const px = mouseRef.current.x * 0.16 * parallaxFactor;
    const py = mouseRef.current.y * 0.1 * parallaxFactor;

    camera.position.set(px, z.cameraY + py, z.cameraZ);
    camera.rotation.set(z.cameraPitch - py * 0.03, px * 0.03, 0);
  });

  return (
    <>
      <Starfield reduced={reduced} milkyWayMap={milkyWayMap} />
      <group ref={globeGroup}>
        {/* 23.4° axial tilt */}
        <group rotation={[0, 0, EARTH_TILT_RAD]}>
          <mesh>
            <sphereGeometry args={[1, isMobile ? 72 : 128, isMobile ? 48 : 96]} />
            <shaderMaterial
              ref={earthMatRef}
              vertexShader={EARTH_VERTEX_SHADER}
              fragmentShader={EARTH_FRAGMENT_SHADER}
              uniforms={earthUniforms}
            />
          </mesh>

          <mesh ref={cloudMesh} scale={1.008}>
            <sphereGeometry args={[1, isMobile ? 64 : 96, isMobile ? 48 : 64]} />
            {/* Lambert: diffuse only, so the clouds don't show a white specular glare */}
            <meshLambertMaterial
              map={cloudsMap}
              transparent
              opacity={0.46}
              depthWrite={false}
            />
          </mesh>
        </group>

        {/* Fresnel atmosphere rim */}
        <mesh scale={1.045}>
          <sphereGeometry args={[1, 64, 48]} />
          <shaderMaterial
            ref={atmoMatRef}
            vertexShader={ATMO_VERTEX_SHADER}
            fragmentShader={ATMO_FRAGMENT_SHADER}
            uniforms={atmoUniforms}
            side={BackSide}
            transparent
            blending={AdditiveBlending}
            depthWrite={false}
          />
        </mesh>
      </group>
    </>
  );
}

interface EarthSceneProps {
  progressRef: MutableRefObject<number>;
  reduced: boolean;
  isMobile: boolean;
  inView: boolean;
}

export default function EarthScene({
  progressRef,
  reduced,
  isMobile,
  inView,
}: EarthSceneProps) {
  const mouseRef = useRef({ x: 0, y: 0 });
  const [webglOk, setWebglOk] = useState(true);

  useEffect(() => {
    try {
      const canvas = document.createElement("canvas");
      const gl = canvas.getContext("webgl2") || canvas.getContext("webgl");
      if (!gl) setWebglOk(false);
    } catch {
      setWebglOk(false);
    }
  }, []);

  useEffect(() => {
    if (reduced || isMobile) return;
    const onMove = (e: MouseEvent) => {
      mouseRef.current.x = (e.clientX / window.innerWidth - 0.5) * 2;
      mouseRef.current.y = -(e.clientY / window.innerHeight - 0.5) * 2;
    };
    window.addEventListener("mousemove", onMove, { passive: true });
    return () => window.removeEventListener("mousemove", onMove);
  }, [reduced, isMobile]);

  if (!webglOk || reduced) {
    return (
      <div className="relative flex h-full w-full items-center justify-center overflow-hidden bg-[#060606]">
        <img
          src={
            reduced
              ? "/textures/earth/bengaluru-sentinel2-1k.webp"
              : "/textures/earth/earth-day-1k.webp"
          }
          alt="Earth and Bengaluru satellite view"
          className={`h-[68vmin] w-[68vmin] rounded-full object-cover opacity-85 transition-transform duration-1000 ease-[cubic-bezier(0.16,1,0.3,1)] ${
            reduced ? "scale-105" : "scale-100"
          }`}
        />
      </div>
    );
  }

  return (
    <Canvas
      className="h-full w-full"
      camera={{ position: [0, 0, isMobile ? 5.15 : 4.55], fov: 36, near: 0.01, far: 120 }}
      dpr={[1, 2]}
      frameloop={inView ? "always" : "never"}
      gl={{ antialias: true, alpha: false, powerPreference: "high-performance" }}
      onCreated={({ gl }) => {
        gl.setClearColor("#060606", 1);
      }}
    >
      <ambientLight intensity={0.18} />
      <directionalLight position={[-3.5, 2.5, 4.5]} intensity={1.9} />
      <Suspense fallback={null}>
        <EarthRig
          progressRef={progressRef}
          mouseRef={mouseRef}
          reduced={reduced}
          isMobile={isMobile}
        />
      </Suspense>
    </Canvas>
  );
}
