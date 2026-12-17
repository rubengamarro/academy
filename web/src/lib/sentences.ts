// Corta el texto que va llegando en frases completas para poder leerlas en voz alta
// sin esperar a que el modelo termine toda la respuesta.

// Una frase termina en . ! ? … (o varios) seguidos de espacio o comillas de cierre.
const SENTENCE_END = /[.!?…]+["'”’)]*\s+/g;
// Frases muy cortas ("Oh." "Sí.") suenan mejor unidas a la siguiente.
const MIN_LENGTH = 12;

/** Devuelve las frases completas de `text` y lo que queda pendiente (aún incompleto). */
export function takeSentences(text: string): { sentences: string[]; rest: string } {
  const sentences: string[] = [];
  let start = 0;
  for (const match of text.matchAll(SENTENCE_END)) {
    const end = (match.index ?? 0) + match[0].length;
    const sentence = text.slice(start, end).trim();
    if (sentence.length < MIN_LENGTH) continue; // la juntamos con la siguiente
    sentences.push(sentence);
    start = end;
  }
  return { sentences, rest: text.slice(start) };
}
