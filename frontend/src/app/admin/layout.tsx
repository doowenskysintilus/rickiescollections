import { AdminTabs, type AdminGroup, type AdminLink } from "@/components/admin/admin-tabs";
import { requireUser } from "@/services/session";
import { PRODUCT_TYPES } from "@/types/catalog";

type Entry = AdminLink & { permission: string };

export default async function AdminLayout({ children }: { children: React.ReactNode }) {
  const me = await requireUser();
  const allowed = (entries: Entry[]): AdminLink[] =>
    entries
      .filter((e) => me.permissions.includes(e.permission))
      .map(({ href, label }) => ({ href, label }));
  const group = (label: string, entries: Entry[]): AdminGroup[] => {
    const items = allowed(entries);
    return items.length ? [{ label, items }] : [];
  };

  const links: (AdminLink | AdminGroup)[] = [
    ...group("Statistiques", [
      { href: "/admin/statistiques", label: "Tout", permission: "orders.manage" },
      { href: "/admin/parfums", label: "Parfums", permission: "orders.manage" },
      { href: "/admin/mode", label: "Mode", permission: "orders.manage" },
    ]),
    ...allowed([{ href: "/admin/commandes", label: "Commandes", permission: "orders.manage" }]),
    ...group("Articles", [
      { href: "/admin/produits", label: "Tous", permission: "catalog.write" },
      ...Object.entries(PRODUCT_TYPES).map(([type, label]) => ({
        href: `/admin/produits?type=${type}`,
        label,
        permission: "catalog.write",
      })),
    ]),
    ...group("Catalogue", [
      { href: "/admin/ensembles", label: "Ensembles", permission: "catalog.write" },
      { href: "/admin/collections", label: "Collections", permission: "catalog.write" },
      { href: "/admin/guides-tailles", label: "Guides des tailles", permission: "catalog.write" },
      {
        href: "/admin/conditions-retour",
        label: "Conditions de retour",
        permission: "catalog.write",
      },
      { href: "/admin/avis", label: "Avis", permission: "catalog.write" },
    ]),
    ...group("Prix et promos", [
      { href: "/admin/prix", label: "Prix", permission: "pricing.manage" },
      { href: "/admin/promos", label: "Promos", permission: "pricing.manage" },
    ]),
    ...group("Partenaires", [
      { href: "/admin/fournisseurs", label: "Fournisseurs", permission: "suppliers.manage" },
      { href: "/admin/marques", label: "Marques", permission: "brands.authorize" },
      { href: "/admin/vendeurs", label: "Vendeurs", permission: "sellers.manage" },
      { href: "/admin/classes", label: "Classes", permission: "sellers.manage" },
      { href: "/admin/recompenses", label: "Récompenses", permission: "sellers.manage" },
      { href: "/admin/versements", label: "Versements", permission: "sellers.manage" },
    ]),
    ...allowed([
      { href: "/admin/utilisateurs", label: "Utilisateurs", permission: "users.manage" },
      { href: "/admin/parametres", label: "Paramètres", permission: "settings.manage" },
    ]),
    { href: "/admin/compte", label: "Mon compte" },
  ];

  return (
    <div className="admin">
      <AdminTabs links={links} />
      {children}
    </div>
  );
}
