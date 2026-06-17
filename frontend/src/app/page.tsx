"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { apiFetch } from "@/lib/api";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

export default function HomePage() {
  const [loading, setLoading] = useState(false);
  const [devMockMode, setDevMockMode] = useState(false);

  useEffect(() => {
    fetch(`${API_BASE}/health`)
      .then((r) => r.json())
      .then((data) => setDevMockMode(Boolean(data.dev_mock_mode)))
      .catch(() => {});
  }, []);

  const handleLogin = async () => {
    setLoading(true);
    try {
      const { authorize_url } = await apiFetch<{ authorize_url: string }>("/auth/login");
      window.location.href = authorize_url;
    } catch {
      setLoading(false);
    }
  };

  const handleDevLogin = () => {
    window.location.href = `${API_BASE}/auth/dev-login`;
  };

  return (
    <main className="flex flex-1 flex-col items-center justify-center p-8">
      <Card className="max-w-lg w-full">
        <CardHeader className="text-center">
          <CardTitle className="text-2xl">Salesforce AI Data Entry Copilot</CardTitle>
          <CardDescription>
            Turn unstructured inputs into Salesforce records with local AI extraction and mandatory human review.
            No record is ever created without your explicit approval.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <ul className="text-sm text-muted-foreground space-y-2 list-disc pl-5">
            <li>Authenticate with your Salesforce org</li>
            <li>Select a destination object and record type</li>
            <li>Upload or paste source data</li>
            <li>Review, edit, and approve every field</li>
          </ul>
          <Button onClick={handleLogin} disabled={loading} size="lg" className="w-full">
            {loading ? "Redirecting..." : "Log in with Salesforce"}
          </Button>
          {devMockMode && (
            <Button onClick={handleDevLogin} variant="outline" size="lg" className="w-full">
              Try without Salesforce (dev mock)
            </Button>
          )}
          <p className="text-xs text-center text-muted-foreground">
            Tokens are stored encrypted on the server. Customer data never leaves your infrastructure except deliberate Salesforce writes.
          </p>
        </CardContent>
      </Card>
    </main>
  );
}
