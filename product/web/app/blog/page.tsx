import type { Metadata } from "next";
import BlogPage from "@/components/blog/BlogPage";

export const metadata: Metadata = {
  title: "CTX11 · Technical blog",
  description:
    "Field notes from building restaurant agents — architecture, tracing, voice, vision, and operations playbooks.",
};

export default function Page() {
  return <BlogPage />;
}
