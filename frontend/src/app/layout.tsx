import type { Metadata, Viewport } from "next";
import "./globals.css";
import { ServiceWorkerRegister } from "@/components/pwa/ServiceWorkerRegister";
import { Providers } from "./providers";

export const metadata: Metadata = {
  title: { default: "جیرینگ", template: "%s · جیرینگ" },
  description: "دنگ و دفتر دوستانه: هزینه‌ها، تسویه و سفر در یک حلقه",
  manifest: "/manifest.webmanifest",
  icons: { icon: "/icon.svg", apple: "/apple-touch-icon.png" },
  appleWebApp: { capable: true, title: "جیرینگ", statusBarStyle: "black-translucent" },
};
export const viewport: Viewport = { themeColor: "#1a0b3b", width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fa" dir="rtl">
      <body className="antialiased">
        <Providers>{children}</Providers>
        <ServiceWorkerRegister />
      </body>
    </html>
  );
}
