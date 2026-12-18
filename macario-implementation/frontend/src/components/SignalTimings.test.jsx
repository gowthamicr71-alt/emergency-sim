// Component tests for SignalTimings. The API is mocked, so these check rendering only.
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";

vi.mock("../api.js", () => ({ api: { signalTimings: vi.fn() } }));
import { api } from "../api.js";
import SignalTimings from "./SignalTimings.jsx";

const OK_PAYLOAD = {
  status: "ok",
  stored_vs_recomputed_mismatches: 0,
  documents: [
    {
      file: "Example Junction.pdf",
      page: 1,
      junction_name: "Example Junction",
      extraction_confidence: "medium",
      timings: [
        {
          time_from: "07:00", time_to: "08:00", green_s: [15, 15, 35], exclusive_pedestrian_s: 10,
          cycle_s: 75, sum_check: "ok", sum_check_recomputed: "ok",
        },
        {
          time_from: "08:00", time_to: "10:00", green_s: [25, 15, 65], exclusive_pedestrian_s: 10,
          cycle_s: 100, sum_check: "ok", sum_check_recomputed: "mismatch",
        },
      ],
    },
  ],
};

describe("SignalTimings", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it("shows a loading state before the API answers", () => {
    api.signalTimings.mockReturnValue(new Promise(() => {}));
    render(<SignalTimings />);
    expect(screen.getByRole("status")).toHaveTextContent("Loading");
  });

  it("states the single-reviewer and placement caveats and renders each junction table", async () => {
    api.signalTimings.mockResolvedValue(OK_PAYLOAD);
    render(<SignalTimings />);
    await waitFor(() => expect(screen.getByText("Example Junction")).toBeInTheDocument());
    expect(screen.getByText(/single-reviewer visual transcription/i)).toBeInTheDocument();
    expect(screen.getByText(/Only junctions whose geocode was confirmed against the PDF.s own junction, road and police-station/i)).toBeInTheDocument();
    expect(screen.getByText(/Current or next phase: not shown/i)).toBeInTheDocument();
    expect(screen.getByText(/all stored flags agree/i)).toBeInTheDocument();
    expect(screen.getByRole("table")).toBeInTheDocument();
  });

  it("shows location, geographic match confidence and source for each junction, and filters", async () => {
    const doc = (name, location, coordinates) => ({
      file: `${name}.pdf`, page: 1, junction_name: name, extraction_confidence: "medium",
      police_area: "Test PS", control_mode: "FIXED", location, coordinates,
      timings: [{ time_from: "07:00", time_to: "08:00", day_type: "sunday", green_s: [10, 50],
        exclusive_pedestrian_s: 10, cycle_s: 70, sum_check: "ok", sum_check_recomputed: "ok" },
      { time_from: "11:30", time_to: "16:00", day_type: "unspecified", mode: "blinking", green_s: null,
        exclusive_pedestrian_s: null, cycle_s: null, sum_check: "not_applicable", sum_check_recomputed: "not_applicable" }],
    });
    api.signalTimings.mockResolvedValue({ status: "ok", stored_vs_recomputed_mismatches: 0, on_map: 1, documents: [
      doc("Placed Junction", { status: "accepted", lat: 12.97, lon: 77.6, confidence: "high (name match)" }, { lat: 12.97, lon: 77.6 }),
      doc("Lost Junction", { status: "unresolved", lat: null, lon: null, detail: "no candidate" }, null),
    ] });
    render(<SignalTimings />);
    expect(await screen.findByText("Placed Junction")).toBeInTheDocument();
    expect(screen.getByText("12.97000, 77.60000")).toBeInTheDocument();
    expect(screen.getByText("high (name match)")).toBeInTheDocument();
    expect(screen.getByText(/Unresolved — not placed on the map/)).toBeInTheDocument();
    expect(screen.getByText("no candidate")).toBeInTheDocument();
    expect(screen.getByText("Placed Junction.pdf · page 1")).toBeInTheDocument();
    expect(screen.getAllByText("Blinking mode (no cycle)").length).toBe(2);
    expect(screen.getAllByText("Sunday").length).toBe(2);
    fireEvent.change(screen.getByLabelText("Location"), { target: { value: "placed" } });
    expect(screen.queryByText("Lost Junction")).not.toBeInTheDocument();
    expect(screen.getByText("1 of 2 shown")).toBeInTheDocument();
  });

  it("marks a row whose recomputed sum check differs from the stored flag", async () => {
    api.signalTimings.mockResolvedValue(OK_PAYLOAD);
    render(<SignalTimings />);
    await waitFor(() => expect(screen.getByRole("table")).toBeInTheDocument());
    expect(screen.getAllByText(/stored flag differs/).length).toBeGreaterThan(0);
    expect(screen.getAllByText("ok").length).toBeGreaterThan(0);
  });

  it("renders two junctions from one PDF without a duplicate-key warning", async () => {
    const errors = vi.spyOn(console, "error").mockImplementation(() => {});
    const shared = (name) => ({
      file: "Shared.pdf", page: 1, junction_name: name, extraction_confidence: "medium",
      timings: [{ time_from: "07:00", time_to: "08:00", green_s: [10, 50], exclusive_pedestrian_s: 10,
        cycle_s: 70, sum_check: "ok", sum_check_recomputed: "ok" }],
    });
    api.signalTimings.mockResolvedValue({ status: "ok", stored_vs_recomputed_mismatches: 0,
      documents: [shared("First Junction"), shared("Second Junction")] });
    render(<SignalTimings />);
    expect(await screen.findByText("First Junction")).toBeInTheDocument();
    expect(screen.getByText("Second Junction")).toBeInTheDocument();
    const keyWarnings = errors.mock.calls.filter((c) => String(c[0]).includes("same key"));
    expect(keyWarnings).toHaveLength(0);
    errors.mockRestore();
  });

  it("reports an API failure in an alert instead of a blank panel", async () => {
    api.signalTimings.mockRejectedValue(new Error("connection refused"));
    render(<SignalTimings />);
    expect(await screen.findByRole("alert")).toHaveTextContent("connection refused");
  });

  it("shows the server's reason when the timings file is not available", async () => {
    api.signalTimings.mockResolvedValue({ status: "missing", reason: "manual_transcriptions.json not found" });
    render(<SignalTimings />);
    expect(await screen.findByText("manual_transcriptions.json not found")).toBeInTheDocument();
  });
});
