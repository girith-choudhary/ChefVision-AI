import BrandLink from "@/components/layout/BrandLink";
import ThemeToggle from "@/components/layout/ThemeToggle";

export function AuthShell({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-svh flex-col bg-background">
      <div className="fixed top-5 left-5 z-20">
        <BrandLink />
      </div>
      <div className="fixed top-5 right-5 z-20">
        <ThemeToggle />
      </div>
      <main className="flex flex-1 flex-col items-center justify-center gap-6 px-6 pb-10 md:px-10">
        <div className="flex w-full max-w-sm flex-col gap-6">{children}</div>
      </main>
    </div>
  );
}
