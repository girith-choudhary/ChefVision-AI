"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export default function MarkdownText({ content }: { content: string }) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      components={{
        p: ({ children }) => <p className="leading-6">{children}</p>,
        ul: ({ children }) => <ul className="list-disc space-y-1 pl-5">{children}</ul>,
        ol: ({ children }) => <ol className="list-decimal space-y-1 pl-5">{children}</ol>,
        li: ({ children }) => <li className="leading-6">{children}</li>,
        strong: ({ children }) => <strong className="font-normal text-visual-foreground">{children}</strong>,
        a: ({ children, href }) => (
          <a className="font-normal text-visual-foreground underline" href={href} rel="noreferrer" target="_blank">
            {children}
          </a>
        ),
        code: ({ children }) => (
          <code className="text-app rounded bg-visual-surface px-1 py-0.5 font-normal text-visual-foreground">{children}</code>
        ),
        pre: ({ children }) => (
          <pre className="text-app overflow-x-auto rounded-lg bg-visual-surface p-3 font-normal leading-6 text-visual-foreground">
            {children}
          </pre>
        ),
        table: ({ children }) => (
          <div className="overflow-x-auto">
            <table className="text-app w-full border-collapse font-normal">{children}</table>
          </div>
        ),
        th: ({ children }) => (
          <th className="border border-visual-border bg-visual-surface px-2 py-1.5 text-left font-normal text-visual-foreground">{children}</th>
        ),
        td: ({ children }) => <td className="border border-visual-border px-2 py-1.5 font-normal text-visual-muted">{children}</td>,
      }}
    >
      {content}
    </ReactMarkdown>
  );
}
