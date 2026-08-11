import "./globals.css";

export const metadata = {
  title: "AI News Dashboard",
  description: "Live search and recent automated AI news runs.",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
