"use client";

import { useEffect, useState } from "react";

import { apiGet } from "@/lib/api";

type UploadedDocument = {
  id: number;
  filename: string;
  content_type: string | null;
  size_bytes: number;
  classification: string;
  extraction_method: string;
  extraction_data: Record<string, unknown> | null;
  created_at: string;
};

type RowsResponse = { rows: UploadedDocument[] };

function formatBytes(bytes: number) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / 1024 ** index).toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
}

function formatDate(value: string) {
  const date = new Date(value);
  return Number.isNaN(date.getTime())
    ? value
    : date.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

function documentText(document: UploadedDocument | null) {
  const extraction = document?.extraction_data;
  if (!extraction) return "";
  if (typeof extraction.text === "string") return extraction.text;
  const fields = extraction.fields;
  if (fields && typeof fields === "object") {
    return Object.entries(fields as Record<string, unknown>)
      .map(([key, value]) => `${key}: ${typeof value === "string" ? value : JSON.stringify(value)}`)
      .join("\n");
  }
  return "";
}

export default function DocumentsView() {
  const [documents, setDocuments] = useState<UploadedDocument[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    apiGet<RowsResponse>("/data/tables/uploaded_documents/rows?limit=50&offset=0")
      .then((payload) => {
        if (cancelled) return;
        setDocuments(payload.rows);
        setSelectedId(payload.rows[0]?.id ?? null);
      })
      .catch(() => {
        if (!cancelled) setError("Could not load documents.");
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const selected = documents.find((document) => document.id === selectedId) ?? null;
  const text = documentText(selected);

  if (loading) {
    return <p className="px-1 py-6 text-sm text-app-muted">Loading documents…</p>;
  }

  if (error) {
    return <p className="px-1 py-6 text-sm text-app-muted">{error}</p>;
  }

  if (documents.length === 0) {
    return <p className="px-1 py-6 text-sm text-app-muted">No documents yet.</p>;
  }

  return (
    <div className="grid min-w-0 gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
      <div className="min-w-0">
        <table className="w-full text-sm">
          <thead className="text-left text-xs font-medium text-app-subtle">
            <tr>
              <th className="px-2 py-2 font-medium">Document</th>
              <th className="px-2 py-2 text-right font-medium">Size</th>
              <th className="px-2 py-2 text-right font-medium">Uploaded</th>
            </tr>
          </thead>
          <tbody>
            {documents.map((document) => (
              <tr
                className={`cursor-pointer transition-colors ${
                  document.id === selectedId ? "bg-app-hover" : "hover:bg-app-hover"
                }`}
                key={document.id}
                onClick={() => setSelectedId(document.id)}
              >
                <td className="min-w-0 px-2 py-2.5">
                  <p className="truncate font-medium text-app-fg">{document.filename}</p>
                  <p className="truncate text-xs text-app-muted">
                    {document.classification || document.extraction_method}
                  </p>
                </td>
                <td className="px-2 py-2.5 text-right text-xs tabular-nums text-app-muted">
                  {formatBytes(document.size_bytes)}
                </td>
                <td className="px-2 py-2.5 text-right text-xs tabular-nums text-app-muted">
                  {formatDate(document.created_at)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <section className="min-w-0">
        {selected ? (
          <>
            <div className="px-2">
              <h3 className="truncate font-display text-sm font-semibold text-app-fg">
                {selected.filename}
              </h3>
              <p className="mt-0.5 text-xs text-app-muted">
                {selected.classification || "Unclassified"} ·{" "}
                {formatBytes(selected.size_bytes)} · {formatDate(selected.created_at)}
              </p>
            </div>
            <div className="mt-2 max-h-[24rem] overflow-y-auto whitespace-pre-wrap px-2 py-2 text-sm leading-6 text-app-muted">
              {text || "No extracted text for this document."}
            </div>
          </>
        ) : (
          <p className="px-2 py-6 text-sm text-app-muted">Select a document to view it.</p>
        )}
      </section>
    </div>
  );
}
