// Preview panel, added to the page by dev/serve.py only. It never ships with the site.
// It picks a content phase and clock by changing the page URL (?phase=&clock=&t0=);
// the server reads those from the Referer of the page's api/resets request.
(() => {
  const config = window.__PREVIEW__ || { phases: [] };
  const url = new URL(location.href);
  const phaseParam = url.searchParams.get('phase');
  const current = phaseParam === null ? 'live' : Number(phaseParam);
  const clock = url.searchParams.get('clock') === 'today' ? 'today' : 'launch';

  // The simulated clock runs from t0 (the moment the preview was chosen), so
  // reloads and the page's minute-by-minute refresh don't jump back to launch.
  // This runs in <head>, before the page script sends its first request.
  if (current !== 'live' && clock === 'launch' && !url.searchParams.get('t0')) {
    url.searchParams.set('t0', Math.floor(Date.now() / 1000));
    history.replaceState(null, '', url);
  }

  function go(phase, nextClock) {
    const u = new URL(location.href);
    for (const key of ['phase', 'clock', 't0']) u.searchParams.delete(key);
    if (phase !== 'live') {
      u.searchParams.set('phase', phase);
      u.searchParams.set('clock', nextClock);
      if (nextClock === 'launch') u.searchParams.set('t0', Math.floor(Date.now() / 1000));
    }
    location.href = u.href;
  }

  const realmFormat = new Intl.DateTimeFormat('en-GB', {
    weekday: 'short', day: 'numeric', month: 'short', year: 'numeric',
    hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Berlin', timeZoneName: 'short',
  });
  const localFormat = new Intl.DateTimeFormat(undefined, {
    hour: 'numeric', minute: '2-digit', timeZoneName: 'short',
  });

  const COLLAPSE_KEY = 'raven-preview-collapsed';

  function build() {
    const host = document.createElement('div');
    host.id = 'raven-preview';
    const root = host.attachShadow({ mode: 'open' });
    root.innerHTML = `
      <style>
        :host { all: initial; }
        .panel {
          position: fixed; right: 14px; bottom: 14px; z-index: 2147483000;
          width: min(340px, calc(100vw - 28px)); max-height: calc(100vh - 28px); overflow: auto;
          padding: 12px 14px 14px; border: 1px dashed #4fc1d1; border-radius: 8px;
          background: rgba(8, 14, 16, 0.96); box-shadow: 0 8px 30px rgba(0, 0, 0, 0.6);
          color: #cfd8da; font: 13px/1.45 system-ui, -apple-system, "Segoe UI", sans-serif;
        }
        .panel.collapsed { width: auto; padding: 0; border-radius: 999px; overflow: visible; }
        .panel.collapsed .body, .panel.collapsed .head-text, .panel.collapsed .tag { display: none; }
        .head { display: flex; align-items: center; gap: 8px; }
        .panel.collapsed .head { padding: 0; }
        .tag {
          padding: 1px 7px; border-radius: 4px; background: #4fc1d1; color: #071012;
          font-weight: 700; font-size: 11px; letter-spacing: 0.08em;
        }
        .head-text { flex: 1; color: #8fa3a7; }
        .toggle {
          appearance: none; border: 1px solid #2c4a50; border-radius: 999px; background: transparent;
          color: #cfd8da; font: inherit; padding: 3px 10px; cursor: pointer;
        }
        .panel.collapsed .toggle { border: 1px dashed #4fc1d1; background: rgba(8, 14, 16, 0.96); padding: 6px 12px; }
        .label { margin: 12px 0 5px; color: #8fa3a7; font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; }
        .phases { display: grid; grid-template-columns: 1.6fr repeat(7, 1fr); gap: 3px; }
        .seg {
          appearance: none; margin: 0; padding: 5px 0; border: 1px solid #2c4a50; border-radius: 4px;
          background: #0d1a1d; color: #cfd8da; font: inherit; font-weight: 600; cursor: pointer;
        }
        .seg:hover { border-color: #4fc1d1; }
        .seg[aria-pressed="true"] { background: #4fc1d1; border-color: #4fc1d1; color: #071012; }
        .seg:disabled { opacity: 0.4; cursor: default; }
        .clocks { display: grid; grid-template-columns: 1fr 1fr; gap: 3px; }
        button:focus-visible { outline: 2px solid #f6e2a2; outline-offset: 1px; }
        .info { margin-top: 12px; padding-top: 10px; border-top: 1px solid #1f3439; }
        .info h3 { margin: 0 0 2px; font-size: 14px; color: #fff; }
        .when { margin: 0 0 8px; color: #8fa3a7; }
        .group { margin: 4px 0 0; }
        .group b { color: #4fc1d1; font-weight: 600; }
        a { color: #4fc1d1; }
        .note { margin: 8px 0 0; color: #8fa3a7; font-style: italic; }
      </style>
      <section class="panel" aria-label="Phase preview (local only)">
        <div class="head">
          <span class="tag">PREVIEW</span>
          <span class="head-text"></span>
          <button type="button" class="toggle" aria-expanded="true"></button>
        </div>
        <div class="body">
          <p class="label">Content phase</p>
          <div class="phases"></div>
          <p class="label">Clock</p>
          <div class="clocks">
            <button type="button" class="seg" data-clock="launch">At phase launch</button>
            <button type="button" class="seg" data-clock="today">Today</button>
          </div>
          <div class="info"></div>
        </div>
      </section>`;

    const panel = root.querySelector('.panel');
    const toggle = root.querySelector('.toggle');
    const phasesEl = root.querySelector('.phases');
    const infoEl = root.querySelector('.info');

    root.querySelector('.head-text').textContent =
      `${config.source === 'sample' ? 'Sample' : 'Live'} data` + (current === 'live' ? '' : `, simulating phase ${current}`);

    // Phase buttons
    const options = ['live', ...config.phases.map((p) => p.phase)];
    for (const value of options) {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'seg';
      btn.textContent = value === 'live' ? 'Live' : String(value);
      btn.setAttribute('aria-pressed', String(value === current));
      const p = config.phases.find((x) => x.phase === value);
      btn.title = value === 'live' ? 'Real data, no simulation' : `Phase ${value}, opens ${realmFormat.format(new Date(p.launch))}`;
      btn.addEventListener('click', () => go(value, clock));
      phasesEl.append(btn);
    }

    for (const btn of root.querySelectorAll('[data-clock]')) {
      btn.setAttribute('aria-pressed', String(current !== 'live' && btn.dataset.clock === clock));
      btn.disabled = current === 'live';
      btn.addEventListener('click', () => go(current, btn.dataset.clock));
    }

    // About the chosen phase
    const phase = config.phases.find((p) => p.phase === current);
    if (!phase) {
      infoEl.innerHTML = '<p class="note">Showing what the realm reports right now. Pick a phase to see the page as it would look then.</p>';
      if (config.roadmap && config.showAnnouncements !== false) {
        const link = document.createElement('a');
        link.href = config.roadmap;
        link.target = '_blank';
        link.rel = 'noopener';
        link.textContent = 'Roadmap announcement';
        infoEl.append(link);
      }
    } else {
      const launch = new Date(phase.launch);
      const h = document.createElement('h3');
      h.textContent = `Phase ${phase.phase}`;
      const when = document.createElement('p');
      when.className = 'when';
      when.textContent = `Opens ${realmFormat.format(launch)} (${localFormat.format(launch)} your time)`;
      infoEl.append(h, when);
      for (const [group, items] of Object.entries(phase.content || {})) {
        const p = document.createElement('p');
        p.className = 'group';
        const b = document.createElement('b');
        b.textContent = `${group}: `;
        p.append(b, items.map((item) => (typeof item === 'string' ? item : item.name)).join(', '));
        infoEl.append(p);
      }
      const note = document.createElement('p');
      note.className = 'note';
      note.textContent = clock === 'launch'
        ? 'The page clock starts 5 minutes after launch and keeps running. Newly opened raids get a projected reset cycle.'
        : 'Raids up to this phase are open, at today’s date. Newly opened raids get a projected reset cycle.';
      infoEl.append(note);
      if (phase.announcement && config.showAnnouncements !== false) {
        const link = document.createElement('a');
        link.href = phase.announcement;
        link.target = '_blank';
        link.rel = 'noopener';
        link.textContent = 'Announcement';
        infoEl.append(link);
      }
    }

    // Collapse to a small pill; remembered for this tab.
    let collapsed;
    try { collapsed = sessionStorage.getItem(COLLAPSE_KEY); } catch { collapsed = null; }
    setCollapsed(collapsed === null ? innerWidth < 600 : collapsed === '1');
    toggle.addEventListener('click', () => {
      setCollapsed(!panel.classList.contains('collapsed'));
      try { sessionStorage.setItem(COLLAPSE_KEY, panel.classList.contains('collapsed') ? '1' : '0'); } catch { /* ignore */ }
    });

    function setCollapsed(on) {
      panel.classList.toggle('collapsed', on);
      toggle.setAttribute('aria-expanded', String(!on));
      toggle.textContent = on ? (current === 'live' ? 'Preview: live' : `Preview: phase ${current}`) : 'Hide';
    }

    document.body.append(host);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', build);
  else build();
})();
