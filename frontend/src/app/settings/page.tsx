"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { apiFetch } from "@/lib/api";

interface SettingsData {
  ollama: {
    baseUrl: string;
    textModel: string;
    visionModel: string;
    reachable: boolean;
    models: string[];
    text_model_available?: boolean;
    vision_model_available?: boolean;
  };
  fileRetentionHours: number;
  metadataCacheTtlSeconds: number;
}

export default function SettingsPage() {
  const [settings, setSettings] = useState<SettingsData | null>(null);

  useEffect(() => {
    apiFetch<SettingsData>("/settings")
      .then(setSettings)
      .catch(() => {});
  }, []);

  return (
    <main className="mx-auto max-w-2xl p-8">
      <Card>
        <CardHeader>
          <CardTitle>Settings</CardTitle>
          <CardDescription>
            Model and runtime configuration. Set via environment variables on the server.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          {!settings ? (
            <p className="text-muted-foreground">Loading...</p>
          ) : (
            <>
              <div>
                <h3 className="font-medium mb-2">Ollama</h3>
                <div className="space-y-2 text-sm">
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Status</span>
                    <Badge variant={settings.ollama.reachable ? "default" : "destructive"}>
                      {settings.ollama.reachable ? "Reachable" : "Unreachable"}
                    </Badge>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Base URL</span>
                    <span className="font-mono text-xs">{settings.ollama.baseUrl}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Text model</span>
                    <span>{settings.ollama.textModel}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-muted-foreground">Vision model</span>
                    <span>{settings.ollama.visionModel}</span>
                  </div>
                  {settings.ollama.models.length > 0 && (
                    <div>
                      <span className="text-muted-foreground">Installed models: </span>
                      <span className="text-xs">{settings.ollama.models.join(", ")}</span>
                    </div>
                  )}
                </div>
              </div>

              <div>
                <h3 className="font-medium mb-2">Data Retention</h3>
                <p className="text-sm text-muted-foreground">
                  Uploaded files retained for {settings.fileRetentionHours} hours.
                  Metadata cache TTL: {settings.metadataCacheTtlSeconds}s.
                </p>
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </main>
  );
}
