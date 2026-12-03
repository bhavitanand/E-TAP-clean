import React, { Suspense, lazy, useState, useEffect, useRef } from 'react';
import { InvestigationProvider, useInvestigation } from './context/InvestigationContext';
import Header from './components/common/Header';
import ErrorBoundary from './components/common/ErrorBoundary';
import WelcomePage from './pages/WelcomePage';
import { shouldShowWelcome } from './utils/welcome';
import { fetchInvestigation } from './api/analyze';
import { rememberKey } from './api/reportKeys';

// Each screen is downloaded when it is first opened, so the first page loads without the charts,
// map, graph and PDF code that only some screens need.
const loadOverview = () => import('./pages/OverviewPage');
const loadUpload = () => import('./pages/UploadPage');
const OverviewPage = lazy(loadOverview);
const UploadPage = lazy(loadUpload);
const DashboardPage = lazy(() => import('./pages/DashboardPage'));
const HistoryPage = lazy(() => import('./pages/HistoryPage'));
const SettingsPage = lazy(() => import('./pages/SettingsPage'));
const AccountPage = lazy(() => import('./pages/AccountPage'));
const SocChatDrawer = lazy(() => import('./components/chat/SocChatDrawer'));

function ScreenLoading() {
  return <div className="screen-loading" role="status">Loading…</div>;
}

function AppContent() {
  const { setData, setStatus, setError, setActiveFile, persistInvestigation, resetToken } = useInvestigation();
  const [currentView, setCurrentView] = useState('overview');
  const deepLinkHandled = useRef(false);
  // Decided once, before the deep link below removes ?dossier from the address.
  const [welcome, setWelcome] = useState(() => shouldShowWelcome(window.location.search));
  const enter = (target) => {
    setWelcome(false);
    setCurrentView(target === 'whatsapp' ? 'account' : 'overview');
  };

  // While the welcome page is showing, quietly fetch the two screens people open first.
  useEffect(() => {
    const warm = () => { loadOverview().catch(() => {}); loadUpload().catch(() => {}); };
    const id = typeof window.requestIdleCallback === 'function' ? window.requestIdleCallback(warm) : window.setTimeout(warm, 800);
    return () => (typeof window.cancelIdleCallback === 'function' ? window.cancelIdleCallback(id) : window.clearTimeout(id));
  }, []);

  // Scroll to the top whenever the user switches page.
  useEffect(() => { window.scrollTo({ top: 0 }); }, [currentView]);

  // ?dossier=<email_id> deep link (used by the Gmail extension), handled once.
  useEffect(() => {
    if (deepLinkHandled.current) return;
    const params = new URLSearchParams(window.location.search);
    const dossierId = params.get('dossier');
    if (!dossierId) return;

    deepLinkHandled.current = true;
    rememberKey(dossierId, new URLSearchParams(window.location.hash.slice(1)).get('key'));
    window.history.replaceState({}, document.title, window.location.pathname);

    (async () => {
      try {
        const report = await fetchInvestigation(dossierId);
        if (report && (report.risk_score != null || report.verdict)) {
          setData(report);
          setActiveFile({ name: report.email?.subject || 'Gmail message', size: 0, lastModified: Date.now() });
          setStatus('success');
          setError(null);
          persistInvestigation(report, 'Gmail message');
          setCurrentView('dashboard');
        }
      } catch (err) {
        console.error('Deep link fetch failed:', err);
        setStatus('error');
        setError('This report could not be opened. It may have expired or been deleted, or the service may still be waking up.');
        setCurrentView('upload'); // the page that shows the message
      }
    })();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (welcome) return <WelcomePage onDone={enter} />;

  return (
    <div className="app-shell">
      <Header currentView={currentView} setCurrentView={setCurrentView} />
      <div className="workspace-main" id="main-content">
        <ErrorBoundary resetKey={currentView} onHome={() => setCurrentView('overview')}>
          <Suspense fallback={<ScreenLoading />}>
            {currentView === 'overview' && <OverviewPage navigate={setCurrentView} />}
            {currentView === 'upload' && <UploadPage key={resetToken} onOpenReport={() => setCurrentView('dashboard')} onOpenSettings={() => setCurrentView('settings')} />}
            {currentView === 'dashboard' && <DashboardPage navigate={setCurrentView} />}
            {currentView === 'history' && <HistoryPage onOpenReport={() => setCurrentView('dashboard')} navigate={setCurrentView} />}
            {currentView === 'settings' && <SettingsPage />}
            {currentView === 'account' && <AccountPage />}
          </Suspense>
        </ErrorBoundary>
      </div>
      <ErrorBoundary resetKey="chat">
        <Suspense fallback={null}>
          <SocChatDrawer />
        </Suspense>
      </ErrorBoundary>
    </div>
  );
}

export function App() {
  return (
    <InvestigationProvider>
      <AppContent />
    </InvestigationProvider>
  );
}

export default App;
