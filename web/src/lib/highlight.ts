// Convierte un texto + posiciones de errores en trozos para pintar subrayados.

export type Span = { start: number; end: number; correction: string };
export type Segment = { text: string; error: number | null };

/** Valid errors sorted by position, skipping ones not found (-1) or overlapping. */
export function usableErrors<T extends Span>(text: string, errors: T[]): { error: T; index: number }[] {
  const sorted = errors
    .map((error, index) => ({ error, index }))
    .filter(({ error }) => error.start >= 0 && error.end > error.start && error.end <= text.length)
    .sort((a, b) => a.error.start - b.error.start);
  const result: { error: T; index: number }[] = [];
  let lastEnd = -1;
  for (const item of sorted) {
    if (item.error.start >= lastEnd) {
      result.push(item);
      lastEnd = item.error.end;
    }
  }
  return result;
}

/** Split the text into plain pieces and pieces that are a mistake (with the error's index). */
export function buildSegments(text: string, errors: Span[]): Segment[] {
  const segments: Segment[] = [];
  let cursor = 0;
  for (const { error, index } of usableErrors(text, errors)) {
    if (error.start > cursor) segments.push({ text: text.slice(cursor, error.start), error: null });
    segments.push({ text: text.slice(error.start, error.end), error: index });
    cursor = error.end;
  }
  if (cursor < text.length) segments.push({ text: text.slice(cursor), error: null });
  return segments;
}

/** The text with every (locatable) mistake replaced by its correction. */
export function applyCorrections(text: string, errors: Span[]): string {
  let result = text;
  // De atrás hacia delante: así las posiciones de los errores anteriores no se mueven.
  for (const { error } of usableErrors(text, errors).reverse()) {
    result = result.slice(0, error.start) + error.correction + result.slice(error.end);
  }
  return result;
}

export function countWords(text: string): number {
  return text.trim() ? text.trim().split(/\s+/).length : 0;
}
