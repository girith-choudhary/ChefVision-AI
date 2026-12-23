"use client";

import { Camera, FileText, FileUp, Loader2, Upload, X } from "lucide-react";
import { useRef, useState } from "react";
import { ForkSpoon } from "@/components/layout/WorkspaceSidebar";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { apiRequest } from "@/lib/api";

const MAX_FILES = 20;

function formatBytes(bytes: number) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const index = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / 1024 ** index).toFixed(index === 0 ? 0 : 1)} ${units[index]}`;
}

async function readError(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as { detail?: unknown };
    if (typeof payload.detail === "string") return payload.detail;
  } catch {}
  return `Upload failed (${response.status})`;
}

export default function MenuUpload({
  onUploaded,
  parse = true,
}: {
  onUploaded: (menuId?: number) => void;
  parse?: boolean;
}) {
  const cameraInputRef = useRef<HTMLInputElement>(null);
  const filesInputRef = useRef<HTMLInputElement>(null);
  const [pending, setPending] = useState<File[]>([]);
  const [uploadedCount, setUploadedCount] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function addFiles(list: FileList | null) {
    if (!list || list.length === 0) return;
    const remaining = Math.max(0, MAX_FILES - uploadedCount - pending.length);
    if (remaining === 0) {
      setError(`You can upload up to ${MAX_FILES} files.`);
      return;
    }
    const incoming = Array.from(list);
    const accepted = incoming.slice(0, remaining);
    setPending((current) => [...current, ...accepted]);
    setError(
      incoming.length > accepted.length
        ? `You can upload up to ${MAX_FILES} files.`
        : null,
    );
  }

  function removeAt(index: number) {
    setPending((current) => current.filter((_, i) => i !== index));
  }

  async function upload() {
    if (pending.length === 0 || uploading) return;
    setUploading(true);
    setError(null);
    const body = new FormData();
    for (const file of pending) body.append("files", file, file.name);
    try {
      const response = await apiRequest(
        parse ? "/menu/uploads" : "/menu/uploads?parse=false",
        { method: "POST", body },
      );
      if (!response.ok) throw new Error(await readError(response));
      const result = (await response.json()) as {
        menu?: { id?: number };
        recipes?: unknown[];
      };
      if (parse && !result.recipes?.length) {
        setError("No dishes were found in those files.");
        return;
      }
      setUploadedCount((count) => count + pending.length);
      setPending([]);
      onUploaded(typeof result.menu?.id === "number" ? result.menu.id : undefined);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  }

  const totalFiles = uploadedCount + pending.length;
  const atLimit = totalFiles >= MAX_FILES;

  return (
    <div className="flex min-h-full flex-col items-center justify-center gap-4">
      <ForkSpoon className="size-8 text-app-muted" />

      <div className="flex flex-wrap items-center justify-center gap-2">
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button disabled={uploading} type="button" variant="ghost">
              {uploading ? (
                <Loader2 aria-hidden="true" className="animate-spin" />
              ) : (
                <Upload aria-hidden="true" />
              )}
              Upload Menu
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="center">
            <DropdownMenuItem
              disabled={atLimit}
              onSelect={() => cameraInputRef.current?.click()}
            >
              <Camera aria-hidden="true" />
              Take photo
            </DropdownMenuItem>
            <DropdownMenuItem
              disabled={atLimit}
              onSelect={() => filesInputRef.current?.click()}
            >
              <FileUp aria-hidden="true" />
              Choose files
            </DropdownMenuItem>
            {pending.length > 0 ? (
              <>
                <DropdownMenuSeparator />
                <DropdownMenuItem disabled={uploading} onSelect={() => void upload()}>
                  <Upload aria-hidden="true" />
                  Upload {pending.length} file{pending.length === 1 ? "" : "s"}
                </DropdownMenuItem>
              </>
            ) : null}
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

      {pending.length > 0 ? (
        <ul className="w-full max-w-md space-y-2 text-left">
          {pending.map((file, index) => (
            <li
              className="flex items-center gap-3 rounded-lg bg-app-surface px-3 py-2"
              key={`${file.name}-${file.size}-${index}`}
            >
              <FileText aria-hidden="true" className="size-4 shrink-0 text-app-muted" />
              <span className="min-w-0 flex-1 truncate text-sm text-app-fg">
                {file.name}
              </span>
              <span className="shrink-0 text-xs tabular-nums text-app-muted">
                {formatBytes(file.size)}
              </span>
              <button
                aria-label={`Remove ${file.name}`}
                className="inline-flex size-6 shrink-0 cursor-pointer items-center justify-center rounded-md text-app-muted transition-colors hover:bg-app-hover hover:text-app-fg"
                disabled={uploading}
                onClick={() => removeAt(index)}
                type="button"
              >
                <X aria-hidden="true" className="size-3.5" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}

      {error ? <p className="text-sm text-destructive">{error}</p> : null}
      {atLimit && pending.length === 0 ? (
        <p className="text-xs text-app-muted">
          {MAX_FILES} of {MAX_FILES} files uploaded.
        </p>
      ) : null}

      <input
        accept="image/*"
        capture="environment"
        className="hidden"
        multiple
        onChange={(event) => {
          addFiles(event.target.files);
          event.target.value = "";
        }}
        ref={cameraInputRef}
        type="file"
      />
      <input
        accept="image/*,application/pdf"
        className="hidden"
        multiple
        onChange={(event) => {
          addFiles(event.target.files);
          event.target.value = "";
        }}
        ref={filesInputRef}
        type="file"
      />
    </div>
  );
}
