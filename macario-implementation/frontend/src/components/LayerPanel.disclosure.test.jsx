// LayerPanel disclosure: collapsed on first load, and the summary is the accessible expand/collapse control.
import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import LayerPanel from "./LayerPanel.jsx";

const LAYERS = {
  units: true, incidents: true, stations: true, routes: true, congestion: true,
  signals: false, hotspots: false, facility_hospital: false, facility_police: false, facility_fire: false,
  construction: false,
};

describe("LayerPanel disclosure", () => {
  it("is collapsed by default and expands when its summary is activated", () => {
    render(<LayerPanel layers={LAYERS} setLayers={vi.fn()} counts={{}} />);
    const summary = screen.getByText("Layers");
    const details = summary.closest("details");
    expect(details.open).toBe(false);
    fireEvent.click(summary);
    expect(details.open).toBe(true);
    fireEvent.click(summary);
    expect(details.open).toBe(false);
  });
});
