import type { Metadata } from "next";
import { Toaster } from "sonner";

import { AppShell } from "@/components/layout/AppShell";

import "./globals.css";

export const metadata: Metadata = {
  title: "NTS · Network Traffic Simulator",
  description: "Lab network traffic simulation management console",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="font-sans antialiased">
        <AppShell>{children}</AppShell>
        <Toaster theme="dark" position="bottom-right" toastOptions={{ style: { background: "#151A21", border: "1px solid #262E38", color: "#E6E9EE" } }} />
      </body>
    </html>
  );
}
