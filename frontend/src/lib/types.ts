// Mirrors backend/app/schemas.py and backend/app/models.py. Keep in sync by hand for now.

export type DeliveryType = 'institutional' | 'home';
export type VisitStatus = 'draft' | 'saved';
export type FieldStatus = 'confirmed' | 'flagged' | 'missing' | 'edited';

export interface ExtractedField {
  value: string | null;
  quote: string | null;
}

export interface VerifiedField extends ExtractedField {
  verified: boolean;
}

export interface Gap {
  field_key: string;
  reason: string;
}

export interface Block {
  label: string;
  field_keys: string[];
  lines: string[];
}

export interface Household {
  id: number;
  mother_name: string;
  baby_name: string;
  village: string;
  delivery_type: DeliveryType;
  birth_date: string; // ISO date, YYYY-MM-DD
}
