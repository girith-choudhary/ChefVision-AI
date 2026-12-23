import TestBoundary from "@/components/test/TestBoundary";
import TestShell from "@/components/test/TestShell";

export default function TestLayout({ children }: { children: React.ReactNode }) {
  return (
    <TestBoundary>
      <TestShell>{children}</TestShell>
    </TestBoundary>
  );
}
