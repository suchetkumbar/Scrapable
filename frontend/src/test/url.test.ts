import { describe, expect, it } from "vitest";

import { normaliseUrl } from "@/lib/url";

describe("normaliseUrl", () => {
  it.each([
    ["example.com/docs", "https://example.com/docs"],
    ["  http://example.com ", "http://example.com/"],
    ["HTTPS://Example.com/A?b=1", "https://example.com/A?b=1"],
  ])("normalises %s", (input, expected) => {
    expect(normaliseUrl(input)).toBe(expected);
  });

  it.each(["", "not a url", "localhost", "https://", "ftp//x"])("rejects %j", (input) => {
    expect(normaliseUrl(input)).toBeNull();
  });
});
