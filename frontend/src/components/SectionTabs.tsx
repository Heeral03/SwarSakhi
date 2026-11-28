interface SectionTabsProps<T extends string> {
  label: string;
  sections: { id: T; title: string }[];
  current: T;
  onPick: (id: T) => void;
}

/** The parts of one profile, as a segmented row. The current one is filled and bold. */
export default function SectionTabs<T extends string>({ label, sections, current, onPick }: SectionTabsProps<T>) {
  return (
    <div role="group" aria-label={label} className="mt-3 grid grid-cols-3 gap-2 rounded-card bg-soft p-1.5">
      {sections.map((section) => (
        <button
          key={section.id}
          type="button"
          aria-pressed={section.id === current}
          onClick={() => onPick(section.id)}
          className={`min-h-tap break-words rounded-xl px-1 py-1 text-small ${
            section.id === current ? 'bg-surface font-bold text-primary shadow-card' : 'text-primary'
          }`}
        >
          {section.title}
        </button>
      ))}
    </div>
  );
}
