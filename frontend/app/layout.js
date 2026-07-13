import "./globals.css";

export const metadata = {
  title: "Northwind Gadgets Support Agent",
  description: "Ask about orders or policies",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
