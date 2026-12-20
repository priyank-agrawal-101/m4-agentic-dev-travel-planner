import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Dubai, at your pace · AI Travel Planner",
  description:
    "A practical Dubai itinerary for your interests and party budget, with reviewed sources and clear estimates.",
};
export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <a className="skip" href="#trip-brief">
          Skip to trip brief
        </a>
        {children}
      </body>
    </html>
  );
}
