// LayerPanel: each layer states its source, and the facilities reference layer is kept apart from
// the operational stations.
import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import LayerPanel, { LAYERS } from "./LayerPanel.jsx";

const OFF = {
  units: true, incidents: true, stations: true, routes: true, congestion: true,
  signals: false, hotspots: false, facility_hospital: false, facility_police: false, facility_fire: false,
  construction: false,
};

describe("LayerPanel", () => {
  it("lists one toggle per facility category under Reference, with its OpenStreetMap source", () => {
    render(<LayerPanel layers={OFF} setLayers={vi.fn()} counts={{}} />);
    expect(screen.getByText("Reference")).toBeInTheDocument();
    expect(screen.getByText(/Not operational stations and not dispatch bases/)).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Hospitals/ })).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Police stations/ })).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Fire stations/ })).toBeInTheDocument();
    expect(screen.getAllByText(/OpenStreetMap amenity=/)).toHaveLength(3);
  });

  it("keeps the operational stations layer separate from the facilities layers", () => {
    const stations = LAYERS.find((l) => l.id === "stations");
    expect(stations.note).toMatch(/illustrative/);
    expect(LAYERS.filter((l) => l.id.startsWith("facility_")).map((l) => l.id)).toEqual([
      "facility_hospital", "facility_police", "facility_fire",
    ]);
  });

  it("shows each facility layer as OFF by default with its own count", () => {
    render(<LayerPanel layers={OFF} setLayers={vi.fn()}
      counts={{ facility_hospital: 1119, facility_police: 142, facility_fire: 22 }} />);
    expect(screen.getByRole("checkbox", { name: /Hospitals/ })).not.toBeChecked();
    expect(screen.getByText("1119")).toBeInTheDocument();
    expect(screen.getByText("142")).toBeInTheDocument();
    expect(screen.getByText("22")).toBeInTheDocument();
  });
});
