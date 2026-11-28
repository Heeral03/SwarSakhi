import Button from './Button';

interface ChoicesProps<T extends string> {
  options: { value: T; label: string }[];
  picked: T | null;
  onPick: (value: T) => void;
}

/** A row of big either-or buttons. Nothing is picked until she taps. */
export default function Choices<T extends string>({ options, picked, onPick }: ChoicesProps<T>) {
  return (
    <div className="mt-1 flex gap-2">
      {options.map((option) => (
        <Button
          key={option.value}
          variant={picked === option.value ? 'primary' : 'secondary'}
          aria-pressed={picked === option.value}
          className="min-h-[56px] min-w-0 !px-1"
          onClick={() => onPick(option.value)}
        >
          {option.label}
        </Button>
      ))}
    </div>
  );
}
