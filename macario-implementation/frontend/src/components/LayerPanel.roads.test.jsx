// Road network layer: listed in the Layers panel with an accessible label, off by default, and toggles.
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import LayerPanel, { LAYERS } from "./LayerPanel.jsx";

const DEFAULTS = {
  units: true, incidents: true, stations: true, routes: true, congestion: true,
  signals: false, roads: false, hotspots: false, facility_hospital: false, facility_police: false, facility_fire: false,
  construction: false,
};

describe("Road network layer", () => {
  it("is defined as a layer", () => {
    expect(LAYERS.some((l) => l.id === "roads" && l.label === "Road network")).toBe(true);
  });

  it("is off by default and turning it on sets roads: true", () => {
    const setLayers = vi.fn();
    render(<LayerPanel layers={DEFAULTS} setLayers={setLayers} counts={{}} />);
    const box = screen.getByRole("checkbox", { name: /Road network/ });
    expect(box.checked).toBe(false);
    fireEvent.click(box);
    expect(setLayers).toHaveBeenCalledWith({ ...DEFAULTS, roads: true });
  });
});
