import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = {
  title: "ULTRON — Personal AI & Creator Studio",
  description: "ULTRON is an owner-controlled personal AI assistant and creator studio.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="bg-surface-900 text-gray-100 antialiased selection:bg-brand-500/30 selection:text-brand-200">
        {children}
      </body>
    </html>
  );
}
