import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { INK, SERIES, WASTE_COLORS, applyTheme, fmt } from "../charts/palette";
import FillBar from "../components/FillBar";
import StatCard from "../components/StatCard";
import StatusBadge from "../components/StatusBadge";

describe("formatting", () => {
  it("formats weights", () => {
    expect(fmt.kg(950)).toBe("950 kg");
    expect(fmt.kg(7109.4)).toBe("7.1 t");
  });
});

describe("theme palette", () => {
  it("switches chart colours in place and keeps entity colours in step", () => {
    applyTheme("light");
    expect(INK.surface).toBe("#ffffff");
    expect(WASTE_COLORS.general).toBe(SERIES[0]);
    applyTheme("dark");
    expect(INK.surface).toBe("#1c1c1c");
    expect(WASTE_COLORS.general).toBe(SERIES[0]);
  });
});

describe("components", () => {
  it("StatCard shows value and a good/bad change chip", () => {
    render(<StatCard label="Critical bins" value={16} delta={{ value: -12.5, good: true }} />);
    expect(screen.getByText("Critical bins")).toBeInTheDocument();
    expect(screen.getByText("16")).toBeInTheDocument();
    expect(screen.getByText("12.5%").closest(".delta-chip")).toHaveClass("good");
  });

  it("StatusBadge never relies on colour alone", () => {
    render(<StatusBadge status="critical" />);
    expect(screen.getByText("Critical")).toBeInTheDocument();
  });

  it("FillBar clamps and labels the value", () => {
    render(<FillBar value={130} />);
    expect(screen.getByText("100%")).toBeInTheDocument();
  });
});
