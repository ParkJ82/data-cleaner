"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Input } from "@/components/ui/input";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";
import { apiFetch, type SfObject } from "@/lib/api";

export default function ObjectsPage() {
  const router = useRouter();
  const [objects, setObjects] = useState<SfObject[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<{ objects: SfObject[] }>("/objects")
      .then((data) => setObjects(data.objects))
      .catch((err) => {
        if (err.status === 401) {
          window.location.href = "/";
        } else {
          setError("Failed to load objects. Check your Salesforce connection.");
        }
      })
      .finally(() => setLoading(false));
  }, []);

  const filtered = objects.filter(
    (o) =>
      !search ||
      o.label.toLowerCase().includes(search.toLowerCase()) ||
      o.name.toLowerCase().includes(search.toLowerCase())
  );

  const selectObject = (name: string) => {
    sessionStorage.setItem("selectedObject", name);
    router.push(`/upload?object=${encodeURIComponent(name)}`);
  };

  if (loading) {
    return (
      <main className="mx-auto max-w-3xl p-8">
        <p className="text-muted-foreground">Loading createable objects...</p>
      </main>
    );
  }

  if (error) {
    return (
      <main className="mx-auto max-w-3xl p-8">
        <p className="text-destructive">{error}</p>
      </main>
    );
  }

  return (
    <main className="mx-auto max-w-3xl p-8">
      <Card>
        <CardHeader>
          <CardTitle>Select Destination Object</CardTitle>
          <CardDescription>
            Only objects you can create in Salesforce are shown. The AI never chooses the object — you do.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Input
            placeholder="Search objects..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            aria-label="Search Salesforce objects"
          />
          {filtered.length === 0 ? (
            <p className="text-muted-foreground text-sm">No createable objects match your search.</p>
          ) : (
            <ScrollArea className="h-[480px] rounded-md border">
              <ul className="divide-y" role="listbox" aria-label="Createable Salesforce objects">
                {filtered.map((obj) => (
                  <li key={obj.name}>
                    <button
                      type="button"
                      className="flex w-full items-center justify-between px-4 py-3 text-left hover:bg-muted transition-colors"
                      onClick={() => selectObject(obj.name)}
                      role="option"
                    >
                      <span>
                        <span className="font-medium">{obj.label}</span>
                        <span className="ml-2 text-xs text-muted-foreground">{obj.name}</span>
                      </span>
                      {obj.custom && (
                        <span className="text-xs rounded bg-muted px-2 py-0.5">Custom</span>
                      )}
                    </button>
                  </li>
                ))}
              </ul>
            </ScrollArea>
          )}
        </CardContent>
      </Card>
    </main>
  );
}
