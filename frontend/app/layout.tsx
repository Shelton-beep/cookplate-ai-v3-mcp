export const dynamic='force-dynamic';
import "@fontsource-variable/dm-sans";
import "@fontsource-variable/fraunces";
import "./globals.css";
export const metadata = {
  title: "CookPlate AI",
  description: "Kitchen-first meal planning",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
