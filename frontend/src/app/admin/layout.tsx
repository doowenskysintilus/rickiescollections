import { AdminTabs } from "@/components/admin/admin-tabs";
import { requireUser } from "@/services/session";

export default async function AdminLayout({ children }: { children: React.ReactNode }) {
  const me = await requireUser();
  const links = [
    me.permissions.includes("orders.manage") && {
      href: "/admin/statistiques",
      label: "Statistiques",
    },
    me.permissions.includes("orders.manage") && { href: "/admin/parfums", label: "Parfums" },
    me.permissions.includes("orders.manage") && { href: "/admin/mode", label: "Mode" },
    me.permissions.includes("catalog.write") && { href: "/admin/produits", label: "Produits" },
    me.permissions.includes("catalog.write") && {
      href: "/admin/guides-tailles",
      label: "Guides des tailles",
    },
    me.permissions.includes("catalog.write") && {
      href: "/admin/conditions-retour",
      label: "Conditions de retour",
    },
    me.permissions.includes("catalog.write") && { href: "/admin/avis", label: "Avis" },
    me.permissions.includes("catalog.write") && { href: "/admin/ensembles", label: "Ensembles" },
    me.permissions.includes("catalog.write") && {
      href: "/admin/collections",
      label: "Collections",
    },
    me.permissions.includes("users.manage") && {
      href: "/admin/utilisateurs",
      label: "Utilisateurs",
    },
    me.permissions.includes("pricing.manage") && { href: "/admin/prix", label: "Prix" },
    me.permissions.includes("pricing.manage") && { href: "/admin/promos", label: "Promos" },
    me.permissions.includes("suppliers.manage") && {
      href: "/admin/fournisseurs",
      label: "Fournisseurs",
    },
    me.permissions.includes("brands.authorize") && { href: "/admin/marques", label: "Marques" },
    me.permissions.includes("orders.manage") && { href: "/admin/commandes", label: "Commandes" },
    me.permissions.includes("sellers.manage") && { href: "/admin/vendeurs", label: "Vendeurs" },
  ].filter((link) => link !== false);

  return (
    <div className="admin">
      <AdminTabs links={links} />
      {children}
    </div>
  );
}
