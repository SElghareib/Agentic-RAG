import type { ReactNode } from "react";
import "./globals.css";

export const metadata = {
  title: "Agentic RAG — Knowledge Workspace",
  description: "Private document retrieval with hybrid search, streamed answers, and inspectable source citations.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
