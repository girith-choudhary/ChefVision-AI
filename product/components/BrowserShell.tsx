export default function BrowserShell({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <main className="h-[100dvh] w-full overflow-hidden">{children}</main>
  );
}
