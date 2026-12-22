import Link from "next/link";
import "./globals.css";

export const metadata = { title: "Prowider Mini" };

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>
        <nav>
          <Link href="/request-service">Request service</Link>
          <Link href="/dashboard">Dashboard</Link>
          <Link href="/test-tools">Test tools</Link>
        </nav>
        <main>{children}</main>
      </body>
    </html>
  );
}
