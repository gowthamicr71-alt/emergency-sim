// DetailPanel: a selected reference facility shows its own source and states that it is not a station.
import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import DetailPanel from "./DetailPanel.jsx";

const FEATURE = {
  type: "Feature",
  geometry: { type: "Point", coordinates: [77.6, 12.95] },
  properties: {
    category: "hospital", name: "Example Hospital", osm_tag: "amenity=hospital",
    osm_id: "node/123", data_source: "OpenStreetMap (Overpass via osmnx)",
  },
};

describe("DetailPanel facility selection", () => {
  it("shows name, category, source and the reference-only role", () => {
    render(<DetailPanel selection={{ kind: "facility", id: "node/123", feature: FEATURE }}
      snap={{ incidents: [], units: [], stations: [] }} onClear={vi.fn()} />);
    expect(screen.getByRole("heading", { name: "Example Hospital" })).toBeInTheDocument();
    expect(screen.getByText("Hospital")).toBeInTheDocument();
    expect(screen.getByText(/OpenStreetMap \(Overpass via osmnx\) · amenity=hospital · node\/123/)).toBeInTheDocument();
    expect(screen.getByText(/not an operational station and not a dispatch base/)).toBeInTheDocument();
  });

  it("says the address is missing from the extract rather than inventing one", () => {
    render(<DetailPanel selection={{ kind: "facility", id: "node/123", feature: FEATURE }}
      snap={{ incidents: [], units: [], stations: [] }} onClear={vi.fn()} />);
    expect(screen.getByText(/Not in this project.s OpenStreetMap extract/)).toBeInTheDocument();
  });

  it("labels an unnamed facility honestly", () => {
    const unnamed = { ...FEATURE, properties: { ...FEATURE.properties, name: null } };
    render(<DetailPanel selection={{ kind: "facility", id: "node/123", feature: unnamed }}
      snap={{ incidents: [], units: [], stations: [] }} onClear={vi.fn()} />);
    expect(screen.getByRole("heading", { name: "Unnamed facility" })).toBeInTheDocument();
  });
});
