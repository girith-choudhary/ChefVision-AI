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
        strong: ({ children }) => <strong className="font-normal text-black">{children}</strong>,
        a: ({ children, href }) => (
          <a className="font-normal text-black underline" href={href} rel="noreferrer" target="_blank">
            {children}
          </a>
        ),
        code: ({ children }) => (
          <code className="text-app rounded bg-slate-100 px-1 py-0.5 font-normal text-black">{children}</code>
        ),
        pre: ({ children }) => (
          <pre className="text-app overflow-x-auto rounded-lg bg-slate-100 p-3 font-normal leading-6 text-black">
            {children}
          </pre>
        ),
        table: ({ children }) => (
          <div className="overflow-x-auto">
            <table className="text-app w-full border-collapse font-normal">{children}</table>
          </div>
        ),
        th: ({ children }) => (
          <th className="border border-slate-200 bg-slate-50 px-2 py-1.5 text-left font-normal text-black">{children}</th>
        ),
        td: ({ children }) => <td className="border border-slate-200 px-2 py-1.5 font-normal text-black">{children}</td>,
      }}
    >
      {content}
    </ReactMarkdown>
  );
}
