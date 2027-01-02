import React, { useCallback, useEffect, useState } from 'react';
import { apiRequest, getToken, setToken } from './api/client';
import { Layout } from './components/Layout';
import { LoadingState, Toast } from './components/UI';
import { AgentSettingsPage } from './pages/AgentSettingsPage';
import { AICallingPage } from './pages/AICallingPage';
import { AnalyticsPage } from './pages/AnalyticsPage';
import { AppointmentsPage } from './pages/AppointmentsPage';
import { CallHistoryPage } from './pages/CallHistoryPage';
import { CampaignsPage } from './pages/CampaignsPage';
import { CompliancePage } from './pages/CompliancePage';
import { IntegrationsPage } from './pages/IntegrationsPage';
import { KnowledgeBasePage } from './pages/KnowledgeBasePage';
import { LeadsPage } from './pages/LeadsPage';
import { LoginPage } from './pages/LoginPage';
import { OverviewPage } from './pages/OverviewPage';
import { PublicJoinCallPage } from './pages/PublicJoinCallPage';
import { PublicTalkPage } from './pages/PublicTalkPage';
import { SettingsPage } from './pages/SettingsPage';
import { ComplianceSettings, NavKey, User } from './types';

export default function App() {
  // Public Universal Call Link: /call or /join (100% Free for WhatsApp Broadcast, Status, Website, QR)
  if (/^\/(call|join)\/?$/i.test(window.location.pathname)) {
    return <PublicJoinCallPage />;
  }

  // Public shareable Live Web AI Voice Call route: /talk/{token} (no admin login needed!)
  const talkMatch = window.location.pathname.match(/^\/talk\/([^/]+)\/?$/i);
  if (talkMatch) {
    return <PublicTalkPage token={decodeURIComponent(talkMatch[1])} />;
  }
  const [user, setUser] = useState<User | null>(null);
  const [booting, setBooting] = useState(true);
  const [activeNav, setActiveNav] = useState<NavKey>('overview');
  const [complianceMode, setComplianceMode] = useState('TEST_DISABLED');
  const [toast, setToast] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
  const [darkMode, setDarkMode] = useState<boolean>(() => localStorage.getItem('aim_theme') === 'dark');

  const notify = useCallback((type: 'success' | 'error', message: string) => {
    setToast({ type, message });
    window.setTimeout(() => setToast((prev) => (prev?.message === message ? null : prev)), 4500);
  }, []);

  useEffect(() => {
    const root = document.documentElement;
    if (darkMode) root.classList.add('dark');
    else root.classList.remove('dark');
    localStorage.setItem('aim_theme', darkMode ? 'dark' : 'light');
  }, [darkMode]);

  useEffect(() => {
    const onUnauthorized = () => {
      setUser(null);
      setToken(null);
    };
    window.addEventListener('aim:unauthorized', onUnauthorized);
    return () => window.removeEventListener('aim:unauthorized', onUnauthorized);
  }, []);

  useEffect(() => {
    const restoreSession = async () => {
      if (!getToken()) {
        setBooting(false);
        return;
      }
      try {
        const [me, comp] = await Promise.all([
          apiRequest<User>('/api/auth/me'),
          apiRequest<ComplianceSettings>('/api/compliance/settings'),
        ]);
        setUser(me);
        setComplianceMode(comp.campaign_mode);
      } catch {
        setToken(null);
      } finally {
        setBooting(false);
      }
    };
    restoreSession();
  }, []);

  const handleLogin = async (loggedInUser: User) => {
    setUser(loggedInUser);
    try {
      const comp = await apiRequest<ComplianceSettings>('/api/compliance/settings');
      setComplianceMode(comp.campaign_mode);
    } catch {
      // ignore
    }
  };

  const handleLogout = () => {
    setToken(null);
    setUser(null);
  };

  if (booting) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <LoadingState message="Initializing AIM COMPUTERS Platform..." />
      </div>
    );
  }

  if (!user) {
    return <LoginPage onLogin={handleLogin} />;
  }

  return (
    <>
      <Layout
        activeNav={activeNav}
        onSelectNav={setActiveNav}
        user={user}
        complianceMode={complianceMode}
        darkMode={darkMode}
        onToggleDark={() => setDarkMode((d) => !d)}
        onLogout={handleLogout}
      >
        {activeNav === 'overview' && <OverviewPage onNavigate={setActiveNav} />}
        {activeNav === 'leads' && <LeadsPage notify={notify} />}
        {activeNav === 'calling' && <AICallingPage notify={notify} />}
        {activeNav === 'calls' && <CallHistoryPage notify={notify} />}
        {activeNav === 'campaigns' && <CampaignsPage notify={notify} />}
        {activeNav === 'appointments' && <AppointmentsPage notify={notify} />}
        {activeNav === 'knowledge-base' && <KnowledgeBasePage notify={notify} />}
        {activeNav === 'agent-settings' && <AgentSettingsPage notify={notify} />}
        {activeNav === 'analytics' && <AnalyticsPage />}
        {activeNav === 'integrations' && <IntegrationsPage notify={notify} />}
        {activeNav === 'compliance' && <CompliancePage notify={notify} onModeChanged={setComplianceMode} />}
        {activeNav === 'settings' && (
          <SettingsPage currentUser={user} darkMode={darkMode} onToggleDark={() => setDarkMode((d) => !d)} notify={notify} />
        )}
      </Layout>
      <Toast toast={toast} onDismiss={() => setToast(null)} />
    </>
  );
}
