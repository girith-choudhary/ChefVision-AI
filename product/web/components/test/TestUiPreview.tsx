"use client";

import { renderTestUi } from "@/components/test/ui-catalog";

export default function TestUiPreview({ slug }: { slug: string }) {
  return <>{renderTestUi(slug)}</>;
}
