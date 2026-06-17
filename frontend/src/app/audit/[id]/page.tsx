"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api";

interface AuditDetail {
  id: string;
  objectName: string;
  sourceType: string;
  status: string;
  rawAiOutput?: string;
  candidateValues: Record<string, unknown>;
  userEditsDiff: Record<string, unknown>;
  validationResults: Record<string, string[]>;
  duplicateWarnings: unknown[];
  anomalyWarnings: unknown[];
  resultingRecordId?: string;
  insertResult?: { success: boolean; id?: string; errors?: unknown[] };
  createdAt?: string;
  approvalTimestamp?: string;
}

export default function AuditDetailPage() {
  const params = useParams();
  const [detail, setDetail] = useState<AuditDetail | null>(null);

  useEffect(() => {
    apiFetch<AuditDetail>(`/audit/${params.id}`)
      .then(setDetail)
      .catch(() => {});
  }, [params.id]);

  if (!detail) {
    return <main className="p-8">Loading...</main>;
  }

  return (
    <main className="mx-auto max-w-4xl p-8 space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Audit Detail</h1>
          <Link href="/audit">
            <Button variant="outline">Back to list</Button>
          </Link>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>{detail.objectName}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4 text-sm">
          <div className="grid grid-cols-2 gap-2">
            <span className="text-muted-foreground">Status</span>
            <span>{detail.status}</span>
            <span className="text-muted-foreground">Source</span>
            <span>{detail.sourceType}</span>
            <span className="text-muted-foreground">Record ID</span>
            <span className="font-mono">{detail.resultingRecordId || "—"}</span>
            <span className="text-muted-foreground">Approved</span>
            <span>{detail.approvalTimestamp ? new Date(detail.approvalTimestamp).toLocaleString() : "—"}</span>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="text-base">AI Output</CardTitle></CardHeader>
        <CardContent>
          <pre className="text-xs whitespace-pre-wrap bg-muted p-4 rounded-lg overflow-auto max-h-48">
            {detail.rawAiOutput || JSON.stringify(detail.candidateValues, null, 2)}
          </pre>
        </CardContent>
      </Card>

      {Object.keys(detail.userEditsDiff).length > 0 && (
        <Card>
          <CardHeader><CardTitle className="text-base">User Edits</CardTitle></CardHeader>
          <CardContent>
            <pre className="text-xs whitespace-pre-wrap bg-muted p-4 rounded-lg">
              {JSON.stringify(detail.userEditsDiff, null, 2)}
            </pre>
          </CardContent>
        </Card>
      )}

      {detail.insertResult && (
        <Card>
          <CardHeader><CardTitle className="text-base">Insert Result</CardTitle></CardHeader>
          <CardContent>
            <pre className="text-xs whitespace-pre-wrap bg-muted p-4 rounded-lg">
              {JSON.stringify(detail.insertResult, null, 2)}
            </pre>
          </CardContent>
        </Card>
      )}
    </main>
  );
}
