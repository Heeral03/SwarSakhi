export type FieldStatus = 'confirmed' | 'flagged' | 'missing';

const styles: Record<FieldStatus, string> = {
  // Blue is used for "confirmed". Orange is reserved for things that need attention.
  confirmed: 'bg-surface text-primary border-primary',
  flagged: 'bg-attention-bg text-attention-text border-attention',
  missing: 'bg-attention-bg text-attention-text border-attention',
};

const labels: Record<FieldStatus, string> = {
  confirmed: 'Confirmed',
  flagged: 'Flagged',
  missing: 'Missing',
};

interface StatusPillProps {
  status: FieldStatus;
}

/** Text-labelled status badge. Colour is never the only signal. */
export default function StatusPill({ status }: StatusPillProps) {
  return (
    <span className={`inline-block rounded-full border px-3 py-1 text-sm font-medium ${styles[status]}`}>
      {labels[status]}
    </span>
  );
}
