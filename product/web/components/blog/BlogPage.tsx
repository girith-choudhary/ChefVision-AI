import Link from "next/link";
import { ArrowUpRight } from "lucide-react";
import LandingShell, { GridNodes } from "@/components/landing/LandingShell";
import { BLOG_POSTS, formatPostDate } from "./blog-data";

export default function BlogPage() {
  const [featured, ...rest] = BLOG_POSTS;

  return (
    <LandingShell>
      {/* Header */}
      <section className="relative border-b border-[color:var(--l-border)] bg-[color:var(--l-surface)] px-4 py-14 sm:px-8 lg:px-10 lg:py-20">
        <GridNodes />
        <div className="max-w-[720px]">
          <p className="text-[12px] font-medium uppercase tracking-[0.14em] text-[color:var(--l-accent)]">
            Technical blog
          </p>
          <h1 className="mt-3 text-[clamp(2.5rem,4.5vw,3.5rem)] font-light leading-[1.05] tracking-[-0.04em] text-[color:var(--l-fg)]">
            Notes from the agent control pane
          </h1>
          <p className="mt-5 max-w-[58ch] text-[16px] leading-[1.5] text-[color:var(--l-muted)]">
            Field notes from building restaurant agents — architecture, tracing, voice, vision,
            and the operations playbooks behind them.
          </p>
        </div>
      </section>

      {/* Featured article */}
      <section className="relative border-b border-[color:var(--l-border)] bg-[color:var(--l-bg)] px-4 py-8 sm:px-8 lg:px-10">
        <Link
          className="group flex flex-col gap-6 rounded-[12px] border border-[color:var(--l-border)] bg-[color:var(--l-bg)] p-6 transition-colors duration-150 hover:bg-[color:var(--l-surface)] sm:p-8 lg:flex-row lg:items-end lg:justify-between"
          href={`/blog/${featured.slug}`}
        >
          <div className="max-w-[640px]">
            <div className="flex flex-wrap items-center gap-3 text-[12px] text-[color:var(--l-subtle)]">
              <span className="rounded-[6px] border border-[color:var(--l-border)] bg-[color:var(--l-bg)] px-2.5 py-1 font-medium text-[color:var(--l-fg)]">
                {featured.category}
              </span>
              <span>{formatPostDate(featured.date)}</span>
              <span>·</span>
              <span>{featured.readTime}</span>
            </div>
            <h2 className="mt-4 text-[clamp(1.75rem,2.6vw,2.25rem)] font-normal leading-[1.15] tracking-[-0.025em] text-[color:var(--l-fg)]">
              {featured.title}
            </h2>
            <p className="mt-3 text-[15px] leading-[1.55] text-[color:var(--l-muted)]">
              {featured.excerpt}
            </p>
          </div>
          <span className="inline-flex h-10 shrink-0 items-center gap-2 rounded-[8px] bg-[color:var(--l-accent)] px-4 text-[14px] font-medium text-[color:var(--l-on-accent)] transition-colors duration-150 group-hover:bg-[color:var(--l-accent-strong)]">
            Read article
            <ArrowUpRight className="size-4" />
          </span>
        </Link>
      </section>

      {/* All articles */}
      <section className="relative border-b border-[color:var(--l-border)] bg-[color:var(--l-bg)] px-4 py-12 sm:px-8 lg:px-10 lg:py-16">
        <GridNodes />
        <h2 className="text-[clamp(1.5rem,2.2vw,2rem)] font-normal leading-[1.15] tracking-[-0.025em] text-[color:var(--l-fg)]">
          Latest articles
        </h2>
        <div className="mt-8 grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {rest.map((post) => (
            <Link
              className="group flex flex-col rounded-[12px] border border-[color:var(--l-border)] bg-[color:var(--l-bg)] p-6 transition-colors duration-150 hover:bg-[color:var(--l-surface)]"
              href={`/blog/${post.slug}`}
              key={post.slug}
            >
              <div className="flex items-center justify-between gap-2 text-[12px] text-[color:var(--l-subtle)]">
                <span className="font-medium text-[color:var(--l-accent)]">{post.category}</span>
                <span>{post.readTime}</span>
              </div>
              <h3 className="mt-4 text-[17px] font-medium leading-[1.3] tracking-[-0.015em] text-[color:var(--l-fg)]">
                {post.title}
              </h3>
              <p className="mt-2 flex-1 text-[14px] leading-[1.55] text-[color:var(--l-muted)]">
                {post.excerpt}
              </p>
              <span className="mt-5 inline-flex items-center gap-1.5 text-[13px] font-medium text-[color:var(--l-fg)]">
                Read article
                <ArrowUpRight className="size-3.5" />
              </span>
            </Link>
          ))}
        </div>
      </section>
    </LandingShell>
  );
}
