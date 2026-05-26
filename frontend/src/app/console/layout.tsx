import { AppShell, type NavItem } from "@/components/layout/app-shell";
import {
  LayoutDashboard, MessageSquare, Users, Megaphone, FileText, Bot, UserSquare, CreditCard, Settings,
} from "lucide-react";

const nav: NavItem[] = [
  { label: "Dashboard", href: "/console", icon: <LayoutDashboard className="h-4 w-4" /> },
  { label: "Chat", href: "/console/chat", icon: <MessageSquare className="h-4 w-4" /> },
  { label: "Contacts", href: "/console/contacts", icon: <Users className="h-4 w-4" /> },
  { label: "Campaigns", href: "/console/campaigns", icon: <Megaphone className="h-4 w-4" /> },
  { label: "Templates", href: "/console/templates", icon: <FileText className="h-4 w-4" /> },
  { label: "Automation", href: "/console/automation", icon: <Bot className="h-4 w-4" /> },
  { label: "Team", href: "/console/team", icon: <UserSquare className="h-4 w-4" /> },
  { label: "Subscription", href: "/console/subscription", icon: <CreditCard className="h-4 w-4" /> },
  { label: "Settings", href: "/console/settings", icon: <Settings className="h-4 w-4" /> },
];

export default function ConsoleLayout({ children }: { children: React.ReactNode }) {
  return <AppShell navItems={nav} brand="IonoraConnect">{children}</AppShell>;
}
