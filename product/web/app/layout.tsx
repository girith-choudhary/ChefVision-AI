import type { Metadata, Viewport } from "next";
import { AuthGate } from "@/components/auth/auth-gate";
import { AuthProvider } from "@/components/auth/auth-provider";
import "./globals.css";

export const metadata: Metadata = {
  title: "ChefVision AI · Back-of-House CRM",
  description:
    "The ChefVision AI back-of-house workspace for supplier intelligence, invoice review, inventory health, and smart purchasing.",
  appleWebApp: {
    capable: true,
    statusBarStyle: "default",
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  // Let the page paint into the status-bar / home-indicator areas when run
  // standalone (added to the Home Screen); safe-area env() insets keep
  // content clear of them. In regular Safari these insets are 0.
  viewportFit: "cover",
  // The app is light-only. Without this, iOS dark mode paints the
  // home-indicator strip / canvas behind the page black (visible when
  // Safari's toolbar collapses while scrolled).
  colorScheme: "light dark",
  // Must match the app chrome (--color-chrome in globals.css): in regular
  // Safari the page does not paint under the status bar, and Safari tints
  // that strip (and the area behind the home indicator) from theme-color.
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ecfdf5" },
    { media: "(prefers-color-scheme: dark)", color: "#000000" },
  ],
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script
          dangerouslySetInnerHTML={{
            __html: `(() => {
              try {
                const stored = localStorage.getItem("theme");
                const isDark = stored ? stored === "dark" : window.matchMedia("(prefers-color-scheme: dark)").matches;
                document.documentElement.classList.toggle("dark", isDark);
                document.documentElement.classList.toggle("light", !isDark);
                document.documentElement.style.colorScheme = isDark ? "dark" : "light";
                const updateThemeColor = () => {
                  document.querySelectorAll('meta[name="theme-color"]').forEach((meta) => {
                    meta.setAttribute("content", isDark ? "#000000" : "#ecfdf5");
                    meta.removeAttribute("media");
                  });
                };
                if (document.readyState === "loading") {
                  document.addEventListener("DOMContentLoaded", updateThemeColor, { once: true });
                } else {
                  updateThemeColor();
                }
              } catch {}
            })();`,
          }}
        />
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,500;0,600;0,700;1,400;1,500&family=Inter:wght@300;400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
    <body className="font-sans antialiased">
      <AuthProvider>
        <AuthGate>{children}</AuthGate>
      </AuthProvider>
    </body>
    </html>
  );
}
