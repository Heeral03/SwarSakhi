/** The first letter of a name, with its vowel sign ("सु", not "स"). */
function initial(name: string): string {
  const text = name.trim();
  if (typeof Intl.Segmenter !== 'function') return text.slice(0, 1);
  return new Intl.Segmenter('hi').segment(text)[Symbol.iterator]().next().value?.segment ?? '';
}

/** Decoration that helps her find a woman in a list. The name is always written beside it. */
export default function Avatar({ name, large = false }: { name: string; large?: boolean }) {
  return (
    <span
      aria-hidden="true"
      className={`flex shrink-0 items-center justify-center rounded-full bg-soft font-bold text-primary ${
        large ? 'h-16 w-16 text-heading-md' : 'h-12 w-12 text-base'
      }`}
    >
      {initial(name)}
    </span>
  );
}
