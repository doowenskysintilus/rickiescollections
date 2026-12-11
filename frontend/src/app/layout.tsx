import "@fontsource-variable/bricolage-grotesque";
import "@fontsource-variable/figtree";
import type { Metadata, Viewport } from "next";

import { SiteFooter } from "@/components/layout/site-footer";
import { SiteHeader } from "@/components/layout/site-header";
import { getStorefrontSeller } from "@/services/seller";
import { getCart, getMe } from "@/services/session";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "Rickie Collection", template: "%s | Rickie Collection" },
  description: "Cheveux, perruques et soins capillaires, au Canada et aux États-Unis.",
};

export const viewport: Viewport = { themeColor: "#ffffff" };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const [me, cart, seller] = await Promise.all([getMe(), getCart(), getStorefrontSeller()]);
  const permissions = me?.permissions ?? [];
  const adminHome = permissions.includes("users.manage")
    ? "/admin/utilisateurs"
    : permissions.includes("pricing.manage")
      ? "/admin/promos"
      : null;

  return (
    <html lang="fr">
      {/* Browser extensions (e.g. Grammarly) add attributes to <body>. */}
      <body className="flex min-h-screen flex-col antialiased" suppressHydrationWarning>
        <a
          href="#contenu"
          className="btn btn-primary fixed left-3 top-3 z-50 -translate-y-24 focus-visible:translate-y-0"
        >
          Aller au contenu
        </a>
        {seller && (
          <p className="bg-ebene px-5 py-2 text-center text-sm text-white">
            Boutique recommandée par{" "}
            <strong translate="no" className="text-or">
              {seller.display_name}
            </strong>
          </p>
        )}
        <SiteHeader signedIn={me !== null} cartCount={cart?.count ?? 0} adminHome={adminHome} />
        <main id="contenu" className="container-page flex-1 py-8 md:py-10">
          {children}
        </main>
        <SiteFooter />
      </body>
    </html>
  );
}
