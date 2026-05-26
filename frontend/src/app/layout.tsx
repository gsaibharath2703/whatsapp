import type { Metadata, Viewport } from "next";
import "./globals.css";
import { Providers } from "@/components/providers";

const SITE_URL = process.env.NEXT_PUBLIC_SITE_URL ?? "https://app.your-domain.com";

export const metadata: Metadata = {
  title: {
    default: "IonoraConnect — WhatsApp marketing & shared inbox",
    template: "%s · IonoraConnect",
  },
  description: "Multi-tenant WhatsApp marketing & chat SaaS — campaigns, templates, shared inbox, bot flows, Meta Cloud API, Stripe + Razorpay + PayPal + Paystack + UPI.",
  metadataBase: new URL(SITE_URL),
  openGraph: {
    siteName: "IonoraConnect",
    type: "website",
  },
  robots: {
    index: true,
    follow: true,
  },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#ffffff" },
    { media: "(prefers-color-scheme: dark)", color: "#0a0a0a" },
  ],
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="antialiased">
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
