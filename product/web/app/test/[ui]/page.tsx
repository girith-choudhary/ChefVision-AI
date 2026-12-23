import { notFound } from "next/navigation";

import TestUiPreview from "@/components/test/TestUiPreview";
import { findTestUi } from "@/components/test/ui-catalog";

export default async function TestUiPage({
  params,
}: {
  params: Promise<{ ui: string }>;
}) {
  const { ui } = await params;
  if (!findTestUi(ui)) notFound();

  return <TestUiPreview slug={ui} />;
}
