import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import GlowInput from "@/components/GlowInput";

function submit(value: string) {
  const onSubmit = vi.fn();
  const onInvalid = vi.fn();
  render(<GlowInput onSubmit={onSubmit} onInvalid={onInvalid} />);
  fireEvent.change(screen.getByLabelText(/url to scrape/i), { target: { value } });
  fireEvent.submit(screen.getByLabelText(/url to scrape/i).closest("form")!);
  return { onSubmit, onInvalid };
}

describe("GlowInput", () => {
  it("adds https:// to bare domains", () => {
    expect(submit("example.com/docs").onSubmit).toHaveBeenCalledWith("https://example.com/docs");
  });

  it("keeps explicit http URLs", () => {
    expect(submit("http://example.com").onSubmit).toHaveBeenCalledWith("http://example.com/");
  });

  it("rejects values that are not URLs", () => {
    const { onSubmit, onInvalid } = submit("not a url");
    expect(onSubmit).not.toHaveBeenCalled();
    expect(onInvalid).toHaveBeenCalledWith("not a url");
  });
});
