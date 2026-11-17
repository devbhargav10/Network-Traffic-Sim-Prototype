import type { Metadata } from "next";
import "./globals.css";
import "./detection-demo.css";

export const metadata: Metadata = {
  title: "NDR Lab | Device Traffic Simulator",
  description: "Configure bounded TCP and HTTP checks for authorized private LAN devices.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body>{children}</body></html>;
}
