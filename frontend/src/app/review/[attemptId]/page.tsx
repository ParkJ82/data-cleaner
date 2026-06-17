"use client";

import { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { ReviewPanel } from "@/components/review-panel";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { apiFetch, ApiError, type ExtractionResult } from "@/lib/api";

export default function ReviewPage() {
  const params = useParams();
  const router = useRouter();
  const attemptId = params.attemptId as string;

  const [data, setData] = useState<ExtractionResult | null>(null);
  const [values, setValues] = useState<Record<string, unknown>>({});
  const [loading, setLoading] = useState(true);
  const [approving, setApproving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<ExtractionResult>(`/workflow/attempts/${attemptId}`)
      .then((result) => {
        setData(result);
        setValues(result.candidates);
      })
      .catch(() => setError("Failed to load review data"))
      .finally(() => setLoading(false));
  }, [attemptId]);

  const revalidate = useCallback(
    async (newValues: Record<string, unknown>) => {
      const result = await apiFetch<{
        validation: Record<string, string[]>;
        confidence: ExtractionResult["confidence"];
        anomalies: ExtractionResult["anomalies"];
        duplicates: ExtractionResult["duplicates"];
        canApprove: boolean;
      }>(`/workflow/attempts/${attemptId}/validate`, {
        method: "POST",
        body: JSON.stringify({ attempt_id: attemptId, values: newValues }),
      });
      setData((prev) =>
        prev
          ? {
              ...prev,
              validation: result.validation,
              confidence: result.confidence,
              anomalies: result.anomalies,
              duplicates: result.duplicates,
              canApprove: result.canApprove,
            }
          : prev
      );
    },
    [attemptId]
  );

  const handleChange = (name: string, value: unknown) => {
    const newValues = { ...values, [name]: value };
    setValues(newValues);
    revalidate(newValues).catch(() => {});
  };

  const handleApprove = async () => {
    if (!data?.canApprove) return;
    setApproving(true);
    setError(null);
    try {
      const result = await apiFetch<{ success: boolean; recordId: string }>(
        `/workflow/attempts/${attemptId}/approve`,
        {
          method: "POST",
          body: JSON.stringify({ attempt_id: attemptId, values }),
        }
      );
      setSuccess(`Record created successfully. ID: ${result.recordId}`);
    } catch (err) {
      if (err instanceof ApiError && err.detail && typeof err.detail === "object") {
        const detail = err.detail as { message?: string; fieldErrors?: Record<string, string> };
        setError(detail.message || "Insert failed");
        if (detail.fieldErrors) {
          setData((prev) =>
            prev
              ? {
                  ...prev,
                  validation: {
                    ...prev.validation,
                    ...Object.fromEntries(
                      Object.entries(detail.fieldErrors!).map(([k, v]) => [k, [v]])
                    ),
                  },
                  canApprove: false,
                }
              : prev
          );
        }
      } else {
        setError("Insert failed. Please fix errors and try again.");
      }
    } finally {
      setApproving(false);
    }
  };

  if (loading) {
    return <main className="p-8">Loading review...</main>;
  }

  if (!data) {
    return <main className="p-8 text-destructive">{error || "Not found"}</main>;
  }

  return (
    <main className="flex flex-1 flex-col h-[calc(100vh-3.5rem)]">
      <div className="border-b px-6 py-3 flex items-center justify-between bg-background">
        <div>
          <h1 className="text-lg font-semibold">Review & Approve</h1>
          <p className="text-sm text-muted-foreground">
            {data.objectName} — Nothing inserts until you explicitly approve.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => router.push("/objects")}>
            Cancel
          </Button>
          <Button
            onClick={handleApprove}
            disabled={!data.canApprove || approving || !!success}
            aria-disabled={!data.canApprove}
          >
            {approving ? "Inserting..." : "Approve & Insert"}
          </Button>
        </div>
      </div>

      {error && (
        <Alert variant="destructive" className="mx-6 mt-4">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      {success && (
        <Alert className="mx-6 mt-4 border-green-500/50 bg-green-500/10">
          <AlertDescription>{success}</AlertDescription>
        </Alert>
      )}

      <div className="flex flex-1 min-h-0">
        {/* Left: Source preview */}
        <section
          className="w-1/2 border-r flex flex-col"
          aria-label="Source content preview"
        >
          <div className="px-4 py-2 border-b bg-muted/30">
            <h2 className="text-sm font-medium">Source</h2>
          </div>
          <ScrollArea className="flex-1 p-4">
            {data.preview.type === "table" ? (
              <pre className="text-xs whitespace-pre-wrap font-mono">{data.preview.content}</pre>
            ) : data.preview.type === "image" ? (
              <p className="text-muted-foreground text-sm">Image content — processed via vision model.</p>
            ) : (
              <pre className="text-sm whitespace-pre-wrap">{data.preview.content}</pre>
            )}
          </ScrollArea>
        </section>

        {/* Right: Extracted fields */}
        <section className="w-1/2 flex flex-col" aria-label="Extracted fields for review">
          <div className="px-4 py-2 border-b bg-muted/30">
            <h2 className="text-sm font-medium">Extracted Fields</h2>
          </div>
          <ScrollArea className="flex-1 p-4">
            <ReviewPanel
              fields={data.fields}
              values={values}
              validation={data.validation}
              confidence={data.confidence}
              duplicates={data.duplicates}
              anomalies={data.anomalies}
              onChange={handleChange}
            />
          </ScrollArea>
        </section>
      </div>
    </main>
  );
}
