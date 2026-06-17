const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

export async function apiFetch<T>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    credentials: "include",
    headers: {
      ...(options.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...options.headers,
    },
  });

  if (!res.ok) {
    let detail: unknown;
    try {
      detail = await res.json();
    } catch {
      detail = await res.text();
    }
    throw new ApiError(res.status, detail);
  }

  return res.json() as Promise<T>;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public detail: unknown
  ) {
    super(`API error ${status}`);
    this.name = "ApiError";
  }
}

export interface SfObject {
  name: string;
  label: string;
  labelPlural: string;
  custom: boolean;
}

export interface SfField {
  name: string;
  label: string;
  type: string;
  nillable: boolean;
  required: boolean;
  length?: number;
  picklistValues?: { value: string; label: string }[];
}

export interface ExtractionResult {
  attemptId: string;
  objectName: string;
  recordTypeId?: string;
  fields: SfField[];
  candidates: Record<string, unknown>;
  validation: Record<string, string[]>;
  confidence: Record<string, { needs_attention: boolean; found_in_source: boolean; passed_validation: boolean }>;
  duplicates: DuplicateMatch[];
  anomalies: AnomalyWarning[];
  preview: { type: string; content: string };
  canApprove: boolean;
}

export interface DuplicateMatch {
  recordId?: string;
  matchConfidence?: number;
  fields: Record<string, unknown>;
}

export interface AnomalyWarning {
  field: string;
  type: string;
  message: string;
}

export interface AuditItem {
  id: string;
  objectName: string;
  sourceType: string;
  status: string;
  resultingRecordId?: string;
  createdAt?: string;
}
