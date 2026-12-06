export default function BrowserShell({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <main className="min-h-dvh w-full">
      <section className="flex h-dvh w-full flex-col overflow-hidden bg-white/70 shadow-[0_24px_64px_-24px_rgba(16,185,129,0.35)] backdrop-blur-xl">
        {children}
      </section>
    </main>
  );
}
