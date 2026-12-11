import type { Metadata, Viewport } from "next";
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
  colorScheme: "light",
  // Must match the app chrome (--color-chrome in globals.css): in regular
  // Safari the page does not paint under the status bar, and Safari tints
  // that strip (and the area behind the home indicator) from theme-color.
  themeColor: "#ecfdf5",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@500;600;700;800&display=swap"
          rel="stylesheet"
        />
      </head>
    <body className="font-sans antialiased">{children}</body>
    </html>
  );
}
