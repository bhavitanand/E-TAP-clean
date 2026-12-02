import React from 'react';
import { describeRenderError } from '../../utils/errorMessage';

/**
 * Catches a crash in the screen below it, so one broken component shows a message with a way out
 * instead of a blank page. Reset by changing `resetKey` (the App passes the current view, so
 * moving to another screen clears it).
 */
export default class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    console.error('E-TAP screen error:', error, info?.componentStack);
  }

  componentDidUpdate(prevProps) {
    if (this.state.error && prevProps.resetKey !== this.props.resetKey) this.setState({ error: null });
  }

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;
    const message = describeRenderError(error);
    const retry = () => (message.kind === 'download' ? window.location.reload() : this.setState({ error: null }));
    return (
      <div className="error-boundary" role="alert">
        <h2>{message.title}</h2>
        <p>{message.body}</p>
        <div className="error-boundary-actions">
          <button type="button" className="btn-primary-action" onClick={retry}>{message.action}</button>
          {this.props.onHome && message.kind !== 'download' && (
            <button type="button" className="btn-ghost" onClick={() => { this.setState({ error: null }); this.props.onHome(); }}>Go to overview</button>
          )}
        </div>
      </div>
    );
  }
}
