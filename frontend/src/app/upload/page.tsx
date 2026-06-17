"use client";

import { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { UploadPanel } from "@/components/upload-panel";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Label } from "@/components/ui/label";
import { apiFetch } from "@/lib/api";

interface RecordType {
  recordTypeId: string;
  name: string;
  developerName: string;
}

function UploadContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const objectName = searchParams.get("object") || sessionStorage.getItem("selectedObject") || "";
  const [recordTypes, setRecordTypes] = useState<RecordType[]>([]);
  const [recordTypeId, setRecordTypeId] = useState<string>("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!objectName) {
      router.push("/objects");
      return;
    }
    apiFetch<{ recordTypes: RecordType[] }>(`/objects/${objectName}/record-types`)
      .then((data) => setRecordTypes(data.recordTypes))
      .catch(() => {});
  }, [objectName, router]);

  const handleSubmit = async ({ file, text }: { file?: File; text?: string }) => {
    setLoading(true);
    try {
      let result;
      if (file) {
        const form = new FormData();
        form.append("file", file);
        form.append("object_name", objectName);
        if (recordTypeId) form.append("record_type_id", recordTypeId);
        result = await apiFetch<{ attemptId: string }>("/workflow/upload", {
          method: "POST",
          body: form,
        });
      } else if (text) {
        result = await apiFetch<{ attemptId: string }>("/workflow/paste", {
          method: "POST",
          body: JSON.stringify({
            text,
            object_name: objectName,
            record_type_id: recordTypeId || null,
          }),
        });
      } else {
        return;
      }
      router.push(`/review/${result.attemptId}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="mx-auto max-w-2xl p-8 space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">Upload Source Data</h1>
        <p className="text-muted-foreground">
          Destination: <strong>{objectName}</strong>
        </p>
      </div>

      {recordTypes.length > 0 && (
        <Card>
          <CardHeader className="pb-3">
            <CardTitle className="text-base">Record Type</CardTitle>
            <CardDescription>Select the record type for this insert.</CardDescription>
          </CardHeader>
          <CardContent>
            <Label htmlFor="record-type" className="sr-only">Record Type</Label>
            <Select value={recordTypeId} onValueChange={(v) => setRecordTypeId(v ?? "")}>
              <SelectTrigger id="record-type">
                <SelectValue placeholder="Select record type..." />
              </SelectTrigger>
              <SelectContent>
                {recordTypes.map((rt) => (
                  <SelectItem key={rt.recordTypeId} value={rt.recordTypeId}>
                    {rt.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </CardContent>
        </Card>
      )}

      <UploadPanel onSubmit={handleSubmit} loading={loading} />
    </main>
  );
}

export default function UploadPage() {
  return (
    <Suspense fallback={<main className="p-8">Loading...</main>}>
      <UploadContent />
    </Suspense>
  );
}
