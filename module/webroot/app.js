(() => {
  'use strict';
  const byId = id => document.getElementById(id);
  const hero = byId('hero'), toggle = byId('toggle'), refresh = byId('refresh');
  const review = byId('review'), activity = byId('activity'), error = byId('error');
  const permissions = ['Create a network for sharing', 'Find nearby Wi-Fi devices', 'Scan for Bluetooth devices', 'Advertise over Bluetooth'];
  const script = '/system/bin/sh /data/adb/modules/kiwi_mosey_13r/webui.sh ';
  let sequence = 0, operation = '', running = false, polling = false, mask = 0, consent = 0;
  let generation = 0, logRequest = 0, timer;
  // The bridge only receives fixed verbs. No shell input comes from the DOM or logs.
  function execute(verb) {
    if (!/^(status|logs|enable|disable|grant-([1-9]|1[0-5]))$/.test(verb)) {
      return Promise.reject(new Error('Invalid operation'));
    }
    return new Promise((resolve, reject) => {
      const callback = 'exec_callback_' + Date.now() + '_' + sequence++;
      const done = () => { clearTimeout(timeout); delete window[callback]; };
      const timeout = setTimeout(() => {
        done();
        reject(new Error('KernelSU took too long. Refresh to check the current state.'));
      }, ['status', 'logs'].includes(verb) ? 12000 : 210000);
      window[callback] = (code, stdout, stderr) => {
        done();
        if (Number(code) === 0) resolve(String(stdout || ''));
        else reject(new Error([stdout, stderr].filter(Boolean).join('\n').trim().slice(-550) ||
          'The command failed. Check Recent activity.'));
      };
      try {
        window.ksu.exec(script + verb, '{}', callback);
      } catch {
        done();
        reject(new Error('Open this module’s WebUI in KernelSU Manager.'));
      }
    });
  }
  function message(text) {
    error.textContent = text;
    error.hidden = !text;
  }
  function card(state, title, detail, label, note, action = '') {
    operation = action;
    hero.dataset.state = state;
    byId('title').textContent = title;
    byId('detail').textContent = detail;
    byId('label').textContent = label;
    byId('note').textContent = note;
    toggle.disabled = !action;
    byId('actionIcon').setAttribute('href', state === 'busy' ? '#sync' : state === 'permissions' ? '#shield' : '#power');
  }
  function value(id, label, style = '', extra = '') {
    const node = byId(id);
    node.textContent = label;
    node.className = style;
    if (extra) {
      const small = document.createElement('small');
      small.textContent = extra;
      node.appendChild(small);
    }
  }
  function render(raw) {
    const data = Object.fromEntries(raw.trim().split(/\r?\n/).filter(line => /^[a-z]+=/.test(line)).map(line => line.split('=')));
    const { state, wifi, driver } = data;
    if (!state || !data.version || !driver || !wifi) throw new Error('Incomplete device status. Try refreshing.');
    mask = Number(data.permissions);
    byId('version').textContent = 'v' + data.version + ' · Experimental';
    const f = Number(data.freq), db = Number(data.rssi);
    const band = f > 5900 ? '6 GHz' : f > 4900 ? '5 GHz' : f > 2300 ? '2.4 GHz' : '';
    const signal = [band, db < 0 && db >= -120 ? db + ' dBm' : ''].filter(Boolean).join(' · ');
    value('wifi', ({connected:'Connected', enabled:'On', disabled:'Off'})[wifi] || 'Unknown',
      wifi === 'connected' ? 'good' : '', wifi === 'connected' ? signal : '');
    value('driver', ({stock:'Stock · 5.2.1.92C', port:'KIWI · 5.2.1.139P'})[driver] || 'Unknown', driver === 'port' ? 'good' : '');
    for (const [id, label] of [['wonder','Loaded'], ['server','Registered'], ['provider','Running']]) {
      if (state === 'reboot') {
        value(id, 'Unknown', 'attention');
        continue;
      }
      const ok = data[id] === '1';
      value(id, ok ? label : state === 'recovery' ? 'Unavailable' : 'Idle', ok ? 'good' : state === 'recovery' ? 'attention' : '');
    }
    value('permissions', mask === 0 ? 'Granted' : mask > 0 ? 'Needed' : 'Unavailable', mask === 0 ? 'good' : 'attention');
    switch (state) {
      case 'on':
        card(state, 'AirDrop ready', data.sender === 'idle' ? 'Sender idle · Open Quick Share' : 'Provider running', 'Turn off AirDrop',
          'Finish transfers and close Quick Share first. Turning off restores the stock driver and firmware.', 'disable');
        break;
      case 'off': {
        const ready = ['enabled', 'connected'].includes(wifi) && driver === 'stock' && mask === 0;
        card(state, 'AirDrop off', 'Using stock Wi-Fi', 'Turn on AirDrop', ready ?
          'Experimental driver and firmware swap. Wi-Fi will disconnect and the phone may crash.' :
          'Turn on Wi-Fi in Android settings, then refresh.', ready ? 'enable' : '');
        break;
      }
      case 'location':
        value('permissions', 'Needed', 'attention');
        card(state, 'Location required', 'AirDrop is off', 'Check permissions',
          'Allow approximate location for Mosey in Android app settings, then refresh. Wi-Fi uses it to check the country code.');
        break;
      case 'permissions':
        card(state, 'Set up access', 'AirDrop is off', 'Review permissions',
          'Grant access to the built-in Quick Share extension before turning on AirDrop.',
          Number.isInteger(mask) && mask > 0 && mask < 16 ? 'review' : '');
        break;
      case 'reboot':
        card(state, 'Reboot required', 'Radio recovery paused', 'Controls locked',
          'Restart your phone to restore stock Wi-Fi. Unloading the driver now could freeze the phone.');
        break;
      case 'recovery':
        card(state, 'Check session', wifi === 'enabled' ? 'Wi-Fi disconnected' : 'Some services are offline', 'Restore stock Wi-Fi',
          'Close Quick Share before restoring. If recovery fails, reboot your phone.', 'disable');
        break;
      case 'busy':
        card(state, 'Switching…', 'KernelSU is working', 'Please wait', 'Status refreshes automatically.');
        break;
      case 'conflict':
        card(state, 'Driver changed', 'Session not recognized', 'Controls locked', 'Reboot to restore stock Wi-Fi.');
        break;
      default:
        card('blocked', 'Unavailable', 'Setup incomplete', 'Controls locked',
          'Enable the module, reboot and unlock the owner profile. Check Recent activity.');
    }
  }
  function schedule() {
    clearTimeout(timer);
    if (!document.hidden && !running && !review.open) {
      timer = setTimeout(() => poll(), hero.dataset.state === 'busy' ? 2500 : 12000);
    }
  }
  async function poll(manual = false) {
    if (polling || running || review.open) return;
    const current = generation;
    polling = true;
    refresh.setAttribute('aria-busy', 'true');
    if (manual) message('');
    try {
      const raw = await execute('status');
      if (current === generation) render(raw);
    } catch (err) {
      if (current === generation) {
        card('blocked', 'Unavailable', 'Could not read status', 'Controls locked', 'Tap refresh to try again.');
        for (const id of ['wifi','driver','wonder','server','provider','permissions']) value(id, '—');
        message(err.message);
      }
    } finally {
      polling = false;
      refresh.setAttribute('aria-busy', 'false');
      if (current !== generation && !running) poll();
      else schedule();
    }
    if (manual && activity.open) loadLogs();
  }
  async function loadLogs() {
    const id = ++logRequest;
    let text;
    try { text = (await execute('logs')).trim() || 'No activity yet.'; }
    catch (err) { text = err.message; }
    if (id !== logRequest) return;
    const list = byId('logs');
    list.replaceChildren();
    for (const line of text.split(/\r?\n/).reverse()) {
      const row = document.createElement('li');
      const match = line.match(/^(\d{4}-\d\d-\d\d) (\d\d:\d\d:\d\d) (.*)$/);
      if (match) {
        const time = document.createElement('time');
        time.textContent = match[2];
        time.dateTime = match[1] + 'T' + match[2];
        row.appendChild(time);
      }
      const content = document.createElement('span');
      content.textContent = match ? match[3] : line;
      row.appendChild(content);
      list.appendChild(row);
    }
  }
  async function change(verb) {
    if (running) return;
    generation++;
    running = true;
    refresh.disabled = true;
    clearTimeout(timer);
    message('');
    const title = verb === 'enable' ? 'Starting…' : verb === 'disable' ? 'Restoring…' : 'Requesting…';
    card('busy', title, verb.startsWith('grant-') ? 'Checking access' : 'Switching drivers', 'Please wait',
      'Keep this window open until the operation finishes.');
    try { await execute(verb); }
    catch (err) { message(err.message); }
    finally {
      running = false;
      refresh.disabled = false;
      await poll();
      if (activity.open) loadLogs();
    }
  }
  toggle.addEventListener('click', () => {
    if (running || !operation) return;
    if (operation !== 'review') return change(operation);
    clearTimeout(timer);
    generation++;
    consent = mask;
    byId('needs').replaceChildren();
    permissions.forEach((name, index) => {
      if (!(consent & (1 << index))) return;
      const li = document.createElement('li');
      li.textContent = name;
      byId('needs').appendChild(li);
    });
    review.showModal();
  });
  byId('cancel').onclick = () => review.close();
  review.onclose = schedule;
  byId('grant').onclick = () => {
    if (!review.open || !consent) return;
    review.close();
    change('grant-' + consent);
    consent = 0;
  };
  activity.ontoggle = () => { if (activity.open) loadLogs(); };
  refresh.onclick = () => poll(true);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) clearTimeout(timer);
    else poll();
  });
  poll();
})();
