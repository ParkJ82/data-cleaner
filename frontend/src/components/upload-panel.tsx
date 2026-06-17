"use client";

import { useCallback, useState } from "react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, AlertDescription } from "@/components/ui/alert";

interface UploadPanelProps {
  onSubmit: (data: { file?: File; text?: string }) => Promise<void>;
  loading?: boolean;
}

export function UploadPanel({ onSubmit, loading }: UploadPanelProps) {
  const [text, setText] = useState("");
  const [dragOver, setDragOver] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) setSelectedFile(file);
  }, []);

  const handleSubmit = async () => {
    setError(null);
    if (!selectedFile && !text.trim()) {
      setError("Upload a file or paste content to continue.");
      return;
    }
    try {
      await onSubmit({ file: selectedFile ?? undefined, text: text.trim() || undefined });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Source Data</CardTitle>
        <CardDescription>
          Upload an email, spreadsheet, PDF, image, or paste text. Data stays on your machine until you approve an insert.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <div
          role="region"
          aria-label="File upload drop zone"
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={handleDrop}
          className={`rounded-lg border-2 border-dashed p-8 text-center transition-colors ${
            dragOver ? "border-primary bg-primary/5" : "border-muted-foreground/25"
          }`}
        >
          <p className="mb-2 text-sm text-muted-foreground">
            Drag and drop a file here, or choose one
          </p>
          <input
            type="file"
            id="file-upload"
            className="sr-only"
            accept=".csv,.xlsx,.xls,.pdf,.docx,.png,.jpg,.jpeg,.txt,.eml"
            onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
          />
          <label htmlFor="file-upload" className="inline-block">
            <Button type="button" variant="outline">
              Choose file
            </Button>
          </label>
          {selectedFile && (
            <p className="mt-2 text-sm font-medium" aria-live="polite">
              Selected: {selectedFile.name}
            </p>
          )}
        </div>

        <div>
          <label htmlFor="paste-area" className="mb-2 block text-sm font-medium">
            Or paste content
          </label>
          <Textarea
            id="paste-area"
            placeholder="Paste email body, notes, or any unstructured text..."
            rows={8}
            value={text}
            onChange={(e) => setText(e.target.value)}
            aria-describedby="paste-hint"
          />
          <p id="paste-hint" className="mt-1 text-xs text-muted-foreground">
            Pasted text is processed locally before AI extraction.
          </p>
        </div>

        {error && (
          <Alert variant="destructive">
            <AlertDescription>{error}</AlertDescription>
          </Alert>
        )}

        <Button onClick={handleSubmit} disabled={loading} className="w-full">
          {loading ? "Extracting..." : "Extract Fields"}
        </Button>
      </CardContent>
    </Card>
  );
}
