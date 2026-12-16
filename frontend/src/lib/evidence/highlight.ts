export interface TextRange {
  start: number;
  end: number;
}

interface NormalizedText {
  value: string;
  ranges: TextRange[];
}

function normalizeWithRanges(value: string): NormalizedText {
  const characters: string[] = [];
  const ranges: TextRange[] = [];
  let sourceOffset = 0;

  for (const sourceCharacter of value) {
    const sourceStart = sourceOffset;
    sourceOffset += sourceCharacter.length;
    const normalized = sourceCharacter.normalize("NFKC").toLowerCase();

    for (const character of normalized) {
      if (/\s/u.test(character)) {
        if (characters.length > 0 && characters[characters.length - 1] !== " ") {
          characters.push(" ");
          ranges.push({ start: sourceStart, end: sourceOffset });
        } else if (characters.length > 0) {
          ranges[ranges.length - 1].end = sourceOffset;
        }
        continue;
      }

      characters.push(character);
      for (let index = 0; index < character.length; index += 1) {
        ranges.push({ start: sourceStart, end: sourceOffset });
      }
    }
  }

  if (characters[characters.length - 1] === " ") {
    characters.pop();
    ranges.pop();
  }

  return { value: characters.join(""), ranges };
}

export function findExcerptRanges(source: string, excerpt: string): TextRange[] {
  if (!excerpt.trim()) return [];

  const normalizedSource = normalizeWithRanges(source);
  const normalizedExcerpt = normalizeWithRanges(excerpt).value;
  if (!normalizedExcerpt) return [];

  const matches: TextRange[] = [];
  let offset = 0;
  while (offset <= normalizedSource.value.length - normalizedExcerpt.length) {
    const matchStart = normalizedSource.value.indexOf(normalizedExcerpt, offset);
    if (matchStart < 0) break;

    const firstRange = normalizedSource.ranges[matchStart];
    const lastRange =
      normalizedSource.ranges[matchStart + normalizedExcerpt.length - 1];
    if (firstRange && lastRange) {
      matches.push({ start: firstRange.start, end: lastRange.end });
    }
    offset = matchStart + normalizedExcerpt.length;
  }
  return matches;
}
