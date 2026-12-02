import React, { useEffect, useRef, useState } from 'react';
import apiClient from '../api/client';
import Icon from '../components/common/Icon';
import SandboxPairing from '../components/settings/SandboxPairing';
import { animationSpeedLocked, getAnimationSpeed, setAnimationSpeed } from '../utils/animationSpeed';
import { settingsSaveError } from '../utils/settingsErrors';

const DOMAIN_RE = /^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/;
const RETENTION_CHOICES = [7, 14, 30, 90, 180, 365];

// One tab per kind of setting. Trusted domains and retention belong to the signed-in account
// and are saved to the analysis engine; the animation is kept in this browser; the sandbox is a pairing.
const SECTIONS = [
  { id: 'trusted', label: 'Trusted domains', icon: 'shield' },
  { id: 'reports', label: 'Reports', icon: 'clock' },
  { id: 'animation', label: 'Analysis animation', icon: 'activity' },
  { id: 'sandbox', label: 'Sandbox', icon: 'box' },
];

function cleanDomain(raw) {
  let d = String(raw || '').trim().toLowerCase();
  d = d.replace(/^https?:\/\//, '').replace(/^[^@]*@/, '').split(/[/?#:]/)[0].replace(/^www\./, '').replace(/\.$/, '');
  return d;
}

export default function SettingsPage() {
  const [section, setSection] = useState('trusted');
  const tabRefs = useRef({});

  // Loaded once for the whole page, so switching tabs keeps unsaved edits.
  const [domains, setDomains] = useState([]);
  const [saved, setSaved] = useState([]);
  const [retention, setRetention] = useState(30);
  const [savedRetention, setSavedRetention] = useState(30);
  const [loadError, setLoadError] = useState(null);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    Promise.all([apiClient.get('/baselines'), apiClient.get('/preferences')])
      .then(([b, p]) => {
        setDomains(b.data.domains || []); setSaved(b.data.domains || []);
        setRetention(p.data.retention_days || 30); setSavedRetention(p.data.retention_days || 30);
      })
      .catch(() => setLoadError('Preferences could not be loaded. Check that the analysis engine is online.'))
      .finally(() => setLoaded(true));
  }, []);

  const unsaved = {
    trusted: JSON.stringify(domains) !== JSON.stringify(saved),
    reports: retention !== savedRetention,
  };

  // Arrow keys move between tabs, as in any tab strip.
  const onTabKey = (event) => {
    const order = SECTIONS.map((s) => s.id);
    const at = order.indexOf(section);
    let next = null;
    if (event.key === 'ArrowRight' || event.key === 'ArrowDown') next = order[(at + 1) % order.length];
    else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') next = order[(at - 1 + order.length) % order.length];
    else if (event.key === 'Home') next = order[0];
    else if (event.key === 'End') next = order[order.length - 1];
    if (!next) return;
    event.preventDefault();
    setSection(next);
    tabRefs.current[next]?.focus();
  };

  return (
    <div className="v2-page settings-page">
      <div className="v2-section-head"><div><h1 className="page-title">Settings</h1><p className="page-sub">Choose which senders E-TAP trusts, how long reports are kept, how analysis is shown and where attachments are opened.</p></div></div>

      <div className="settings-layout">
        <div className="settings-tabs" role="tablist" aria-label="Settings sections" aria-orientation="vertical" onKeyDown={onTabKey}>
          {SECTIONS.map((s) => (
            <button
              key={s.id}
              ref={(el) => { tabRefs.current[s.id] = el; }}
              type="button"
              role="tab"
              id={`settings-tab-${s.id}`}
              aria-controls={`settings-panel-${s.id}`}
              aria-selected={section === s.id}
              tabIndex={section === s.id ? 0 : -1}
              className={`settings-tab ${section === s.id ? 'selected' : ''}`}
              onClick={() => setSection(s.id)}
            >
              <Icon name={s.icon} size={16} />
              <span>{s.label}</span>
              {unsaved[s.id] && <i className="settings-tab-dot" title="Unsaved changes" aria-label="Unsaved changes" />}
            </button>
          ))}
        </div>

        <div className="settings-panel" role="tabpanel" id={`settings-panel-${section}`} aria-labelledby={`settings-tab-${section}`}>
          {loadError && (section === 'trusted' || section === 'reports') && <p className="settings-msg bad" role="status">{loadError}</p>}
          {section === 'trusted' && (
            <TrustedDomainsSection domains={domains} setDomains={setDomains} saved={saved} setSaved={setSaved} loaded={loaded} />
          )}
          {section === 'reports' && (
            <RetentionSection retention={retention} setRetention={setRetention} savedRetention={savedRetention} setSavedRetention={setSavedRetention} loaded={loaded} />
          )}
          {section === 'animation' && <AnimationSetting />}
          {section === 'sandbox' && <SandboxPairing />}
        </div>
      </div>
    </div>
  );
}

function TrustedDomainsSection({ domains, setDomains, saved, setSaved, loaded }) {
  const [draft, setDraft] = useState('');
  const [message, setMessage] = useState(null);

  const add = () => {
    const parts = draft.split(/[\s,;]+/).map(cleanDomain).filter(Boolean);
    const bad = parts.filter((d) => !DOMAIN_RE.test(d));
    if (bad.length) { setMessage({ tone: 'bad', text: `Not a valid domain: ${bad.join(', ')}` }); return; }
    setDomains((prev) => [...new Set([...prev, ...parts])].sort());
    setDraft('');
    setMessage(null);
  };

  const save = async () => {
    try {
      const b = await apiClient.put('/baselines', { domains });
      setSaved(b.data.domains || domains);
      setMessage({ tone: 'ok', text: 'Saved. These settings apply to emails you analyse from now on.' });
    } catch (error) {
      setMessage({ tone: 'bad', text: settingsSaveError(error, 'Could not save. Use plain domain names such as vendor.com.') });
    }
  };

  const dirty = JSON.stringify(domains) !== JSON.stringify(saved);

  return (
    <div className="settings-grid">
      <section className="v2-card">
        <div className="v2-card-head"><div><h3>Your trusted sender domains</h3><p>Tell E-TAP which senders you know, so genuine mail from them is not over-flagged. {domains.length} domain{domains.length === 1 ? '' : 's'} · subdomains are included (mail.vendor.com counts as vendor.com)</p></div></div>
        <form className="domain-add" onSubmit={(e) => { e.preventDefault(); add(); }}>
          <input value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="e.g. yourbank.com, payroll-provider.com" aria-label="Domain to trust" disabled={!loaded} />
          <button type="submit" className="btn-ghost" disabled={!draft.trim()}><Icon name="plus" size={16} />Add</button>
        </form>
        {domains.length ? (
          <ul className="domain-chips">
            {domains.map((d) => (
              <li key={d}><Icon name="globe" size={14} />{d}<button type="button" aria-label={`Remove ${d}`} onClick={() => setDomains(domains.filter((x) => x !== d))}><Icon name="x" size={14} /></button></li>
            ))}
          </ul>
        ) : <p className="v2-empty-line">No trusted domains yet.</p>}

        <div className="settings-actions">
          <button type="button" className="btn-primary-action" onClick={save} disabled={!dirty}>Save changes</button>
          {message && <span className={`settings-msg ${message.tone}`} role="status">{message.text}</span>}
        </div>
      </section>

      <section className="v2-card how-trust">
        <h3>How trust works</h3>
        <p>Attackers often pretend to be exactly the companies you trust, so E-TAP never trusts a name alone.</p>
        <ol>
          <li><Icon name="check" size={16} /><span>The sender's domain is on your list,</span></li>
          <li><Icon name="check" size={16} /><span>it passes <b>SPF</b>, <b>DKIM</b> and <b>DMARC</b> (proof it really came from them),</span></li>
          <li><Icon name="check" size={16} /><span>and there are no lookalike-domain, attachment or reputation warnings.</span></li>
        </ol>
        <p className="trust-result ok"><Icon name="shield" size={16} />Then the risk score is lowered by 25 points and the report shows <b>Verified trusted sender</b>.</p>
        <p className="trust-result warn"><Icon name="alert" size={16} />If any check fails, nothing is lowered and the report warns of a possible impersonation.</p>
      </section>
    </div>
  );
}

function RetentionSection({ retention, setRetention, savedRetention, setSavedRetention, loaded }) {
  const [message, setMessage] = useState(null);

  const save = async () => {
    try {
      await apiClient.put('/preferences', { retention_days: Number(retention) });
      setSavedRetention(retention);
      setMessage({ tone: 'ok', text: 'Saved. This applies to emails you analyse from now on.' });
    } catch (error) {
      setMessage({ tone: 'bad', text: settingsSaveError(error, 'Could not save. Try again in a moment.') });
    }
  };

  return (
    <section className="v2-card settings-narrow">
      <div className="v2-card-head"><div><h3>Report retention</h3><p>How long a report is kept before it is deleted. Applies to emails you analyse while signed in.</p></div></div>
      <div className="settings-row">
        <label htmlFor="retention">Keep reports for</label>
        <select id="retention" value={retention} onChange={(e) => setRetention(Number(e.target.value))} disabled={!loaded}>
          {RETENTION_CHOICES.map((d) => <option key={d} value={d}>{d} days</option>)}
        </select>
      </div>
      <div className="settings-actions">
        <button type="button" className="btn-primary-action" onClick={save} disabled={retention === savedRetention}>Save changes</button>
        {message && <span className={`settings-msg ${message.tone}`} role="status">{message.text}</span>}
      </div>
    </section>
  );
}

// Per-browser preference: how the Analyze timeline is revealed.
function AnimationSetting() {
  const locked = animationSpeedLocked();
  const [speed, setSpeed] = useState(getAnimationSpeed);
  const choose = (next) => { setSpeed(next); setAnimationSpeed(next); };
  return (
    <section className="v2-card animation-setting">
      <div className="v2-card-head">
        <div>
          <h3>Analysis animation</h3>
          <p>How the Analyze page shows each check running. This is saved in this browser only.</p>
        </div>
      </div>
      <div className="choice-cards">
        <button type="button" className={`choice-card ${speed === 'full' ? 'selected' : ''}`} aria-pressed={speed === 'full'} disabled={locked} onClick={() => choose('full')}>
          <strong>Full animation</strong>
          <span>Each check stays on screen for a moment so you can follow what E-TAP is doing.</span>
        </button>
        <button type="button" className={`choice-card ${speed === 'fast' ? 'selected' : ''}`} aria-pressed={speed === 'fast'} disabled={locked} onClick={() => choose('fast')}>
          <strong>Fast</strong>
          <span>Shows real progress with no added delay, so the report opens as soon as the analysis finishes.</span>
        </button>
      </div>
      {locked && <p className="v2-empty-line">This copy of E-TAP was built with the animation turned off.</p>}
    </section>
  );
}
