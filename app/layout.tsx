import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Resume Structure Visualization",
  description: "PDF rendering and overlay inspection for resume reconstruction debugging.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
