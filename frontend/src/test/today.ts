/* Invented Today page replies for screen tests. */
import type { TodayCard, TodayView } from '../lib/types';

export const todayCard = (id: number, over: Partial<TodayCard> = {}): TodayCard => ({
  household_id: id, mother_name: `महिला ${id}`, baby_name: '', baby_sex: 'girl', village: 'V', twin_order: null,
  age_days: 3, visit_day: 3, due_date: '2026-11-29', days_late: 0, visit_id: null, ...over,
});

export const todayView = (over: Partial<TodayView> = {}): TodayView => ({
  date: '2026-11-29', overdue: [], due_today: [], done_today: [], coming: [], ...over,
});
