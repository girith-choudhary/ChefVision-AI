import type { Metadata } from "next";
import BlogPostPage from "@/components/blog/BlogPostPage";
import { BLOG_POSTS, getPost } from "@/components/blog/blog-data";

export function generateStaticParams() {
  return BLOG_POSTS.map((post) => ({ slug: post.slug }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const post = getPost(slug);
  if (!post) return { title: "CTX11 · Technical blog" };
  return { title: `CTX11 · ${post.title}`, description: post.excerpt };
}

export default async function Page({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  return <BlogPostPage slug={slug} />;
}
