import type { Metadata } from "next";
import "./globals.css";
export const metadata: Metadata = { title:"NTS | Network Traffic Simulator", description:"Controlled network lab experiment manager" };
export default function RootLayout({children}:{children:React.ReactNode}) {
  return <html lang="en"><body>{children}</body></html>;
}
