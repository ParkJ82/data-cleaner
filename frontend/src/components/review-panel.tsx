"use client";

import { AlertTriangle, CheckCircle2 } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import type { AnomalyWarning, DuplicateMatch, SfField } from "@/lib/api";

interface ReviewPanelProps {
  fields: SfField[];
  values: Record<string, unknown>;
  validation: Record<string, string[]>;
  confidence: Record<string, { needs_attention: boolean }>;
  duplicates: DuplicateMatch[];
  anomalies: AnomalyWarning[];
  onChange: (name: string, value: unknown) => void;
}

export function ReviewPanel({
  fields,
  values,
  validation,
  confidence,
  duplicates,
  anomalies,
  onChange,
}: ReviewPanelProps) {
  const anomaliesByField = Object.fromEntries(anomalies.map((a) => [a.field, a]));

  return (
    <div className="space-y-4" role="form" aria-label="Review extracted fields">
      {duplicates.length > 0 && (
        <div
          className="rounded-lg border border-amber-500/50 bg-amber-500/10 p-4"
          role="alert"
          aria-live="polite"
        >
          <p className="mb-2 font-medium text-amber-700 dark:text-amber-400">
            Possible duplicates found
          </p>
          <ul className="space-y-2 text-sm">
            {duplicates.map((dup, i) => (
              <li key={i} className="rounded bg-background/50 p-2">
                Record ID: {dup.recordId || "Unknown"}
                {dup.matchConfidence != null && ` (${dup.matchConfidence}% match)`}
              </li>
            ))}
          </ul>
        </div>
      )}

      {fields.map((field) => {
        const errors = validation[field.name] || [];
        const signal = confidence[field.name];
        const anomaly = anomaliesByField[field.name];
        const value = values[field.name] ?? "";

        return (
          <div key={field.name} className="space-y-1.5">
            <div className="flex items-center gap-2">
              <Label htmlFor={field.name} className="flex items-center gap-2">
                {field.label}
                {field.required && <span className="text-destructive">*</span>}
              </Label>
              {signal?.needs_attention ? (
                <Badge variant="outline" className="gap-1 text-amber-600">
                  <AlertTriangle className="h-3 w-3" aria-hidden />
                  Needs attention
                </Badge>
              ) : value ? (
                <Badge variant="outline" className="gap-1 text-green-600">
                  <CheckCircle2 className="h-3 w-3" aria-hidden />
                  OK
                </Badge>
              ) : null}
            </div>

            {field.type === "picklist" && field.picklistValues?.length ? (
              <Select
                value={String(value)}
                onValueChange={(v) => onChange(field.name, v)}
              >
                <SelectTrigger id={field.name} aria-invalid={errors.length > 0}>
                  <SelectValue placeholder="Select..." />
                </SelectTrigger>
                <SelectContent>
                  {field.picklistValues.map((pv) => (
                    <SelectItem key={pv.value} value={pv.value}>
                      {pv.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            ) : field.type === "textarea" || (field.length && field.length > 255) ? (
              <Textarea
                id={field.name}
                value={String(value)}
                onChange={(e) => onChange(field.name, e.target.value)}
                aria-invalid={errors.length > 0}
                aria-describedby={errors.length ? `${field.name}-error` : undefined}
              />
            ) : field.type === "boolean" ? (
              <Select
                value={String(value)}
                onValueChange={(v) => onChange(field.name, v === "true")}
              >
                <SelectTrigger id={field.name}>
                  <SelectValue placeholder="Select..." />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="true">True</SelectItem>
                  <SelectItem value="false">False</SelectItem>
                </SelectContent>
              </Select>
            ) : (
              <Input
                id={field.name}
                type={field.type === "email" ? "email" : field.type === "int" || field.type === "double" ? "number" : "text"}
                value={String(value)}
                onChange={(e) => onChange(field.name, e.target.value)}
                aria-invalid={errors.length > 0}
                aria-describedby={errors.length ? `${field.name}-error` : undefined}
              />
            )}

            {errors.map((err, i) => (
              <p key={i} id={`${field.name}-error`} className="text-sm text-destructive" role="alert">
                {err}
              </p>
            ))}
            {anomaly && (
              <p className="text-sm text-amber-600" role="note">
                {anomaly.message}
              </p>
            )}
          </div>
        );
      })}
    </div>
  );
}
