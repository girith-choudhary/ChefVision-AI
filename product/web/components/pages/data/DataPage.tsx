"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Check, ChevronDown, RefreshCw, Search } from "lucide-react";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "../../ui/dropdown-menu";
import { PageHeader } from "../../shared/ui";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const ROW_LIMIT = 50;

const focusRing =
  "outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/50 focus-visible:ring-offset-2";

type DbColumn = { name: string; type: string; nullable: boolean };
type DbTable = { name: string; columns: DbColumn[]; rows_count: number };
type DbRows = {
  table: string;
  limit: number;
  offset: number;
  total: number;
  rows: Record<string, unknown>[];
};

type UploadedDocument = {
  id: number;
  filename: string;
  content_type: string | null;
  size_bytes: number;
  classification: string;
  classification_confidence: number | null;
  classification_data: Record<string, unknown>;
  extraction_method: string;
  extraction_data: Record<string, unknown>;
  target_table: string | null;
  target_id: number | null;
  created_at: string;
};

function formatCell(value: unknown): string {
  if (value === null || value === undefined) return "—";
  if (value instanceof Date) return value.toISOString();
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function asRecord(value: unknown): Record<string, unknown> {
  return value && typeof value === "object" && !Array.isArray(value) ? value as Record<string, unknown> : {};
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatExtractionMethod(method: string): string {
  return method === "reducto" ? "processing" : method;
}

function UploadedFilesPanel({ documents, selectedId, onSelect }: {
  documents: UploadedDocument[];
  selectedId: number | null;
  onSelect: (document: UploadedDocument) => void;
}) {
  const selected = documents.find((document) => document.id === selectedId) ?? null;
  const extraction = asRecord(selected?.extraction_data);
  const fields = asRecord(extraction.fields);
  const extractionText = typeof extraction.text === "string" ? extraction.text : "";

  return (
    <section className="overflow-hidden rounded-2xl border border-slate-100 bg-white">
      <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
        <h2 className="text-sm font-semibold text-slate-900">Files</h2>
        <p className="text-xs font-medium text-slate-500">{documents.length} processed</p>
      </div>

      {documents.length === 0 ? (
        <p className="p-4 text-sm text-slate-500">Upload files from the assistant or Accounting.</p>
      ) : (
        <div className="grid gap-0 lg:grid-cols-[minmax(280px,0.8fr)_minmax(0,1.2fr)]">
          <div className="max-h-80 overflow-y-auto border-b border-slate-100 lg:border-b-0 lg:border-r">
            {documents.map((document) => (
              <button
                key={document.id}
                type="button"
                onClick={() => onSelect(document)}
                className={`flex w-full items-center justify-between gap-3 border-b border-slate-50 px-4 py-3 text-left last:border-0 transition-colors hover:bg-slate-50 ${
                  document.id === selectedId ? "bg-emerald-50/60" : ""
                }`}
              >
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium text-slate-900">{document.filename}</span>
                  <span className="block truncate text-[11px] text-slate-500">
                    {document.classification} · {formatBytes(document.size_bytes)} · {formatExtractionMethod(document.extraction_method)}
                  </span>
                </span>
                {document.target_table ? (
                  <span className="shrink-0 rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600">
                    {document.target_table}
                  </span>
                ) : null}
              </button>
            ))}
          </div>

          {selected ? (
            <div className="min-w-0 space-y-3 p-4">
              <div className="grid gap-2 sm:grid-cols-3">
                {[
                  ["Classification", selected.classification],
                  ["Confidence", selected.classification_confidence === null ? "—" : `${(selected.classification_confidence * 100).toFixed(1)}%`],
                  ["Destination", selected.target_table ? `${selected.target_table} #${selected.target_id ?? "—"}` : "As-is"],
                ].map(([label, value]) => (
                  <div key={label} className="rounded-lg bg-slate-50 p-2.5">
                    <p className="text-[11px] font-semibold text-slate-500">{label}</p>
                    <p className="mt-0.5 truncate text-sm font-medium text-slate-900">{value}</p>
                  </div>
                ))}
              </div>

              <div>
                <p className="text-xs font-semibold text-slate-500">Extracted fields</p>
                <pre className="mt-1.5 max-h-40 overflow-auto rounded-lg bg-slate-50 p-3 text-[11px] leading-5 text-slate-700">
                  {JSON.stringify(fields, null, 2)}
                </pre>
              </div>

              <div>
                <p className="text-xs font-semibold text-slate-500">Preview</p>
                <div className="mt-1.5 max-h-40 overflow-auto rounded-lg border border-slate-100 p-3 text-sm leading-6 text-slate-700">
                  {extractionText || "No text preview returned."}
                </div>
              </div>
            </div>
          ) : (
            <div className="grid place-items-center p-6 text-sm text-slate-500">Select a file to preview extraction.</div>
          )}
        </div>
      )}
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0 rounded-xl border border-slate-100 bg-white px-3 py-2.5">
      <p className="truncate text-xs font-semibold text-slate-500">{label}</p>
      <p className="mt-0.5 truncate font-display text-sm font-bold text-slate-900">{value}</p>
    </div>
  );
}

export default function DataPage() {
  const [tables, setTables] = useState<DbTable[]>([]);
  const [selectedTable, setSelectedTable] = useState<string | null>(null);
  const [tableData, setTableData] = useState<DbRows | null>(null);
  const [offset, setOffset] = useState(0);
  const [loadingTables, setLoadingTables] = useState(true);
  const [loadingRows, setLoadingRows] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [selectedRow, setSelectedRow] = useState<Record<string, unknown> | null>(null);
  const [showFieldDetails, setShowFieldDetails] = useState(false);
  const [documents, setDocuments] = useState<UploadedDocument[]>([]);
  const [selectedDocumentId, setSelectedDocumentId] = useState<number | null>(null);

  const loadTables = useCallback(async (): Promise<DbTable[]> => {
    setLoadingTables(true);
    setError(null);
    try {
      const response = await fetch(`${API_URL}/data/tables`);
      if (!response.ok) throw new Error(`API responded ${response.status}`);
      const nextTables: DbTable[] = await response.json();
      setTables(nextTables);
      return nextTables;
    } catch {
      setError("Can't reach the API. Start it with uvicorn app.main:app --reload.");
      return [];
    } finally {
      setLoadingTables(false);
    }
  }, []);

  const loadRows = useCallback(async (table: string, nextOffset = 0) => {
    setLoadingRows(true);
    setError(null);
    setSelectedTable(table);
    setOffset(nextOffset);
    setSelectedRow(null);
    setQuery("");
    try {
      const params = new URLSearchParams({
        limit: String(ROW_LIMIT),
        offset: String(nextOffset),
      });
      const response = await fetch(`${API_URL}/data/tables/${encodeURIComponent(table)}/rows?${params}`);
      if (!response.ok) throw new Error(`API responded ${response.status}`);
      setTableData(await response.json());
    } catch {
      setError(`Could not load rows from “${table}”.`);
      setTableData(null);
    } finally {
      setLoadingRows(false);
    }
  }, []);

  const loadDocuments = useCallback(async () => {
    const params = new URLSearchParams({ limit: "20", offset: "0" });
    const response = await fetch(`${API_URL}/data/tables/uploaded_documents/rows?${params}`);
    if (!response.ok) return;
    const payload: DbRows = await response.json();
    setDocuments(payload.rows as UploadedDocument[]);
    const firstDocument = payload.rows[0] as UploadedDocument | undefined;
    setSelectedDocumentId((current) => current ?? firstDocument?.id ?? null);
  }, []);

  useEffect(() => {
    const load = async () => {
      const nextTables = await loadTables();
      if (nextTables[0]) await loadRows(nextTables[0].name, 0);
    };

    void load();
    void loadDocuments();
  }, [loadTables, loadRows, loadDocuments]);

  const activeTable = tables.find((table) => table.name === selectedTable) ?? null;
  const columns = activeTable?.columns ?? [];
  const normalizedQuery = query.trim().toLowerCase();

  const visibleRows = useMemo(() => {
    if (!tableData || !normalizedQuery) return tableData?.rows ?? [];
    return tableData.rows.filter((row) =>
      columns.some((column) => formatCell(row[column.name]).toLowerCase().includes(normalizedQuery)),
    );
  }, [columns, normalizedQuery, tableData]);

  const refresh = () => {
    void loadTables();
    void loadDocuments();
    if (selectedTable) void loadRows(selectedTable, 0);
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="Data"
        action={
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setShowFieldDetails((visible) => !visible)}
              disabled={!activeTable}
              aria-expanded={showFieldDetails}
              className={`inline-flex h-9 items-center rounded-lg border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40 ${focusRing}`}
            >
              Schema
            </button>
            <button
              type="button"
              onClick={refresh}
              className={`inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 ${focusRing}`}
            >
              <RefreshCw className="size-3.5" />
              Refresh
            </button>
          </div>
        }
      />

      {error ? (
        <div className="rounded-xl border border-rose-100 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      ) : null}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Metric label="Tables" value={loadingTables ? "—" : String(tables.length)} />
        <Metric label="Columns" value={activeTable ? String(activeTable.columns.length) : "—"} />
        <Metric label="Rows" value={tableData ? tableData.total.toLocaleString() : "—"} />
        <Metric label="Showing" value={tableData ? `${tableData.rows.length} of ${tableData.total}` : "—"} />
      </div>

      <UploadedFilesPanel
        documents={documents}
        selectedId={selectedDocumentId}
        onSelect={(document) => setSelectedDocumentId(document.id)}
      />

      <div className="grid min-w-0 gap-4 lg:grid-cols-[250px_minmax(0,1fr)]">
        <aside className="hidden max-h-[calc(100vh-16rem)] overflow-y-auto rounded-2xl border border-slate-100 bg-white lg:block">
          {tables.map((table) => {
            const selected = table.name === selectedTable;
            return (
              <button
                key={table.name}
                type="button"
                onClick={() => void loadRows(table.name, 0)}
                className={`flex w-full items-center gap-2 border-b border-slate-50 px-3 py-2.5 text-left text-sm transition-colors last:border-0 hover:bg-slate-50 ${focusRing} ${
                  selected ? "bg-emerald-50/70 font-semibold text-emerald-900" : "text-slate-700"
                }`}
              >
                <span className="min-w-0 flex-1 truncate">{table.name}</span>
                <span className="shrink-0 text-[11px] font-semibold tabular-nums text-slate-400">
                  {table.rows_count}
                </span>
                {selected ? <Check className="size-3.5 shrink-0" /> : null}
              </button>
            );
          })}
        </aside>

        <section className="min-w-0 overflow-hidden rounded-2xl border border-slate-100 bg-white">
          <div className="flex flex-col gap-3 border-b border-slate-100 p-4 lg:flex-row lg:items-center lg:justify-between">
            <div className="flex min-w-0 items-center gap-3 lg:hidden">
              <DropdownMenu>
                <DropdownMenuTrigger
                  aria-label="Select database table"
                  className={`inline-flex h-10 min-w-0 flex-1 items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-3 text-sm font-medium text-slate-900 transition-colors hover:bg-slate-50 ${focusRing}`}
                >
                  <span className="truncate">{selectedTable ?? "Select table"}</span>
                  <ChevronDown className="size-4 shrink-0 text-slate-400" />
                </DropdownMenuTrigger>
                <DropdownMenuContent align="start" className="max-h-64 min-w-[220px] overflow-y-auto rounded-xl border-slate-100 bg-white p-1.5">
                  {tables.map((table) => (
                    <DropdownMenuItem
                      key={table.name}
                      onSelect={() => void loadRows(table.name, 0)}
                      className="rounded-lg text-sm text-slate-700 data-[highlighted]:bg-slate-50"
                    >
                      <span className="min-w-0 flex-1 truncate">{table.name}</span>
                      {table.name === selectedTable ? <Check className="size-4 text-emerald-600" /> : null}
                    </DropdownMenuItem>
                  ))}
                </DropdownMenuContent>
              </DropdownMenu>
            </div>

            <div className="relative min-w-0 lg:max-w-md">
              <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                disabled={!tableData}
                placeholder="Search these rows"
                aria-label="Search rows"
                className={`h-10 w-full rounded-xl border border-slate-200 bg-white pl-9 pr-3 text-sm text-slate-800 outline-none transition-colors placeholder:text-slate-400 focus:border-emerald-500 disabled:opacity-50 ${focusRing}`}
              />
            </div>

            {tableData ? (
              <div className="flex shrink-0 gap-2 text-xs font-semibold text-slate-500">
                <span>{visibleRows.length} matches</span>
                <span aria-hidden="true">·</span>
                <span>{loadingRows ? "Loading" : "Read-only"}</span>
              </div>
            ) : null}
          </div>

          {showFieldDetails && activeTable ? (
            <div className="border-b border-slate-100 bg-slate-50/70 p-4">
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 text-xs font-semibold text-slate-500">
                      <th className="py-2 pr-4">Field</th>
                      <th className="py-2 pr-4">Type</th>
                      <th className="py-2">Nullable</th>
                    </tr>
                  </thead>
                  <tbody>
                    {columns.map((column) => (
                      <tr key={column.name} className="border-b border-slate-100 last:border-0">
                        <td className="py-2 pr-4 font-medium text-slate-900">{column.name}</td>
                        <td className="py-2 pr-4 text-slate-600">{column.type}</td>
                        <td className="py-2 text-slate-600">{column.nullable ? "Yes" : "No"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : null}

          {loadingRows ? (
            <div className="h-64 animate-pulse bg-slate-50" />
          ) : !tableData || visibleRows.length === 0 ? (
            <div className="p-6 text-sm text-slate-500">
              {tableData ? "No rows match this search." : "No rows to display."}
            </div>
          ) : (
            <>
              <div className="max-h-[min(60vh,640px)] overflow-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead className="sticky top-0 z-10 bg-slate-50 text-xs text-slate-600">
                    <tr>
                      {columns.map((column) => (
                        <th key={column.name} className="whitespace-nowrap border-b border-slate-100 px-4 py-2.5 font-semibold">
                          {column.name}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {visibleRows.map((row, rowIndex) => (
                      <tr
                        key={rowIndex}
                        onClick={() => setSelectedRow(row === selectedRow ? null : row)}
                        tabIndex={0}
                        aria-label={`Read row ${rowIndex + 1}`}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" || event.key === " ") {
                            event.preventDefault();
                            setSelectedRow(row === selectedRow ? null : row);
                          }
                        }}
                        className={`cursor-pointer border-b border-slate-50 transition-colors last:border-0 hover:bg-slate-50 focus-visible:bg-emerald-50/60 focus-visible:outline-none ${focusRing} ${
                          row === selectedRow ? "bg-emerald-50/60" : ""
                        }`}
                      >
                        {columns.map((column) => (
                          <td
                            key={column.name}
                            title={formatCell(row[column.name])}
                            className="max-w-[240px] truncate whitespace-nowrap px-4 py-2.5 text-slate-700"
                          >
                            {formatCell(row[column.name])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {selectedRow ? (
                <div className="grid gap-2 border-t border-slate-100 bg-slate-50/70 p-4 sm:grid-cols-2 xl:grid-cols-3">
                  {Object.entries(selectedRow).map(([field, value]) => (
                    <div key={field} className="min-w-0 rounded-lg bg-white p-2.5">
                      <p className="truncate text-xs font-semibold text-slate-500">{field}</p>
                      <p className="mt-0.5 truncate text-sm text-slate-800" title={formatCell(value)}>
                        {formatCell(value)}
                      </p>
                    </div>
                  ))}
                </div>
              ) : null}

              <div className="flex items-center justify-between gap-3 border-t border-slate-100 px-4 py-3 text-xs text-slate-600">
                <span>
                  Rows {tableData.offset + 1}–{tableData.offset + tableData.rows.length}
                </span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={tableData.offset === 0 || loadingRows}
                    onClick={() => selectedTable && void loadRows(selectedTable, Math.max(0, offset - ROW_LIMIT))}
                    className={`rounded-lg border border-slate-200 px-3 py-1.5 font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40 ${focusRing}`}
                  >
                    Previous
                  </button>
                  <button
                    type="button"
                    disabled={offset + tableData.rows.length >= tableData.total || loadingRows}
                    onClick={() => selectedTable && void loadRows(selectedTable, offset + ROW_LIMIT)}
                    className={`rounded-lg border border-slate-200 px-3 py-1.5 font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40 ${focusRing}`}
                  >
                    Next
                  </button>
                </div>
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
