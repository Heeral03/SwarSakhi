import { Check } from 'lucide-react';
import { t } from '../lib/i18n';

const STEPS = ['steps.speak', 'steps.check', 'steps.save'] as const;

/** Where she is in a visit: speak, check, save. */
export default function StepBar({ at }: { at: 1 | 2 | 3 }) {
  return (
    <ol aria-label={t('steps.label')} className="mb-3 grid grid-cols-3 gap-2">
      {STEPS.map((key, index) => {
        const done = index + 1 < at;
        const now = index + 1 === at;
        return (
          <li
            key={key}
            aria-current={now ? 'step' : undefined}
            className={`flex min-w-0 flex-col items-center border-t-[6px] pt-1 text-center text-[15px] leading-normal ${
              now || done ? 'border-primary text-primary' : 'border-soft text-muted'
            } ${now ? 'font-bold' : ''}`}
          >
            <span className="flex items-center gap-1">
              {done ? <Check aria-hidden="true" size={14} /> : `${index + 1}.`} {t(key)}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
