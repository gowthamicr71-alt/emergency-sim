const menuButton = document.querySelector(".menu-toggle");
const navigation = document.querySelector("#primary-nav");
const motionButton = document.querySelector("#motion-toggle");

if (menuButton && navigation) {
  menuButton.addEventListener("click", () => {
    const open = menuButton.getAttribute("aria-expanded") !== "true";
    menuButton.setAttribute("aria-expanded", String(open));
    menuButton.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
    navigation.classList.toggle("is-open", open);
  });

  navigation.addEventListener("click", (event) => {
    if (event.target instanceof HTMLAnchorElement) {
      menuButton.setAttribute("aria-expanded", "false");
      menuButton.setAttribute("aria-label", "Open navigation");
      navigation.classList.remove("is-open");
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && navigation.classList.contains("is-open")) {
      menuButton.setAttribute("aria-expanded", "false");
      menuButton.setAttribute("aria-label", "Open navigation");
      navigation.classList.remove("is-open");
      menuButton.focus();
    }
  });
}

if (motionButton) {
  motionButton.addEventListener("click", () => {
    const paused = motionButton.getAttribute("aria-pressed") !== "true";
    motionButton.setAttribute("aria-pressed", String(paused));
    motionButton.setAttribute("aria-label", paused ? "Resume map animation" : "Pause map animation");
    motionButton.textContent = paused ? "▶" : "Ⅱ";
    document.body.classList.toggle("motion-paused", paused);
  });
}

// The map clock and route are deliberately illustrative; live system data is shown in the simulator.
const clock = document.querySelector("#sim-clock");
const elapsed = document.querySelector("#elapsed-time");
const vehicle = document.querySelector("#vehicle-pin");
const routePoints = [
  [122, 128], [136, 206], [273, 279], [412, 233], [501, 243], [539, 171], [580, 73],
];
let tick = 0;
function formatTime(total) {
  const h = Math.floor(total / 3600) % 24;
  const m = Math.floor((total % 3600) / 60);
  const s = total % 60;
  return [h, m, s].map((part) => String(part).padStart(2, "0")).join(":");
}
function animateMap() {
  if (!document.body.classList.contains("motion-paused")) {
    tick += 1;
    if (clock) {
      const start = 9 * 3600 + 42 * 60 + 16;
      clock.textContent = formatTime(start + tick);
    }
    if (elapsed) elapsed.textContent = formatTime(8 * 60 + 24 + tick);
    if (vehicle) {
      const segment = Math.floor(tick / 3) % (routePoints.length - 1);
      const progress = (tick % 3) / 3;
      const [x1, y1] = routePoints[segment];
      const [x2, y2] = routePoints[segment + 1];
      const x = x1 + (x2 - x1) * progress;
      const y = y1 + (y2 - y1) * progress;
      vehicle.setAttribute("transform", `translate(${x.toFixed(1)} ${y.toFixed(1)})`);
    }
  }
  window.setTimeout(animateMap, 1000);
}

if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
  animateMap();
}
