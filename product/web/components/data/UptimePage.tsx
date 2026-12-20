import { useCallback, useEffect, useMemo, useState } from "react";
import { RefreshCw, Search, Sparkles } from "lucide-react";
import { PageHeader } from "../shared/ui";
import { apiGet } from "@/lib/api";

const focusRing =
  "outline-none focus-visible:ring-2 focus-visible:ring-app-ring";

type PlatformParameter = {
  name: string;
  in: string;
  required?: boolean;
  description?: string;
  schema?: Record<string, unknown>;
};

type PlatformEndpoint = {
  id: string;
  method: string;
  path: string;
  summary: string;
  description: string;
  group: string;
  crud: string;
  deprecated: boolean;
  parameters: PlatformParameter[];
  request_schema: string[];
  response_schema: string[];
  status_codes: number[];
  db_tables: string[];
  mcp: { exposed?: boolean; tool_name?: string; read_only?: boolean };
  openapi_url: string;
};

type Catalog = {
  generated_at: number;
  openapi_version: string;
  total_endpoints: number;
  endpoints: PlatformEndpoint[];
  tables: string[];
};

type MethodFilter = "ALL" | "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

const METHOD_FILTERS: MethodFilter[] = ["ALL", "GET", "POST", "PUT", "PATCH", "DELETE"];

function schemaLabel(schema: Record<string, unknown> | undefined): string {
  if (!schema) return "any";
  if (typeof schema.type === "string") {
    if (schema.type === "array" && typeof schema.items === "object") {
      return `${schemaLabel(schema.items as Record<string, unknown>)}[]`;
    }
    if (schema.enum && Array.isArray(schema.enum)) return schema.enum.join(" | ");
    return schema.type;
  }
  if (typeof schema.anyOf === "object") return "any";
  return "object";
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="truncate text-xs font-semibold text-app-muted">{label}</dt>
      <dd className="truncate text-sm text-app-fg">{value}</dd>
    </div>
  );
}

export default function UptimePage({ hideHeader = false }: { hideHeader?: boolean } = {}) {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [method, setMethod] = useState<MethodFilter>("ALL");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setCatalog(await apiGet<Catalog>("/system/endpoints"));
    } catch {
      setError("Can't reach the API. Start it with uvicorn app.main:app --reload.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  const filteredEndpoints = useMemo(() => {
    const query = search.trim().toLowerCase();
    return (catalog?.endpoints ?? [])
      .filter((endpoint) => {
        const matchesSearch =
          !query ||
          [endpoint.path, endpoint.summary, endpoint.group, ...endpoint.db_tables].some((value) =>
            value.toLowerCase().includes(query)
          );
        const matchesMethod = method === "ALL" || endpoint.method === method;
        return matchesSearch && matchesMethod;
      })
      .sort(
        (left, right) =>
          left.group.localeCompare(right.group) || left.path.localeCompare(right.path)
      );
  }, [catalog, method, search]);

  const selected =
    filteredEndpoints.find((endpoint) => endpoint.id === selectedId) ??
    filteredEndpoints[0] ??
    null;

  return (
    <div className="space-y-3">
      {!hideHeader ? <PageHeader title="Uptime" /> : null}

      <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
        <div className="flex h-10 w-fit items-center rounded-xl bg-app-hover p-1">
          {METHOD_FILTERS.map((value) => (
            <button
              key={value}
              type="button"
              onClick={() => setMethod(value)}
              className={`h-8 rounded-lg px-2.5 text-xs font-semibold transition-colors ${focusRing} ${
                method === value
                  ? "bg-app-elevated text-app-fg shadow-sm"
                  : "text-app-muted hover:text-app-fg"
              }`}
            >
              {value === "ALL" ? "All" : value}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <div className="relative min-w-0 flex-1 sm:w-64">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-app-subtle" />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search endpoints"
              aria-label="Search endpoints"
              className={`h-10 w-full rounded-xl border border-app-border bg-app-panel pl-9 pr-3 text-sm text-app-fg outline-none transition-colors placeholder:text-app-subtle focus:border-app-ring ${focusRing}`}
            />
          </div>
          <button
            type="button"
            onClick={() => void loadCatalog()}
            disabled={loading}
            className={`inline-flex h-10 items-center gap-1.5 rounded-xl border border-app-border bg-app-panel px-3 text-xs font-semibold text-app-muted transition-colors hover:bg-app-hover disabled:opacity-50 ${focusRing}`}
          >
            <RefreshCw className={`size-3.5 ${loading ? "motion-safe:animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {error ? (
        <div className="rounded-xl bg-app-panel px-4 py-3 text-sm text-app-danger">{error}</div>
      ) : null}

      {loading ? (
        <div className="grid gap-3 lg:grid-cols-[320px_minmax(0,1fr)]">
          <div className="h-80 animate-pulse rounded-2xl bg-app-hover" />
          <div className="h-80 animate-pulse rounded-2xl bg-app-hover" />
        </div>
      ) : filteredEndpoints.length === 0 ? (
        <div className="rounded-2xl bg-app-panel p-8 text-center text-sm text-app-muted">
          No endpoints match these filters.
        </div>
      ) : (
        <div className="grid min-h-0 gap-4 lg:grid-cols-[320px_minmax(0,1fr)]">
          <aside className="max-h-[70vh] min-h-0 overflow-y-auto rounded-2xl bg-app-panel">
            {filteredEndpoints.map((endpoint) => {
              const active = selected?.id === endpoint.id;
              return (
                <button
                  key={endpoint.id}
                  type="button"
                  onClick={() => setSelectedId(endpoint.id)}
                  className={`flex w-full items-center gap-3 border-b border-app-border px-4 py-3 text-left transition-colors last:border-0 hover:bg-app-hover ${focusRing} ${
                    active ? "bg-app-hover" : ""
                  }`}
                >
                  <span className="w-14 shrink-0 rounded bg-app-active px-1.5 py-0.5 text-center text-[10px] font-bold text-app-muted">
                    {endpoint.method}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-mono text-sm font-medium text-app-fg">
                      {endpoint.path}
                    </span>
                    <span className="mt-0.5 block truncate text-xs text-app-muted">
                      {endpoint.summary || "No summary"}
                    </span>
                  </span>
                </button>
              );
            })}
          </aside>

          <section className="max-h-[70vh] min-h-0 overflow-y-auto rounded-2xl bg-app-panel">
            {selected ? (
              <div className="min-w-0">
                <div className="border-b border-app-border p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-app-active px-2 py-0.5 text-xs font-bold text-app-muted">
                      {selected.method}
                    </span>
                    <span className="rounded bg-app-hover px-1.5 py-0.5 text-xs font-semibold capitalize text-app-muted">
                      {selected.group}
                    </span>
                    <span className="font-mono text-xs text-app-subtle">{selected.crud}</span>
                    {selected.mcp.exposed ? (
                      <span className="inline-flex items-center gap-1 rounded bg-app-hover px-1.5 py-0.5 text-xs font-semibold text-app-muted">
                        <Sparkles className="size-3" />
                        MCP
                      </span>
                    ) : null}
                  </div>
                  <p className="mt-2 break-words font-mono text-sm font-semibold text-app-fg">
                    {selected.path}
                  </p>
                  {selected.summary ? (
                    <p className="mt-1 text-sm text-app-muted">{selected.summary}</p>
                  ) : null}
                  {selected.description && selected.description !== selected.summary ? (
                    <p className="mt-1 text-sm text-app-muted">{selected.description}</p>
                  ) : null}
                </div>

                <div className="space-y-5 p-4">
                  <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <Field label="Status" value={selected.deprecated ? "Deprecated" : "Active"} />
                    <Field
                      label="Status codes"
                      value={selected.status_codes.join(", ") || "—"}
                    />
                    <Field label="Request" value={selected.request_schema.join(", ") || "None"} />
                    <Field label="Response" value={selected.response_schema.join(", ") || "Inline"} />
                  </dl>

                  {selected.parameters.length ? (
                    <div>
                      <h4 className="text-xs font-semibold text-app-muted">Parameters</h4>
                      <ul className="mt-2 space-y-2">
                        {selected.parameters.map((parameter) => (
                          <li
                            key={`${parameter.in}-${parameter.name}`}
                            className="rounded-xl bg-app-hover px-3 py-2"
                          >
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-mono text-sm font-semibold text-app-fg">
                                {parameter.name}
                              </span>
                              <span className="rounded bg-app-active px-1.5 py-0.5 text-[10px] font-bold uppercase text-app-muted">
                                {parameter.in}
                              </span>
                              {parameter.required ? (
                                <span className="text-[10px] font-bold uppercase text-app-danger">
                                  required
                                </span>
                              ) : null}
                              <span className="ml-auto font-mono text-xs text-app-subtle">
                                {schemaLabel(parameter.schema)}
                              </span>
                            </div>
                            {parameter.description ? (
                              <p className="mt-1 text-xs text-app-muted">
                                {parameter.description}
                              </p>
                            ) : null}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null}

                  {selected.db_tables.length ? (
                    <div>
                      <h4 className="text-xs font-semibold text-app-muted">Database tables</h4>
                      <div className="mt-2 flex flex-wrap gap-2">
                        {selected.db_tables.map((table) => (
                          <span
                            key={table}
                            className="rounded-md bg-app-hover px-2 py-1 font-mono text-xs text-app-muted"
                          >
                            {table}
                          </span>
                        ))}
                      </div>
                    </div>
                  ) : null}

                  {selected.mcp.exposed ? (
                    <div>
                      <h4 className="text-xs font-semibold text-app-muted">MCP</h4>
                      <div className="mt-2 flex items-center gap-2">
                        <Sparkles className="size-4 text-app-accent-strong" />
                        <span className="font-mono text-sm font-semibold text-app-fg">
                          {selected.mcp.tool_name ?? selected.id}
                        </span>
                        <span className="rounded bg-app-hover px-1.5 py-0.5 text-[10px] font-bold uppercase text-app-muted">
                          {selected.mcp.read_only ? "Read-only" : "Write"}
                        </span>
                      </div>
                    </div>
                  ) : null}
                </div>
              </div>
            ) : null}
          </section>
        </div>
      )}
    </div>
  );
}
