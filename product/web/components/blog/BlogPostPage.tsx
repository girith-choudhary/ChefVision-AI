import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, ArrowUpRight } from "lucide-react";
import LandingShell, { GridNodes } from "@/components/landing/LandingShell";
import { BLOG_POSTS, formatPostDate, getPost, type BlogBlock } from "./blog-data";

function initials(name: string) {
  return name
    .split(" ")
    .map((part) => part[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

function BlogBlockView({ block }: { block: BlogBlock }) {
  switch (block.type) {
    case "h2":
      return (
        <h2 className="mt-4 text-[clamp(1.5rem,2.2vw,1.875rem)] font-normal leading-[1.2] tracking-[-0.025em] text-[color:var(--l-fg)]">
          {block.text}
        </h2>
      );
    case "list":
      return (
        <ul className="flex flex-col gap-2.5">
          {block.items.map((item) => (
            <li
              className="flex gap-3 text-[16px] leading-[1.6] text-[color:var(--l-muted)]"
              key={item}
            >
              <span
                aria-hidden="true"
                className="mt-[9px] size-1.5 shrink-0 rounded-full bg-[color:var(--l-accent)]"
              />
              {item}
            </li>
          ))}
        </ul>
      );
    case "quote":
      return (
        <blockquote className="border-l-2 border-[color:var(--l-accent)] pl-4 text-[17px] leading-[1.5] text-[color:var(--l-fg)]">
          {block.text}
        </blockquote>
      );
    case "code":
      return (
        <div className="overflow-hidden rounded-[12px] border border-[color:var(--l-border)] bg-[color:var(--l-surface)]">
          <div className="border-b border-[color:var(--l-border)] px-4 py-2 text-[11px] font-medium uppercase tracking-[0.12em] text-[color:var(--l-subtle)]">
            {block.language}
          </div>
          <pre className="overflow-x-auto p-4 text-[13px] leading-[1.6] text-[color:var(--l-fg)]">
            <code>{block.code}</code>
          </pre>
        </div>
      );
    default:
      return (
        <p className="text-[16px] leading-[1.65] text-[color:var(--l-muted)]">{block.text}</p>
      );
  }
}

export default function BlogPostPage({ slug }: { slug: string }) {
  const post = getPost(slug);
  if (!post) notFound();

  const more = BLOG_POSTS.filter((item) => item.slug !== post.slug).slice(0, 3);

  return (
    <LandingShell>
      <article>
        <header className="relative border-b border-[color:var(--l-border)] bg-[color:var(--l-surface)] px-4 py-12 sm:px-8 lg:px-10 lg:py-16">
          <GridNodes />
          <div className="mx-auto max-w-[760px]">
            <Link
              className="inline-flex items-center gap-1.5 text-[13px] font-medium text-[color:var(--l-muted)] transition-colors duration-150 hover:text-[color:var(--l-fg)]"
              href="/blog"
            >
              <ArrowLeft className="size-3.5" />
              All articles
            </Link>

            <div className="mt-8 flex flex-wrap items-center gap-3 text-[12px] text-[color:var(--l-subtle)]">
              <span className="rounded-[6px] border border-[color:var(--l-border)] bg-[color:var(--l-bg)] px-2.5 py-1 font-medium text-[color:var(--l-fg)]">
                {post.category}
              </span>
              <span>{formatPostDate(post.date)}</span>
              <span>·</span>
              <span>{post.readTime}</span>
            </div>

            <h1 className="mt-4 text-[clamp(2.25rem,4vw,3.25rem)] font-light leading-[1.05] tracking-[-0.04em] text-[color:var(--l-fg)]">
              {post.title}
            </h1>
            <p className="mt-5 text-[17px] leading-[1.5] text-[color:var(--l-muted)]">
              {post.excerpt}
            </p>

            <div className="mt-8 flex items-center gap-3">
              <span className="flex size-10 items-center justify-center rounded-full bg-[color:var(--l-accent)] text-[13px] font-semibold text-[color:var(--l-on-accent)]">
                {initials(post.author.name)}
              </span>
              <div>
                <p className="text-[14px] font-medium text-[color:var(--l-fg)]">{post.author.name}</p>
                <p className="text-[12px] text-[color:var(--l-subtle)]">{post.author.role}</p>
              </div>
            </div>
          </div>
        </header>

        <div className="border-b border-[color:var(--l-border)] bg-[color:var(--l-bg)] px-4 py-12 sm:px-8 lg:px-10 lg:py-16">
          <div className="mx-auto flex max-w-[760px] flex-col gap-5">
            {post.content.map((block, index) => (
              <BlogBlockView block={block} key={index} />
            ))}
          </div>
        </div>
      </article>

      <section className="relative border-b border-[color:var(--l-border)] bg-[color:var(--l-bg)] px-4 py-12 sm:px-8 lg:px-10">
        <GridNodes />
        <h2 className="text-[clamp(1.5rem,2.2vw,2rem)] font-normal leading-[1.15] tracking-[-0.025em] text-[color:var(--l-fg)]">
          More articles
        </h2>
        <div className="mt-8 grid grid-cols-1 gap-3 md:grid-cols-3">
          {more.map((item) => (
            <Link
              className="group flex flex-col rounded-[12px] border border-[color:var(--l-border)] bg-[color:var(--l-bg)] p-6 transition-colors duration-150 hover:bg-[color:var(--l-surface)]"
              href={`/blog/${item.slug}`}
              key={item.slug}
            >
              <div className="flex items-center justify-between gap-2 text-[12px] text-[color:var(--l-subtle)]">
                <span className="font-medium text-[color:var(--l-accent)]">{item.category}</span>
                <span>{item.readTime}</span>
              </div>
              <h3 className="mt-4 text-[17px] font-medium leading-[1.3] tracking-[-0.015em] text-[color:var(--l-fg)]">
                {item.title}
              </h3>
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
