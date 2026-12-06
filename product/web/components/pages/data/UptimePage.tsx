import { useCallback, useEffect, useMemo, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Activity, Check, ChevronDown, Database, RefreshCw, Search, Sparkles } from "lucide-react";
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuTrigger,
} from "../../ui/dropdown-menu";
import { PageHeader } from "../../shared/ui";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const focusRing =
  "outline-none focus-visible:ring-2 focus-visible:ring-emerald-500/50 focus-visible:ring-offset-2";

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

type ViewMode = "endpoints" | "platform";

type DbStatus = {
  status: "connected" | "disconnected";
  latency_ms: number;
  checked_at: string;
  error?: string;
};

type MethodFilter = "ALL" | "GET" | "POST" | "PUT" | "PATCH" | "DELETE";

const METHOD_STYLES: Record<string, string> = {
  GET: "bg-emerald-50 text-emerald-700 ring-emerald-100",
  POST: "bg-blue-50 text-blue-700 ring-blue-100",
  PUT: "bg-amber-50 text-amber-700 ring-amber-100",
  PATCH: "bg-violet-50 text-violet-700 ring-violet-100",
  DELETE: "bg-rose-50 text-rose-700 ring-rose-100",
};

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

function Metric({ label, value, tone = "text-slate-900" }: { label: string; value: string; tone?: string }) {
  return (
    <div className="min-w-0 rounded-xl border border-slate-100 bg-white px-3 py-2.5">
      <p className="truncate text-xs font-semibold text-slate-500">{label}</p>
      <p className={`mt-0.5 truncate font-display text-sm font-bold ${tone}`}>{value}</p>
    </div>
  );
}

export default function UptimePage({ hideHeader = false }: { hideHeader?: boolean } = {}) {
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [view, setView] = useState<ViewMode>("endpoints");
  const [loading, setLoading] = useState(true);
  const [dbStatus, setDbStatus] = useState<DbStatus | null>(null);
  const [dbStatusLoading, setDbStatusLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [method, setMethod] = useState<MethodFilter>("ALL");
  const [selectedGroup, setSelectedGroup] = useState("All groups");
  const [selectedTables, setSelectedTables] = useState<string[]>([]);
  const [expandedEndpointId, setExpandedEndpointId] = useState<string | null>(null);

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_URL}/system/endpoints`);
      if (!res.ok) throw new Error(`API responded ${res.status}`);
      setCatalog(await res.json());
    } catch {
      setError("Can't reach the API. Start it with uvicorn app.main:app --reload.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  const loadDbStatus = useCallback(async () => {
    setDbStatusLoading(true);
    try {
      const res = await fetch(`${API_URL}/system/db-status`);
      if (!res.ok) throw new Error(`API responded ${res.status}`);
      setDbStatus(await res.json());
    } catch {
      setDbStatus({
        status: "disconnected",
        latency_ms: 0,
        checked_at: new Date().toISOString(),
        error: "Can't reach the database status API.",
      });
    } finally {
      setDbStatusLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadDbStatus();
  }, [loadDbStatus]);

  const groups = useMemo(() => {
    if (!catalog) return ["All groups"];
    return ["All groups", ...Array.from(new Set(catalog.endpoints.map((endpoint) => endpoint.group))).sort()];
  }, [catalog]);

  const filteredEndpoints = useMemo(() => {
    const query = search.trim().toLowerCase();
    return (catalog?.endpoints ?? []).filter((endpoint) => {
      const matchesSearch = !query || [
        endpoint.path,
        endpoint.summary,
        endpoint.group,
        ...endpoint.db_tables,
      ].some((value) => value.toLowerCase().includes(query));
      const matchesMethod = method === "ALL" || endpoint.method === method;
      const matchesGroup = selectedGroup === "All groups" || endpoint.group === selectedGroup;
      const matchesTable = selectedTables.length === 0 || selectedTables.some((table) => endpoint.db_tables.includes(table));
      return matchesSearch && matchesMethod && matchesGroup && matchesTable;
    });
  }, [catalog, method, search, selectedGroup, selectedTables]);

  const groupedEndpoints = useMemo(() => {
    const map = new Map<string, PlatformEndpoint[]>();
    filteredEndpoints.forEach((endpoint) => {
      map.set(endpoint.group, [...(map.get(endpoint.group) ?? []), endpoint]);
    });
    return Array.from(map.entries()).sort(([a], [b]) => a.localeCompare(b));
  }, [filteredEndpoints]);

  const toggleTable = (table: string) => {
    setSelectedTables((current) => current.includes(table)
      ? current.filter((value) => value !== table)
      : [...current, table]);
  };

  const writeEndpoints = (catalog?.endpoints ?? []).filter((endpoint) =>
    ["POST", "PUT", "PATCH", "DELETE"].includes(endpoint.method),
  ).length;
  const mcpTools = (catalog?.endpoints ?? []).filter((endpoint) => endpoint.mcp.exposed).length;
  const riskEndpoints = (catalog?.endpoints ?? []).filter((endpoint) =>
    endpoint.status_codes.some((code) => code >= 500),
  ).length;
  const dbConnected = dbStatus?.status === "connected";

  const refreshAll = () => {
    void loadCatalog();
    void loadDbStatus();
  };

  const renderEndpointDetails = (activeEndpoint: PlatformEndpoint) => (
    <div className="space-y-6 p-5">
      <div className="flex items-center gap-6 overflow-x-auto whitespace-nowrap">
        {[
          ["Group", activeEndpoint.group],
          ["CRUD", activeEndpoint.crud],
          ["Request", activeEndpoint.request_schema.join(", ") || "None"],
          ["Response", activeEndpoint.response_schema.join(", ") || "Inline"],
          ["Status codes", activeEndpoint.status_codes.join(", ")],
          ["Deprecation", activeEndpoint.deprecated ? "Deprecated" : "Active"],
        ].map(([label, value]) => (
          <div key={label} className="flex shrink-0 flex-col">
            <span className="text-xs font-bold uppercase tracking-wide text-slate-500">{label}</span>
            <span className="mt-0.5 text-[11px] font-semibold text-slate-800">{value}</span>
          </div>
        ))}
      </div>

      {activeEndpoint.parameters.length ? (
        <div>
          <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">Parameters & inputs</h4>
          <div className="mt-2 space-y-3">
            {activeEndpoint.parameters.map((parameter) => (
              <div key={`${parameter.in}-${parameter.name}`}>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-sm font-semibold text-slate-900">{parameter.name}</span>
                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-slate-500">{parameter.in}</span>
                  {parameter.required ? <span className="text-[10px] font-bold uppercase text-rose-500">required</span> : null}
                </div>
                <p className="mt-1 font-mono text-xs text-slate-500">{schemaLabel(parameter.schema)}</p>
                {parameter.description ? <p className="mt-1 text-xs text-slate-600">{parameter.description}</p> : null}
              </div>
            ))}
          </div>
        </div>
      ) : null}

      {activeEndpoint.db_tables.length ? (
        <div>
          <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">Database interactions</h4>
          <div className="mt-2 flex flex-wrap gap-2">
            {activeEndpoint.db_tables.map((table) => (
              <span key={table} className="font-mono text-xs text-slate-700">
                {table}
              </span>
            ))}
          </div>
        </div>
      ) : null}

      {activeEndpoint.mcp.exposed ? (
        <div>
          <h4 className="text-xs font-bold uppercase tracking-wide text-slate-500">MCP exposure</h4>
          <div className="mt-2 flex items-center gap-2">
            <>
              <Check className="size-4 text-emerald-600" />
              <span className="font-mono text-sm font-semibold text-slate-900">{activeEndpoint.mcp.tool_name ?? activeEndpoint.id}</span>
              <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold uppercase text-slate-500">
                {activeEndpoint.mcp.read_only ? "Read-only" : "Write"}
              </span>
            </>
          </div>
        </div>
      ) : null}
    </div>
  );

  return (
    <div className="space-y-5">
      {!hideHeader ? (
        <PageHeader
          title="Uptime"
        action={
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={refreshAll}
              className={`inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 ${focusRing}`}
            >
              <RefreshCw className="size-3.5" />
              Refresh
            </button>
          </div>
        }
        />
      ) : null}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Metric label="Endpoints" value={catalog ? String(catalog.total_endpoints) : "—"} />
        <Metric label="Write routes" value={writeEndpoints ? String(writeEndpoints) : "—"} />
        <Metric label="MCP tools" value={catalog ? String(mcpTools) : "—"} />
        <Metric
          label="Database"
          value={dbStatusLoading ? "Checking" : dbConnected ? "Connected" : "Attention"}
          tone={dbConnected ? "text-emerald-700" : dbStatus ? "text-rose-700" : "text-slate-900"}
        />
      </div>

      <div className="flex h-10 w-fit items-center rounded-xl bg-slate-100 p-1">
        <button
          type="button"
          onClick={() => setView("endpoints")}
          className={`inline-flex h-8 items-center gap-1.5 rounded-lg px-3 text-xs font-semibold transition-colors ${focusRing} ${
            view === "endpoints" ? "bg-white text-slate-900 shadow-xs" : "text-slate-500 hover:text-slate-700"
          }`}
        >
          <Activity className="size-3.5" />
          Endpoints
        </button>
        <button
          type="button"
          onClick={() => setView("platform")}
          className={`inline-flex h-8 items-center rounded-lg px-3 text-xs font-semibold transition-colors ${focusRing} ${
            view === "platform" ? "bg-white text-slate-900 shadow-xs" : "text-slate-500 hover:text-slate-700"
          }`}
        >
          Platform
        </button>
      </div>

      {view === "platform" ? (
        <div className="rounded-2xl border border-slate-100 bg-white p-5">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
            <div className="flex items-start gap-3">
              <span className={`flex size-10 shrink-0 items-center justify-center rounded-xl ${
                dbStatus?.status === "connected"
                  ? "bg-emerald-50 text-emerald-600"
                  : dbStatus?.status === "disconnected"
                    ? "bg-rose-50 text-rose-600"
                    : "bg-slate-50 text-slate-400"
              }`}>
                <Database className="size-5" />
              </span>
              <div>
                <h2 className="font-display text-sm font-bold text-slate-900">Database connection</h2>
                <p className="mt-1 text-xs text-slate-500">
                  {dbStatusLoading
                    ? "Checking connection…"
                    : dbStatus?.status === "connected"
                      ? "The API can reach PostgreSQL."
                      : dbStatus?.error ?? "Connection status is not available."}
                </p>
              </div>
            </div>

            <button
              type="button"
              onClick={() => void loadDbStatus()}
              disabled={dbStatusLoading}
              className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 transition-colors hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw className={`size-3.5 ${dbStatusLoading ? "motion-safe:animate-spin" : ""}`} />
              Check status
            </button>
          </div>

          <div className="mt-4 grid gap-4 sm:grid-cols-3">
            {[
              {
                label: "Status",
                value: dbStatusLoading ? "Checking" : dbStatus?.status === "connected" ? "Connected" : dbStatus?.status === "disconnected" ? "Disconnected" : "Unknown",
              },
              { label: "Latency", value: dbStatus ? `${dbStatus.latency_ms} ms` : "—" },
              { label: "Last checked", value: dbStatus ? new Date(dbStatus.checked_at).toLocaleTimeString() : "—" },
            ].map((item) => (
              <div key={item.label} className="rounded-xl bg-slate-50 px-4 py-3">
                <p className="text-[11px] font-bold uppercase tracking-wide text-slate-400">{item.label}</p>
                <p className="mt-1 text-sm font-semibold text-slate-900">{item.value}</p>
              </div>
            ))}
          </div>

          <div className="mt-3">
            <Metric label="5xx routes" value={String(riskEndpoints)} tone={riskEndpoints ? "text-rose-700" : "text-slate-900"} />
          </div>
        </div>
      ) : (
        <>
      {error ? (
        <div className="rounded-xl border border-rose-100 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>
      ) : null}

      <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
        <div className="relative lg:w-80">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-slate-400" />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search paths, operations, tables…"
            className={`h-10 w-full rounded-xl border border-slate-200 bg-white pl-9 pr-3 text-sm text-slate-800 outline-none transition-colors placeholder:text-slate-400 focus:border-emerald-500 ${focusRing}`}
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex h-10 items-center rounded-xl bg-slate-100 p-1">
            {(["ALL", "GET", "POST", "PUT", "PATCH", "DELETE"] as MethodFilter[]).map((value) => (
              <button
                key={value}
                type="button"
                onClick={() => setMethod(value)}
                className={`h-8 rounded-lg px-2.5 text-xs font-semibold transition-colors ${focusRing} ${
                  method === value ? "bg-white text-slate-900 shadow-xs" : "text-slate-500 hover:text-slate-700"
                }`}
              >
                {value === "ALL" ? "All" : value}
              </button>
            ))}
          </div>

          <DropdownMenu>
            <DropdownMenuTrigger className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 outline-none transition-colors hover:bg-slate-50">
              {selectedGroup}
              <ChevronDown className="size-3.5 text-slate-400" />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start" className="max-h-64 min-w-[190px] overflow-y-auto rounded-xl border-slate-100 bg-white p-1.5">
              {groups.map((group) => (
                <DropdownMenuCheckboxItem
                  key={group}
                  checked={selectedGroup === group}
                  onSelect={() => setSelectedGroup(group)}
                  className="rounded-lg text-sm text-slate-700 data-[highlighted]:bg-slate-50"
                >
                  {group}
                </DropdownMenuCheckboxItem>
              ))}
            </DropdownMenuContent>
          </DropdownMenu>

          <DropdownMenu>
            <DropdownMenuTrigger className="inline-flex h-10 items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-700 outline-none transition-colors hover:bg-slate-50">
              <Database className="size-3.5 text-slate-400" />
              Tables {selectedTables.length ? `(${selectedTables.length})` : ""}
              <ChevronDown className="size-3.5 text-slate-400" />
            </DropdownMenuTrigger>
            <DropdownMenuContent align="start" className="max-h-64 min-w-[230px] overflow-y-auto rounded-xl border-slate-100 bg-white p-1.5">
              {catalog?.tables.length ? catalog.tables.map((table) => (
                <DropdownMenuCheckboxItem
                  key={table}
                  checked={selectedTables.includes(table)}
                  onSelect={() => toggleTable(table)}
                  className="rounded-lg font-mono text-xs text-slate-700 data-[highlighted]:bg-slate-50"
                >
                  {table}
                </DropdownMenuCheckboxItem>
              )) : (
                <p className="px-3 py-3 text-xs text-slate-500">No table mappings declared yet.</p>
              )}
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </div>

      {loading ? (
        <p className="text-sm text-slate-500">Loading endpoint catalog…</p>
      ) : groupedEndpoints.length === 0 ? (
        <div className="rounded-2xl border border-slate-100 bg-white p-8 text-center text-sm text-slate-500">
          No endpoints match these filters.
        </div>
      ) : (
        <div className="space-y-7">
          {groupedEndpoints.map(([group, endpoints]) => (
            <section key={group} className="space-y-3">
              <div className="flex items-center gap-3">
                <h2 className="font-display text-sm font-bold capitalize text-slate-900">{group}</h2>
                <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-bold text-slate-500">{endpoints.length}</span>
                <div className="h-px flex-1 bg-slate-100" />
              </div>
              <div className="overflow-hidden rounded-2xl border border-slate-100 bg-white">
                {endpoints.map((endpoint, index) => {
                  const expanded = expandedEndpointId === endpoint.id;
                  return (
                    <div key={endpoint.id} className={index ? "border-t border-slate-100" : ""}>
                      <button
                        type="button"
                        aria-expanded={expanded}
                        onClick={() => setExpandedEndpointId(expanded ? null : endpoint.id)}
                        className={`flex w-full items-center gap-4 px-4 py-3.5 text-left transition-colors hover:bg-slate-50 ${focusRing} ${
                          expanded ? "bg-slate-50/70" : ""
                        }`}
                      >
                        <span className={`w-16 shrink-0 rounded-md px-2 py-1 text-center text-[10px] font-bold ring-1 ${METHOD_STYLES[endpoint.method]}`}>
                          {endpoint.method}
                        </span>
                        <div className="min-w-0 flex-1">
                          <p className="truncate font-mono text-sm font-medium text-slate-900">{endpoint.path}</p>
                          <p className="mt-0.5 truncate text-xs text-slate-500">{endpoint.summary || "No summary"}</p>
                        </div>
                        <div className="hidden shrink-0 items-center gap-1.5 sm:flex">
                          {endpoint.mcp.exposed ? (
                            <span className="inline-flex items-center rounded-md bg-violet-50 px-1.5 py-0.5 text-[10px] font-semibold text-violet-700">
                              <Sparkles className="mr-1 size-3" />
                              MCP
                            </span>
                          ) : null}
                          {endpoint.db_tables.slice(0, 2).map((table) => (
                            <span key={table} className="rounded-md bg-slate-50 px-1.5 py-0.5 font-mono text-[10px] text-slate-500">
                              {table}
                            </span>
                          ))}
                          {endpoint.status_codes.some((code) => code >= 500) ? (
                            <span className="rounded-md bg-rose-50 px-1.5 py-0.5 text-[10px] font-semibold text-rose-700">5xx</span>
                          ) : null}
                        </div>
                        <ChevronDown className={`size-4 shrink-0 text-slate-400 transition-transform duration-200 ${expanded ? "rotate-180" : ""}`} />
                      </button>

                      <AnimatePresence initial={false}>
                        {expanded ? (
                          <motion.div
                            key="details"
                            initial={{ height: 0, opacity: 0 }}
                            animate={{ height: "auto", opacity: 1 }}
                            exit={{ height: 0, opacity: 0 }}
                            transition={{ duration: 0.22, ease: [0.23, 1, 0.32, 1] }}
                            className="overflow-hidden bg-white"
                          >
                            {renderEndpointDetails(endpoint)}
                          </motion.div>
                        ) : null}
                      </AnimatePresence>
                    </div>
                  );
                })}
              </div>
            </section>
          ))}
        </div>
      )}
        </>
      )}

    </div>
  );
}
