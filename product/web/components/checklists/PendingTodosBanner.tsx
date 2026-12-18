"use client";

import { useEffect, useState } from "react";
import { ListChecks } from "lucide-react";

import { pendingTodos, type PendingTodo } from "@/lib/checklists";

export default function PendingTodosBanner() {
  const [todos, setTodos] = useState<PendingTodo[]>([]);

  useEffect(() => {
    let cancelled = false;
    pendingTodos()
      .then((items) => {
        if (!cancelled) setTodos(items);
      })
      .catch(() => {
        if (!cancelled) setTodos([]);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  if (todos.length === 0) return null;

  return (
    <div className="-mx-4 -mt-2 mb-3 rounded-b-[32px] border-b border-app-accent/40 bg-app-accent-soft px-4 pb-3 pt-2 text-app sm:-mx-6 sm:px-6">
      <div className="mx-auto flex w-full max-w-5xl flex-wrap items-center gap-2">
        <ListChecks aria-hidden className="size-4 text-app-accent-strong" />
        <span className="font-medium text-app-accent-strong">Pending checklists</span>
        {todos.map((todo) => (
          <a
            className="rounded-full bg-app-surface px-3 py-1 text-app-accent-strong ring-1 ring-app-border transition-colors hover:bg-app-hover"
            href={`/product/checklists?run=${todo.run_id}`}
            key={`${todo.run_id}-${todo.next_step_id ?? "next"}`}
          >
            {todo.name} · {todo.pending_steps} left
          </a>
        ))}
      </div>
    </div>
  );
}
