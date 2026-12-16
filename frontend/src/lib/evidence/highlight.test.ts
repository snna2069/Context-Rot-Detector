import { describe, expect, it } from "vitest";

import { findExcerptRanges } from "@/lib/evidence/highlight";

describe("findExcerptRanges", () => {
  it("finds the exact excerpt and returns source offsets", () => {
    expect(findExcerptRanges("prefix quoted span suffix", "quoted span")).toEqual([
      { start: 7, end: 18 },
    ]);
  });

  it("matches normalized whitespace, compatibility characters, and case", () => {
    expect(
      findExcerptRanges("Ａ  Deployment\tREADY", "deployment ready"),
    ).toEqual([{ start: 3, end: 19 }]);
  });

  it("keeps offsets correct when the source contains non-BMP characters", () => {
    expect(findExcerptRanges("😀 quoted", "quoted")).toEqual([
      { start: 3, end: 9 },
    ]);
  });

  it("returns each non-overlapping occurrence", () => {
    expect(findExcerptRanges("same / same", "same")).toEqual([
      { start: 0, end: 4 },
      { start: 7, end: 11 },
    ]);
  });

  it("does not claim a match when the excerpt is absent", () => {
    expect(findExcerptRanges("stored source", "not present")).toEqual([]);
    expect(findExcerptRanges("stored source", "  ")).toEqual([]);
  });
});
