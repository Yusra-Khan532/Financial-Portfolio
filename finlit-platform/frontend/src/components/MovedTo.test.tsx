// @vitest-environment jsdom
// Task #665 part 5: /dcf moved to /dcf-calculator for good. In the app the old address opens the new one with its query and hash kept.
import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { describe, expect, it } from "vitest";
import { MovedTo } from "./MovedTo";

function Where() {
  const l = useLocation();
  return <p>{`${l.pathname}${l.search}${l.hash}`}</p>;
}

describe("MovedTo", () => {
  it.each([["/dcf", "/dcf-calculator"], ["/dcf?sym=TCS&load=1", "/dcf-calculator?sym=TCS&load=1"], ["/dcf?tv=exit#sensitivity", "/dcf-calculator?tv=exit#sensitivity"]])(
    "%s opens %s", (from, to) => {
      render(<MemoryRouter initialEntries={[from]}><Routes><Route path="/dcf" element={<MovedTo to="/dcf-calculator" />} /><Route path="/dcf-calculator" element={<Where />} /></Routes></MemoryRouter>);
      expect(screen.getByText(to)).toBeTruthy();
    });
});
