import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { api, type Answer } from "../api";
import { LanguageProvider } from "../i18n";
import AskPage from "./Ask";

const reply: Answer = {
  answer: "Water at the base of the plant, not on the leaves. [1]\nKeep the leaves dry in the evening. [2]",
  citations: [
    { n: 1, title: "Tomato crop care", section: "Irrigation", source: "NIPHM IPM package", url: "https://example.org/1" },
    { n: 2, title: "Tomato early blight", section: "Prevention", source: "TNAU Agritech", url: "https://example.org/2" },
  ],
  refused: false, written_by: "test", tried: [],
};

beforeEach(() => {
  localStorage.setItem("lang", "en");
  // Newer browsers return a Promise here; the page must not treat it as an effect cleanup.
  Element.prototype.scrollIntoView = vi.fn(() => Promise.resolve()) as unknown as typeof Element.prototype.scrollIntoView;
  vi.spyOn(api, "ask").mockResolvedValue(reply);
});
afterEach(() => vi.restoreAllMocks());

function ask(question: string) {
  const box = screen.getByRole("textbox");
  fireEvent.change(box, { target: { value: question } });
  fireEvent.keyDown(box, { key: "Enter" });
}

test("answers show citations, and a second question does not crash the page", async () => {
  render(<MemoryRouter><LanguageProvider><AskPage /></LanguageProvider></MemoryRouter>);
  ask("How should I water tomatoes?");
  expect(await screen.findByText("NIPHM IPM package")).toBeInTheDocument();
  ask("When should I water?");
  await waitFor(() => expect(screen.getAllByText("NIPHM IPM package")).toHaveLength(2));
  expect(screen.getAllByText("Irrigation", { exact: false })).toHaveLength(2);
  expect(api.ask).toHaveBeenCalledWith("When should I water?", "en", null);
});
