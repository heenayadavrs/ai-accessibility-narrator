import type { Metadata, Viewport } from "next";
import "./globals.css";
import { ServiceWorkerRegister } from "@/components/ServiceWorkerRegister";

export const metadata: Metadata = {
  title: "AI Accessibility Narrator",
  description: "Private, local, audio-first visual and web content companion",
  manifest: "/manifest.webmanifest",
  appleWebApp: {
    capable: true,
    title: "Narrator",
  },
};

export const viewport: Viewport = {
  themeColor: "#0f1419",
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <a className="skip-link" href="#main">
          Skip to main content
        </a>
        <ServiceWorkerRegister />
        {children}
      </body>
    </html>
  );
}
