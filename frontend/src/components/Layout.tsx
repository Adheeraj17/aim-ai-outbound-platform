import React, { useState } from 'react';
import {
  BarChart3,
  BookOpen,
  Bot,
  Calendar,
  History,
  LayoutDashboard,
  LogOut,
  Megaphone,
  Menu,
  Moon,
  PhoneCall,
  Plug,
  Settings,
  ShieldCheck,
  Sun,
  Users,
  X,
} from 'lucide-react';
import { NavKey, User } from '../types';
import { StatusBadge } from './UI';

export const NAV_ITEMS: Array<{ key: NavKey; label: string; icon: React.ComponentType<{ className?: string }> }> = [
  { key: 'overview', label: 'Overview', icon: LayoutDashboard },
  { key: 'leads', label: 'Leads', icon: Users },
  { key: 'calling', label: 'AI Calling', icon: PhoneCall },
  { key: 'calls', label: 'Call History', icon: History },
  { key: 'campaigns', label: 'Campaigns', icon: Megaphone },
  { key: 'appointments', label: 'Appointments', icon: Calendar },
  { key: 'knowledge-base', label: 'Knowledge Base', icon: BookOpen },
  { key: 'agent-settings', label: 'AI Agent Settings', icon: Bot },
  { key: 'analytics', label: 'Analytics', icon: BarChart3 },
  { key: 'integrations', label: 'Integrations', icon: Plug },
  { key: 'compliance', label: 'Compliance & Consent', icon: ShieldCheck },
  { key: 'settings', label: 'Settings', icon: Settings },
];

export function Layout({
  activeNav,
  onSelectNav,
  user,
  complianceMode,
  darkMode,
  onToggleDark,
  onLogout,
  children,
}: {
  activeNav: NavKey;
  onSelectNav: (key: NavKey) => void;
  user: User;
  complianceMode: string;
  darkMode: boolean;
  onToggleDark: () => void;
  onLogout: () => void;
  children: React.ReactNode;
}) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const navList = (
    <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
      {NAV_ITEMS.map(({ key, label, icon: Icon }) => {
        const active = activeNav === key;
        return (
          <button
            key={key}
            onClick={() => {
              onSelectNav(key);
              setMobileOpen(false);
            }}
            className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
              active
                ? 'bg-indigo-600 text-white shadow-sm'
                : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800/80'
            }`}
          >
            <Icon className="w-4 h-4 shrink-0" />
            <span className="truncate">{label}</span>
          </button>
        );
      })}
    </nav>
  );

  return (
    <div className="min-h-screen flex bg-slate-50 dark:bg-slate-950">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:flex-col w-64 shrink-0 border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
        <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-indigo-600 text-white flex items-center justify-center font-bold text-sm shadow-sm">
              AIM
            </div>
            <div>
              <h1 className="text-sm font-bold text-slate-900 dark:text-white leading-tight">AIM COMPUTERS</h1>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">Alex AI Calling Platform</p>
            </div>
          </div>
        </div>
        {navList}
        <div className="p-3 border-t border-slate-200 dark:border-slate-800 text-xs text-slate-500 dark:text-slate-400">
          <p className="font-medium text-slate-700 dark:text-slate-300 truncate">{user.full_name}</p>
          <p className="truncate">{user.email} ({user.role})</p>
        </div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-slate-950/60" onClick={() => setMobileOpen(false)} />
          <div className="relative w-64 max-w-[80vw] bg-white dark:bg-slate-900 flex flex-col z-10">
            <div className="px-4 py-4 flex items-center justify-between border-b border-slate-200 dark:border-slate-800">
              <span className="font-bold text-sm">AIM COMPUTERS</span>
              <button onClick={() => setMobileOpen(false)} className="p-1">
                <X className="w-5 h-5" />
              </button>
            </div>
            {navList}
          </div>
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 h-16 px-4 lg:px-6 border-b border-slate-200 dark:border-slate-800 bg-white/90 dark:bg-slate-900/90 backdrop-blur flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div>
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">
                {NAV_ITEMS.find((i) => i.key === activeNav)?.label}
              </h2>
              <p className="text-xs text-slate-500 dark:text-slate-400 hidden sm:block">
                Near BHASHYAM School, Tanuku, AP • Contact: 9849896951
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <div className="hidden md:flex items-center gap-2 px-3 py-1 rounded-full bg-slate-100 dark:bg-slate-800 text-xs">
              <span className="text-slate-500 dark:text-slate-400">Compliance Mode:</span>
              <StatusBadge status={complianceMode} />
            </div>
            <button
              onClick={onToggleDark}
              className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
              title="Toggle light/dark theme"
              aria-label="Toggle theme"
            >
              {darkMode ? <Sun className="w-4 h-4 text-amber-400" /> : <Moon className="w-4 h-4 text-slate-600" />}
            </button>
            <button onClick={onLogout} className="btn-secondary text-xs">
              <LogOut className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Logout</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
