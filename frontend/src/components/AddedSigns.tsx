import { Plus, X } from 'lucide-react';
import { useState } from 'react';
import { t } from '../lib/i18n';
import { cleanSign, MAX_SIGN_CHARS, NO_SIGNS, unanswered, type CardInput, type Fix, type Signs } from '../lib/review';
import type { SignEvent } from '../lib/types';
import Button from './Button';

interface AddedSignsProps {
  input: CardInput;
  /** `fix` is sent when a sign was added or removed: it takes the yes/no answer back. */
  onChange: (signs: Signs, fix?: Fix) => void;
}

/**
 * Danger signs in her own words, typed or dictated. They are not checked against the recap
 * and no number is read from them. Nothing here asks the AI.
 */
export default function AddedSigns({ input, onChange }: AddedSignsProps) {
  const signs = input.signs ?? NO_SIGNS;
  const [tooLong, setTooLong] = useState(false);

  function change(action: SignEvent['action'], text: string, index: number, list: string[], box: string) {
    const event = { action, text, index, time: new Date().toISOString() };
    onChange({ list, events: [...signs.events, event], text: box }, unanswered(input));
  }

  function add() {
    const text = cleanSign(signs.text);
    if (!text) return;
    // Refused, never shortened: cut words could change what she said.
    if (text.length > MAX_SIGN_CHARS) setTooLong(true);
    else change('added', text, signs.list.length, [...signs.list, text], '');
  }

  const remove = (index: number) =>
    change('removed', signs.list[index], index, signs.list.filter((_, i) => i !== index), signs.text);

  return (
    <div className="mt-3 space-y-2">
      {signs.list.length > 0 && (
        <ul className="space-y-2">
          {signs.list.map((sign, index) => (
            <li
              key={`${index}-${sign}`}
              data-testid="added-sign"
              className="flex items-start justify-between gap-2 rounded-card border border-border bg-bg p-3"
            >
              <span className="min-w-0 break-words">
                {sign}
                <span className="block text-small text-muted">{t('sign.addedByYou')}</span>
              </span>
              <Button
                variant="secondary"
                className="!w-auto shrink-0"
                aria-label={`${t('sign.remove')}: ${sign}`}
                onClick={() => remove(index)}
              >
                <X aria-hidden="true" size={18} />
                {t('sign.remove')}
              </Button>
            </li>
          ))}
        </ul>
      )}
      <label htmlFor="add-danger-sign" className="block font-semibold">{t('sign.label')}</label>
      <div className="flex items-stretch gap-2">
        {/* No maxLength: it would silently cut off dictated words. */}
        <textarea
          id="add-danger-sign"
          rows={1}
          placeholder={t('recap.placeholder')}
          value={signs.text}
          onChange={(event) => {
            setTooLong(false);
            onChange({ ...signs, text: event.target.value });
          }}
          className="block min-w-0 flex-1 rounded-card border border-border bg-surface p-3 text-base placeholder:text-muted"
        />
        <Button variant="secondary" className="!w-auto shrink-0" disabled={!cleanSign(signs.text)} onClick={add}>
          <Plus aria-hidden="true" size={20} />
          {t('sign.add')}
        </Button>
      </div>
      {tooLong && (
        <p role="alert" className="text-attention-text">{t('sign.tooLong', { max: MAX_SIGN_CHARS })}</p>
      )}
    </div>
  );
}
