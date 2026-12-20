import "@fontsource-variable/bricolage-grotesque";
import "@fontsource-variable/figtree";
import type { Metadata, Viewport } from "next";
import { headers } from "next/headers";

import { SiteFooter } from "@/components/layout/site-footer";
import { VisitBeacon } from "@/components/layout/visit-beacon";
import { SiteHeader } from "@/components/layout/site-header";
import { LocaleProvider } from "@/lib/i18n/client";
import { PATH_HEADER } from "@/lib/i18n/core";
import { getT } from "@/lib/i18n/server";
import { SITE, alternates, sharing } from "@/lib/seo";
import { getStorefrontSeller } from "@/services/seller";
import { getCart, getMe } from "@/services/session";

import "./globals.css";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  const path = (await headers()).get(PATH_HEADER);
  return {
    metadataBase: new URL(SITE),
    title: { default: "Rickie Collection", template: "%s | Rickie Collection" },
    description: t("Cheveux, perruques et soins capillaires, au Canada et aux États-Unis."),
    ...(path && { alternates: alternates(t.locale, path), openGraph: sharing(t.locale, path) }),
  };
}

export const viewport: Viewport = { themeColor: "#ffffff" };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const t = await getT();
  const [me, cart, seller] = await Promise.all([getMe(), getCart(), getStorefrontSeller()]);
  const permissions = me?.permissions ?? [];
  const adminHome = permissions.includes("users.manage")
    ? "/admin/utilisateurs"
    : permissions.includes("pricing.manage")
      ? "/admin/promos"
      : null;

  return (
    <html lang={t.locale}>
      {/* Browser extensions (e.g. Grammarly) add attributes to <body>. */}
      <body className="flex min-h-screen flex-col antialiased" suppressHydrationWarning>
        <LocaleProvider locale={t.locale}>
        {!adminHome && <VisitBeacon />}
        <a
          href="#contenu"
          className="btn btn-primary fixed left-3 top-3 z-50 -translate-y-24 focus-visible:translate-y-0"
        >
          {t("Aller au contenu")}
        </a>
        {seller && (
          <p className="bg-ebene px-5 py-2 text-center text-sm text-white">
            {t("Boutique recommandée par")}{" "}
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
        </LocaleProvider>
      </body>
    </html>
  );
}
