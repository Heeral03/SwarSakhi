import {
  Baby, Circle, Droplet, Eye, Heart, Hospital, Link2, MessageCircle, Milk, Scale, Thermometer,
  TriangleAlert, type LucideIcon,
} from 'lucide-react';
import { useCallback } from 'react';
import { api } from '../lib/api';
import { dictionaries, fieldLabel, t, type TranslationKey } from '../lib/i18n';
import type { FormField } from '../lib/types';
import { useLoad } from '../lib/useLoad';
import Collapsible from './Collapsible';

// Decoration only. Which fields exist, and their order, come from the rules through the API;
// a field with no icon or short word here still appears, with its full label.
const ICONS: Record<string, LucideIcon> = {
  baby_weight: Scale, baby_temperature: Thermometer, feeding: Milk, cord: Link2, eyes: Eye,
  activity: Baby, baby_danger_signs: TriangleAlert, mother_bleeding: Droplet,
  mother_temperature: Thermometer, mother_general: Heart, advice_given: MessageCircle,
  referral_noted: Hospital,
};

function shortWord(field: FormField): string {
  const key = `say.${field.id}`;
  return key in dictionaries.en ? t(key as TranslationKey) : fieldLabel(field);
}

/** A memory aid before dictating. It does not tick off or detect anything. */
export default function SayList({ visitDay }: { visitDay: number }) {
  const load = useCallback(() => api.form(visitDay), [visitDay]);
  const { data } = useLoad(load);
  if (!data) return null; // only a helper: the recap works without it

  return (
    <Collapsible title={t('recap.whatToSay')} className="mb-3 bg-surface">
      <ul className="grid grid-cols-2 gap-2 px-2 text-small">
        {data.map((field) => {
          const Icon = ICONS[field.id] ?? Circle;
          return (
            <li key={field.id} className="flex items-center gap-2">
              <Icon aria-hidden="true" size={20} className="shrink-0 text-primary" />
              <span className="min-w-0 break-words">{shortWord(field)}</span>
            </li>
          );
        })}
      </ul>
    </Collapsible>
  );
}
