import { AppShell, type NavItem } from "@/components/layout/app-shell";
import {
  LayoutDashboard, Users, CreditCard, FileText, Languages, Settings, Image as ImageIcon, Package,
} from "lucide-react";

const nav: NavItem[] = [
  { label: "Dashboard", href: "/admin", icon: <LayoutDashboard className="h-4 w-4" /> },
  { label: "Vendors", href: "/admin/vendors", icon: <Users className="h-4 w-4" /> },
  { label: "Subscriptions", href: "/admin/subscriptions", icon: <CreditCard className="h-4 w-4" /> },
  { label: "Pages", href: "/admin/pages", icon: <FileText className="h-4 w-4" /> },
  { label: "Translations", href: "/admin/translations", icon: <Languages className="h-4 w-4" /> },
  { label: "Media Library", href: "/admin/media", icon: <ImageIcon className="h-4 w-4" /> },
  { label: "Addons", href: "/admin/addons", icon: <Package className="h-4 w-4" /> },
  { label: "Settings", href: "/admin/settings", icon: <Settings className="h-4 w-4" /> },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return <AppShell navItems={nav} brand="IonoraConnect · Admin">{children}</AppShell>;
}
