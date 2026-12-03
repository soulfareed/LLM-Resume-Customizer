export type DiffKind = "same" | "added" | "removed";

export interface DiffToken {
  value: string;
  kind: DiffKind;
}

export interface BulletPair {
  original?: string;
  tailored?: string;
}

const TOKEN_PATTERN = /\s+|[^\s]+/g;
const MAX_DIFF_CELLS = 160_000;

function tokenize(text: string): string[] {
  return text.match(TOKEN_PATTERN) ?? [];
}

function mergeTokens(tokens: DiffToken[]): DiffToken[] {
  return tokens.reduce<DiffToken[]>((merged, token) => {
    const previous = merged[merged.length - 1];
    if (previous && previous.kind === token.kind) {
      previous.value += token.value;
    } else {
      merged.push({ ...token });
    }
    return merged;
  }, []);
}

/**
 * Word-level LCS diff. Small custom implementation so the bundle stays lean.
 * Falls back to a simple remove/add block for unusually large inputs.
 */
export function diffWords(original: string, updated: string): DiffToken[] {
  const a = tokenize(original);
  const b = tokenize(updated);

  if (a.length * b.length > MAX_DIFF_CELLS) {
    return mergeTokens([
      ...a.map((value) => ({ value, kind: "removed" as const })),
      ...b.map((value) => ({ value, kind: "added" as const })),
    ]);
  }

  const table: Uint16Array[] = Array.from(
    { length: a.length + 1 },
    () => new Uint16Array(b.length + 1),
  );

  for (let i = a.length - 1; i >= 0; i -= 1) {
    for (let j = b.length - 1; j >= 0; j -= 1) {
      table[i][j] =
        a[i] === b[j]
          ? table[i + 1][j + 1] + 1
          : Math.max(table[i + 1][j], table[i][j + 1]);
    }
  }

  const output: DiffToken[] = [];
  let i = 0;
  let j = 0;

  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) {
      output.push({ value: a[i], kind: "same" });
      i += 1;
      j += 1;
    } else if (table[i + 1][j] >= table[i][j + 1]) {
      output.push({ value: a[i], kind: "removed" });
      i += 1;
    } else {
      output.push({ value: b[j], kind: "added" });
      j += 1;
    }
  }

  while (i < a.length) output.push({ value: a[i++], kind: "removed" });
  while (j < b.length) output.push({ value: b[j++], kind: "added" });

  return mergeTokens(output);
}

function significantWords(text: string): Set<string> {
  return new Set(
    text
      .toLowerCase()
      .match(/[a-z0-9+#.]+/g)
      ?.filter((word) => word.length > 2) ?? [],
  );
}

function similarity(a: string, b: string): number {
  const left = significantWords(a);
  const right = significantWords(b);
  if (left.size === 0 || right.size === 0) return 0;

  let intersection = 0;
  left.forEach((word) => {
    if (right.has(word)) intersection += 1;
  });
  return intersection / new Set([...left, ...right]).size;
}

/**
 * Greedily pair tailored bullets with their most similar original bullet, so
 * reordered bullets still produce a meaningful diff.
 */
export function pairBullets(original: string[], tailored: string[]): BulletPair[] {
  const used = new Set<number>();
  const pairs: BulletPair[] = tailored.map((tailoredText) => {
    let bestIndex = -1;
    let bestScore = 0;

    original.forEach((originalText, index) => {
      if (used.has(index)) return;
      const score = similarity(originalText, tailoredText);
      if (score > bestScore) {
        bestScore = score;
        bestIndex = index;
      }
    });

    if (bestIndex >= 0 && bestScore >= 0.2) {
      used.add(bestIndex);
      return { original: original[bestIndex], tailored: tailoredText };
    }
    return { tailored: tailoredText };
  });

  original.forEach((originalText, index) => {
    if (!used.has(index)) pairs.push({ original: originalText });
  });

  return pairs;
}
