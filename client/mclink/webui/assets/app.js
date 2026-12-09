(() => {
    'use strict';

    const PAGES = ['home', 'rooms', 'network', 'logs', 'settings'];
    const PAGE_DEFAULTS = {
        home: '联机工作台', rooms: '房间大厅', network: '连接状态',
        logs: '运行日志', settings: '设置与账号'
    };
    const PAGE_TITLE_IDS = {
        home: 'home-title', rooms: 'rooms-title', network: 'network-title',
        logs: 'logs-title', settings: 'settings-title'
    };
    const STATUS_KEYS = [
        'state', 'role', 'path', 'nat', 'inbound', 'punch', 'room',
        'room_members', 'players', 'local_links', 'ping', 'peer_ping',
        'speed', 'traffic'
    ];
    // Six user-facing columns, exactly matching the directory header and the
    // home room panel. The room token stays in dataset.room and must not
    // create extra table cells.
    const ROOM_KEYS = [
        'display', 'owner', 'host_text', 'members', 'players_text', 'state_text'
    ];
    const CONNECTION_KEYS = [
        'peer', 'name', 'display_name', 'display_text', 'display_hint',
        'active_path', 'path', 'public_ip', 'direct_endpoint', 'addr',
        'rtt_ms', 'direct_rtt_ms', 'relay_rtt_ms', 'relay_ready',
        'direct_ready', 'switch_phase', 'channel', 'room_mode',
        'last_reason', 'generation', 'network_active_path', 'peer_ping_ms',
        'speed', 'traffic'
    ];
    const CONNECTION_KNOWN_KEYS = new Set(CONNECTION_KEYS);
    const CONNECTION_FIELD_LABELS = {
        peer: '对端 ID', name: '对端名称', display_name: '显示名称',
        display_text: '一句话摘要', display_hint: '状态判定',
        active_path: '实际路径', path: '路径', public_ip: '公网 IP',
        direct_endpoint: '直连端点', addr: '候选地址',
        rtt_ms: '往返延迟（RTT）', direct_rtt_ms: '直连 RTT',
        relay_rtt_ms: '中继 RTT', relay_ready: '中继就绪',
        direct_ready: '直连就绪', switch_phase: '切换阶段',
        channel: '通道类型', room_mode: '房间模式',
        last_reason: '最近原因', generation: '路径代次',
        network_active_path: '网络通道路径', peer_ping_ms: '对端延迟',
        speed: '实时速度', traffic: '累计流量'
    };
    const CONNECTION_EXTRA_LABELS = {
        label: '标签', ready: '就绪', state: '连接状态', status: '连接状态',
        transport: '传输方式', row_text: '阶段说明', stage_text: '阶段说明',
        stage: '阶段', epoch: '路径纪元', updated_at: '更新时间',
        session_id: '会话 ID', nat: '网络类型', inbound: '入站可达',
        punch: '打洞进度', filtering: '过滤策略'
    };
    // One field per fact. Duplicates (path vs active_path, name vs
    // display_name, the peer id already shown in the header) are omitted, and
    // empty values are not rendered at all.
    const CONNECTION_DETAIL_FIELDS = [
        ['public_ip', 'mono'],
        ['direct_endpoint', 'mono'], ['addr', 'mono'],
        ['rtt_ms', 'rtt'], ['direct_rtt_ms', 'rtt'],
        ['relay_rtt_ms', 'rtt'], ['peer_ping_ms', 'rtt'],
        ['backup_relay', 'backup'],
        ['switch_phase', 'phase'], ['channel', 'channel'],
        ['network_active_path', 'path'], ['room_mode', 'mode'],
        ['last_reason', 'reason'], ['relay_ready', 'ready'],
        ['direct_ready', 'ready'], ['generation', 'text'],
        ['speed', 'text'], ['traffic', 'text']
    ];
    const STATUS_GROUPS = [
        { title: '会话与角色', keys: ['state', 'role', 'room', 'local_links'] },
        { title: '通路与网络', keys: ['path', 'nat', 'inbound', 'punch', 'ping', 'peer_ping'] },
        { title: '房间与流量', keys: ['room_members', 'players', 'speed', 'traffic'] }
    ];
    const MEMBER_KEYS = [
        'username', 'name', 'display_name', 'client_id', 'member_id', 'id',
        'role', 'owner', 'host', 'self', 'state', 'status', 'players',
        'connections', 'ping', 'address'
    ];
    const FIELD_KEYS = {
        state: '状态', role: '身份', path: '通路', nat: '网络类型',
        inbound: '入站可达', punch: '打洞进度', room: '房间',
        room_members: '房间内在线', players: '已加入世界',
        local_links: '本地连接', ping: '中转延迟', peer_ping: '对端延迟',
        speed: '实时速度', traffic: '累计流量', display: '房间名',
        owner: '房主', host_text: '主机', members: '房间内在线',
        players_text: '已加入世界',
        state_text: '状态', username: '用户名', name: '名称',
        display_name: '显示名称', client_id: '客户端 ID', member_id: '成员 ID',
        id: 'ID', host: '主机', self: '当前用户', status: '状态',
        connections: '连接数', address: '地址', peer: '对端',
        display_text: '连接摘要', active_path: '当前通路',
        transport: '传输方式', ready: '已就绪', switch_phase: '切换阶段'
    };
    const THEME_STORAGE_KEY = 'craftlink.ui.theme';
    const TOKEN_STORAGE_KEY = 'craftlink.webui.token';
    const STATUS_LABELS = Object.fromEntries(STATUS_KEYS.map((key) => [key, FIELD_KEYS[key] || key]));

    const byId = (id) => document.getElementById(id);
    const all = (selector, root = document) => Array.from(root.querySelectorAll(selector));
    const isObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
    const clampText = (value) => value === null || value === undefined ? '' : String(value);

    let authToken = '';
    try {
        const initialURL = new URL(window.location.href);
        const queryToken = initialURL.searchParams.get('token');
        if (queryToken) {
            window.sessionStorage.setItem(TOKEN_STORAGE_KEY, queryToken);
            initialURL.searchParams.delete('token');
            window.history.replaceState(null, '', initialURL.pathname + initialURL.search + initialURL.hash);
        }
        authToken = window.sessionStorage.getItem(TOKEN_STORAGE_KEY) || '';
    } catch (_error) {
        authToken = '';
    }

    let currentState = null;
    let currentLanguage = 'zh';
    let currentTheme = 'system';
    let currentPage = PAGES.includes(window.location.hash.slice(1)) ? window.location.hash.slice(1) : 'home';
    let selectedRoom = '';
    let pollTimer = 0;
    let pollInFlight = false;
    let actionGeneration = 0;
    let sessionInvalid = false;
    let downloadPending = false;
    let membersOpen = false;
    let autoLoginShown = false;
    let labelsSignature = '';
    let drawerReturnFocus = null;
    const pendingActions = new Set();
    const seenNotifications = new Set();
    const renderCache = Object.create(null);
    const systemTheme = window.matchMedia('(prefers-color-scheme: dark)');
    const drawerMedia = window.matchMedia('(max-width: 960px)');

    try {
        const storedTheme = window.localStorage.getItem(THEME_STORAGE_KEY);
        if (['dark', 'light', 'system'].includes(storedTheme)) currentTheme = storedTheme;
    } catch (_error) {
        // The server preference remains authoritative once state arrives.
    }

    function t(key) {
        const source = clampText(key);
        const labels = currentState && isObject(currentState.labels) ? currentState.labels : {};
        if (Object.prototype.hasOwnProperty.call(labels, source)) {
            const translated = labels[source];
            return translated === null || translated === undefined || translated === '' ? source : String(translated);
        }
        return source;
    }

    function display(value, empty = '—') {
        if (value === null || value === undefined || value === '') return empty;
        if (typeof value === 'boolean') return value ? 'true' : 'false';
        if (typeof value === 'object') {
            try { return JSON.stringify(value); } catch (_error) { return String(value); }
        }
        return String(value);
    }

    function setText(target, value, empty = '—') {
        const element = typeof target === 'string' ? byId(target) : target;
        if (!element) return;
        const text = display(value, empty);
        if (element.textContent !== text) element.textContent = text;
    }

    function setInputValue(element, value) {
        if (!element || document.activeElement === element) return;
        const next = value === null || value === undefined ? '' : String(value);
        if (element.value !== next) element.value = next;
    }

    function element(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined) node.textContent = clampText(text);
        return node;
    }

    function icon(name, className = 'icon') {
        const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
        svg.setAttribute('class', className);
        svg.setAttribute('aria-hidden', 'true');
        const use = document.createElementNS('http://www.w3.org/2000/svg', 'use');
        use.setAttribute('href', '#icon-' + name);
        svg.appendChild(use);
        return svg;
    }

    function fieldLabel(key) {
        return t(FIELD_KEYS[key] || key);
    }

    function orderedKeys(rows, preferred) {
        const keys = [];
        const add = (key) => {
            if (key && !keys.includes(key)) keys.push(key);
        };
        preferred.forEach(add);
        rows.forEach((row) => {
            if (isObject(row)) Object.keys(row).forEach(add);
        });
        return keys;
    }

    function signature(value) {
        try { return JSON.stringify(value); } catch (_error) { return String(value); }
    }

    function toneFromText(value) {
        const text = clampText(value).toLowerCase();
        if (/error|failed|failure|offline|closed|bad|错误|失败|异常|离线|不可用|断开/.test(text)) return 'bad';
        if (/online|connected|direct|ready|正常|已连接|已直连|可用|在线|成功|运行中|已启动|已就绪/.test(text)) return 'ok';
        if (/connecting|waiting|testing|warn|连接中|等待|测试|打洞|重连|未测试|启动中|建立中/.test(text)) return 'warn';
        return 'muted';
    }

    function setTone(element, tone) {
        if (!element) return;
        element.classList.remove('ok', 'warn', 'bad', 'muted');
        element.classList.add(tone);
    }

    function connectionPathLabel(value) {
        const raw = clampText(value);
        const labels = {
            relay: '中继', direct: 'P2P 直连', mixed: '混合路径／切换中',
            transitioning: '正在同步路径', unknown: '等待路径确认',
            reconnecting: '路径恢复中', none: '尚未连接'
        };
        return labels[raw] || display(value);
    }

    function connectionPhaseLabel(value) {
        const raw = clampText(value);
        const labels = {
            relay: '中继承载', preparing: '准备切换直连', ready: '直连待切换',
            direct: '已切换直连', retry_wait: '等待重试', ended: '连接已结束'
        };
        return labels[raw] || display(value);
    }

    function connectionChannelLabel(value) {
        const raw = clampText(value);
        const labels = { data: '游戏连接', network: '网络隧道' };
        return labels[raw] || display(value);
    }

    function connectionModeLabel(value) {
        const raw = clampText(value);
        const labels = { relay: '中继模式', stun: 'P2P 直连模式', auto: '自动协商模式' };
        return labels[raw] || display(value);
    }

    function connectionReasonLabel(value) {
        const raw = clampText(value);
        const labels = {
            relay_first: '先使用中继建立连接', direct_verified: '直连验证通过',
            direct_unverified: '直连尚未验证', relay_recovery: '正在恢复中继通道',
            peer_not_ready: '对端尚未就绪', fallback: '已回退到中继'
        };
        return labels[raw] || display(value);
    }

    function connectionHintLabel(value) {
        const raw = clampText(value).toLowerCase();
        const labels = { ok: '正常', warn: '需关注', bad: '异常', muted: '待确认' };
        return labels[raw] || display(value);
    }

    function readableFieldLabel(key) {
        const raw = clampText(key);
        const known = CONNECTION_FIELD_LABELS[raw] || CONNECTION_EXTRA_LABELS[raw];
        if (known) return t(known);
        const words = raw
            .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
            .replace(/[_-]+/g, ' ')
            .trim();
        if (!words) return t('其他指标');
        return words.charAt(0).toUpperCase() + words.slice(1);
    }

    function formatReadyValue(value) {
        if (value === true) return '已就绪';
        if (value === false) return '未就绪';
        return display(value);
    }

    function formatRttValue(value) {
        if (typeof value === 'number' && Number.isFinite(value)) {
            const precision = value < 10 ? 1 : 0;
            return value.toFixed(precision) + ' ms';
        }
        return display(value);
    }

    function connectionTone(item) {
        const hint = clampText(item.display_hint).toLowerCase();
        if (['ok', 'warn', 'bad', 'muted'].includes(hint)) return hint;
        const path = clampText(item.active_path || item.path).toLowerCase();
        if (path === 'direct' || path === 'relay') return 'ok';
        if (['mixed', 'transitioning', 'reconnecting'].includes(path)) return 'warn';
        if (path === 'none' || !path) return 'muted';
        return toneFromText(item.display_text || item.active_path || item.path);
    }

    function connectionBackupRelayText(item) {
        const ready = item.relay_ready === true;
        const path = clampText(item.active_path || item.path).toLowerCase();
        if (ready && path === 'direct') return '已就绪，可随时接管';
        if (ready) return '已就绪';
        if (path === 'direct') return '恢复中';
        if (path === 'relay') return '当前正在承载';
        return '未就绪';
    }

    function connectionFieldValue(item, key, type) {
        if (key === 'backup_relay') return connectionBackupRelayText(item);
        const value = item[key];
        if (value === undefined || value === null || value === '') return '';
        if (type === 'path') return connectionPathLabel(value);
        if (type === 'phase') return connectionPhaseLabel(value);
        if (type === 'channel') return connectionChannelLabel(value);
        if (type === 'mode') return connectionModeLabel(value);
        if (type === 'reason') return connectionReasonLabel(value);
        if (type === 'hint') return connectionHintLabel(value);
        if (type === 'ready') return formatReadyValue(value);
        if (type === 'rtt') return formatRttValue(value);
        return display(value);
    }

    /** A field is omitted entirely when it carries no information. */
    function connectionFieldHasValue(item, key, type) {
        if (key === 'backup_relay') return connectionBackupRelayText(item) !== '';
        const value = item[key];
        if (value === undefined || value === null || value === '') return false;
        if (type === 'ready') return value === true || value === false;
        return true;
    }

    function statusMetricTone(key, value) {
        const text = clampText(value);
        if (key === 'state') return toneFromText(text);
        if (key === 'path') {
            if (/失败|错误|异常|不可用/.test(text)) return 'bad';
            if (/重连|恢复|切换|等待|连接中/.test(text)) return 'warn';
            if (/直连|中继|已连接|正常/.test(text)) return 'ok';
            return 'muted';
        }
        if (key === 'punch') {
            if (/失败|错误/.test(text)) return 'bad';
            if (/成功|完成|就绪|已建立/.test(text)) return 'ok';
            if (/打洞|进行|等待/.test(text)) return 'warn';
            return 'muted';
        }
        if (key === 'inbound') {
            if (/失败|不可达/.test(text)) return 'bad';
            if (/可达|成功/.test(text)) return 'ok';
            if (/受限|等待/.test(text)) return 'warn';
            return 'muted';
        }
        return 'muted';
    }

    function applyTheme(preference, persist = false) {
        currentTheme = ['dark', 'light', 'system'].includes(preference) ? preference : 'system';
        const resolved = currentTheme === 'system' ? (systemTheme.matches ? 'dark' : 'light') : currentTheme;
        document.documentElement.dataset.theme = resolved;
        document.documentElement.dataset.themePreference = currentTheme;
        const themeMeta = document.querySelector('meta[name="theme-color"]');
        if (themeMeta) themeMeta.setAttribute('content', resolved === 'dark' ? '#0a0f16' : '#edf2f8');
        if (persist) {
            try { window.localStorage.setItem(THEME_STORAGE_KEY, currentTheme); } catch (_error) { /* optional preference */ }
        }
    }

    function applyStaticTranslations() {
        all('[data-i18n]').forEach((node) => { node.textContent = t(node.dataset.i18n); });
        all('[data-i18n-placeholder]').forEach((node) => { node.placeholder = t(node.dataset.i18nPlaceholder); });
        all('[data-i18n-title]').forEach((node) => { node.title = t(node.dataset.i18nTitle); });
        all('[data-i18n-aria-label]').forEach((node) => { node.setAttribute('aria-label', t(node.dataset.i18nAriaLabel)); });
        const pages = currentState && isObject(currentState.pages) ? currentState.pages : {};
        PAGES.forEach((page) => {
            const title = t(pages[page] || PAGE_DEFAULTS[page]);
            setText(byId(PAGE_TITLE_IDS[page]), title);
            all('[data-nav-label="' + page + '"]').forEach((node) => setText(node, title));
        });
        const activeTitle = t(pages[currentPage] || PAGE_DEFAULTS[currentPage]);
        setText('topbar-page', activeTitle);
        document.title = 'CraftLink · ' + activeTitle;
        document.documentElement.lang = ({ zh: 'zh-CN', en: 'en', ja: 'ja' })[currentLanguage] || 'zh-CN';
    }

    function showPage(page, updateURL = true) {
        currentPage = PAGES.includes(page) ? page : 'home';
        all('[data-page]').forEach((section) => {
            const active = section.dataset.page === currentPage;
            section.hidden = !active;
            section.classList.toggle('active', active);
        });
        all('[data-page-target]').forEach((control) => {
            if (!control.classList.contains('nav-link')) return;
            const active = control.dataset.pageTarget === currentPage;
            control.classList.toggle('active', active);
            if (active) control.setAttribute('aria-current', 'page');
            else control.removeAttribute('aria-current');
        });
        if (updateURL) {
            const url = window.location.pathname + window.location.search + '#' + currentPage;
            window.history.replaceState(null, '', url);
        }
        applyStaticTranslations();
        closeDrawer(false);
        if (currentPage === 'logs') {
            const log = byId('log-output');
            if (log) log.scrollTop = log.scrollHeight;
        }
    }

    function openDrawer() {
        // The Studio uses a top navigation on desktop and a fixed bottom
        // navigation on small screens; there is intentionally no sidebar.
        return;
    }

    function closeDrawer(_restoreFocus = true) {
        // Kept as a no-op compatibility hook for showPage().
        return;
    }

    function syncDrawer() {
        return;
    }

    let dockVisibilityFrame = 0;

    /** Keep every control reachable: fixed chrome must never cover content. */
    function updateDockVisibility() {
        const scroller = document.scrollingElement;
        const nearBottom = scroller
            && scroller.scrollHeight > window.innerHeight + 120
            && scroller.scrollTop + window.innerHeight >= scroller.scrollHeight - 120;
        const dialogOpen = Boolean(document.querySelector('dialog[open]'));
        const dock = document.querySelector('.action-dock');
        const nav = document.querySelector('.studio-nav');
        const dockRect = dock ? dock.getBoundingClientRect() : null;
        const navRect = nav ? nav.getBoundingClientRect() : null;
        let dockOverlap = false;
        let navOverlap = false;

        // A threshold is not enough: the document grows as live data arrives.
        // Check actual controls so fixed chrome cannot block any action.
        document.querySelectorAll('.page:not([hidden]) button, .page:not([hidden]) input, .page:not([hidden]) select, .page:not([hidden]) a').forEach((element) => {
            if (dockOverlap && navOverlap) return;
            const rect = element.getBoundingClientRect();
            if (!rect.width || !rect.height || rect.bottom < 0 || rect.top > window.innerHeight) return;
            if (dockRect && rect.left < dockRect.right - 2 && rect.right > dockRect.left + 2
                && rect.top < dockRect.bottom - 2 && rect.bottom > dockRect.top + 2) {
                dockOverlap = true;
            }
            if (navRect && rect.left < navRect.right - 2 && rect.right > navRect.left + 2
                && rect.top < navRect.bottom - 2 && rect.bottom > navRect.top + 2) {
                navOverlap = true;
            }
        });

        document.body.classList.toggle('dock-hidden', Boolean(nearBottom || dialogOpen || dockOverlap));
        document.body.classList.toggle('nav-hidden', Boolean(nearBottom || dialogOpen || navOverlap));
        document.body.classList.toggle('modal-open', dialogOpen);
    }

    function scheduleDockVisibility() {
        if (dockVisibilityFrame) return;
        dockVisibilityFrame = window.requestAnimationFrame(() => {
            dockVisibilityFrame = 0;
            updateDockVisibility();
        });
    }

    async function requestJSON(url, options = {}) {
        const headers = new Headers(options.headers || {});
        headers.set('Accept', 'application/json');
        headers.set('X-CraftLink-Token', authToken);
        if (options.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
        const response = await window.fetch(url, { ...options, headers, credentials: 'same-origin' });
        const text = await response.text();
        let data = null;
        if (text) {
            try { data = JSON.parse(text); }
            catch (_error) { throw new Error(t('服务器返回了无效响应')); }
        }
        return { response, data };
    }

    function responseMessage(data, response) {
        if (data && (data.message || data.error)) return String(data.message || data.error);
        return t('请求失败') + (response ? ' (' + response.status + ')' : '');
    }

    function showSync(message) {
        if (!message) {
            byId('sync-banner').hidden = true;
            setText('sync-message', '', '');
            return;
        }
        setText('sync-message', message, '');
        byId('sync-banner').hidden = false;
    }

    function handleSessionExpired() {
        const first = !sessionInvalid;
        sessionInvalid = true;
        showSync(t('会话已失效，请重新打开本机客户端提供的链接。'));
        if (first) notify(t('会话已失效'), 'error');
    }

    function notify(message, kind = 'info', title = '') {
        const region = byId('toast-region');
        while (region.children.length >= 5) region.firstElementChild.remove();
        const toast = element('article', 'toast ' + kind);
        toast.setAttribute('role', kind === 'error' ? 'alert' : 'status');
        const marker = element('span', 'toast-marker');
        const body = element('div', 'toast-body');
        const heading = element('strong', 'toast-title', title || message);
        body.appendChild(heading);
        if (title && message) body.appendChild(element('p', 'toast-message', message));
        const close = element('button', 'toast-close');
        close.type = 'button';
        close.setAttribute('aria-label', t('关闭'));
        close.appendChild(icon('close'));
        toast.append(marker, body, close);
        region.appendChild(toast);
        const remove = () => {
            if (!toast.isConnected) return;
            toast.classList.add('leaving');
            window.setTimeout(() => toast.remove(), 160);
        };
        close.addEventListener('click', remove);
        window.setTimeout(remove, kind === 'error' ? 8000 : 5200);
        return toast;
    }

    function processNotifications(notifications) {
        if (!Array.isArray(notifications)) return;
        notifications.forEach((notice) => {
            if (!isObject(notice)) return;
            const id = display(notice.id, signature(notice));
            if (seenNotifications.has(id)) return;
            seenNotifications.add(id);
            if (seenNotifications.size > 300) seenNotifications.delete(seenNotifications.values().next().value);
            const kind = ['error', 'success', 'warn', 'info'].includes(notice.kind) ? notice.kind : 'info';
            notify(display(notice.message, ''), kind, display(notice.title, ''));
        });
    }

    async function copyText(text) {
        const value = clampText(text);
        if (!value) return false;
        if (navigator.clipboard && window.isSecureContext) {
            try { await navigator.clipboard.writeText(value); return true; } catch (_error) { /* fallback below */ }
        }
        const area = element('textarea', 'clipboard-fallback');
        area.value = value;
        area.readOnly = true;
        area.setAttribute('aria-hidden', 'true');
        document.body.appendChild(area);
        area.select();
        area.setSelectionRange(0, area.value.length);
        let copied = false;
        try { copied = document.execCommand('copy'); } catch (_error) { copied = false; }
        area.remove();
        return copied;
    }

    const confirmationQueue = [];
    let activeConfirmation = null;

    function askConfirmation(message, title = '') {
        return new Promise((resolve) => {
            confirmationQueue.push({ message, title, resolve });
            pumpConfirmation();
        });
    }

    function pumpConfirmation() {
        if (activeConfirmation || !confirmationQueue.length) return;
        activeConfirmation = confirmationQueue.shift();
        setText('confirm-title', activeConfirmation.title || t('确认操作'));
        setText('confirm-message', activeConfirmation.message || t('确定要继续吗？'), '');
        const dialog = byId('confirm-dialog');
        dialog.returnValue = '';
        showDialog(dialog);
        byId('confirm-accept').focus();
    }

    function showDialog(dialog) {
        if (!dialog || dialog.open) return;
        document.body.classList.add('modal-open');
        scheduleDockVisibility();
        if (typeof dialog.showModal === 'function') {
            try { dialog.showModal(); return; } catch (_error) { /* older webview fallback */ }
        }
        dialog.setAttribute('open', '');
    }

    function closeDialog(dialog) {
        if (!dialog || !dialog.open) return;
        if (typeof dialog.close === 'function') dialog.close();
        else dialog.removeAttribute('open');
        // Native close events do not bubble, so also schedule from this helper.
        window.requestAnimationFrame(scheduleDockVisibility);
    }

    function setDialogBusy(dialog, busy) {
        if (!dialog) return;
        dialog.dataset.busy = busy ? 'true' : 'false';
        const fieldset = dialog.querySelector('fieldset');
        if (fieldset) fieldset.disabled = busy;
        all('[data-dialog-close]', dialog).forEach((button) => { button.disabled = busy; });
        const submit = dialog.querySelector('button[type="submit"].busy-button');
        if (submit) {
            submit.disabled = busy;
            submit.setAttribute('aria-busy', busy ? 'true' : 'false');
            const spinner = submit.querySelector('.spinner');
            if (spinner) spinner.hidden = !busy;
            const label = submit.querySelector('.button-label');
            if (label) {
                if (!label.dataset.idleLabel) label.dataset.idleLabel = label.textContent;
                label.textContent = busy ? t('请稍候…') : t(label.dataset.idleLabel);
            }
        }
    }

    function actionDisabled(control, key) {
        const buttons = currentState && isObject(currentState.buttons) ? currentState.buttons : {};
        const pendingKey = control.dataset.pendingKey || key;
        return buttons[key] === 'disabled' || pendingActions.has(key) || pendingActions.has(pendingKey);
    }

    function renderButtonStates() {
        all('[data-button-key]').forEach((control) => {
            control.disabled = actionDisabled(control, control.dataset.buttonKey);
            const busy = pendingActions.has(control.dataset.pendingKey || control.dataset.buttonKey);
            control.classList.toggle('is-busy', busy);
            control.setAttribute('aria-busy', busy ? 'true' : 'false');
        });
        const account = currentState && isObject(currentState.account) ? currentState.account : {};
        byId('login-open').disabled = pendingActions.has('login');
        const loginLabel = byId('login-open').querySelector('span');
        if (loginLabel) loginLabel.textContent = account.logged_in ? t('切换账号') : t('登录');
        const joinSelected = byId('join-selected');
        const buttons = currentState && isObject(currentState.buttons) ? currentState.buttons : {};
        joinSelected.disabled = !selectedRoom || pendingActions.has('join_selected') || buttons.join_selected === 'disabled' || buttons.join_room === 'disabled';
        const copyAddress = document.querySelector('[data-action="copy_address"]');
        if (copyAddress) copyAddress.disabled = !currentState || !currentState.address || pendingActions.has('copy_address');
        byId('download-logs').disabled = downloadPending;
        byId('download-logs').setAttribute('aria-busy', downloadPending ? 'true' : 'false');
    }

    async function runAction(action, payload = null, options = {}) {
        const key = options.key || action;
        if (pendingActions.has(key)) return false;
        pendingActions.add(key);
        actionGeneration += 1;
        renderButtonStates();
        if (options.dialog) setDialogBusy(options.dialog, true);
        if (options.statusElement && options.busyMessage) setText(options.statusElement, options.busyMessage, '');
        const body = { action };
        if (payload && Object.keys(payload).length) body.payload = payload;
        if (options.confirmed) body.confirmed = true;
        let response;
        let data;
        try {
            ({ response, data } = await requestJSON('/api/action', {
                method: 'POST', body: JSON.stringify(body)
            }));
        } catch (error) {
            if (!options.suppressErrors) notify(error.message || t('网络异常，请稍后重试'), 'error');
            if (options.statusElement) setText(options.statusElement, error.message || t('网络异常，请稍后重试'), '');
            return false;
        } finally {
            pendingActions.delete(key);
            if (options.dialog) setDialogBusy(options.dialog, false);
            renderButtonStates();
            if (membersOpen) renderMembers(true);
        }
        if (response.status === 401) {
            handleSessionExpired();
            return false;
        }
        if (response.status === 409 && data && data.code === 'confirmation_required') {
            const accepted = await askConfirmation(responseMessage(data, response));
            if (!accepted) return false;
            return runAction(action, payload, { ...options, confirmed: true });
        }
        if (!response.ok || !data || data.ok !== true) {
            const message = responseMessage(data, response);
            if (!options.suppressErrors) notify(message, 'error');
            if (options.statusElement) setText(options.statusElement, message, '');
            return false;
        }
        if (isObject(data.state)) applyState(data.state);
        if (options.statusElement) setText(options.statusElement, data.message || '', '');
        if (options.copy) {
            const fallback = typeof options.copyFallback === 'function' ? options.copyFallback() : options.copyFallback;
            const clipboard = data.result && data.result.clipboard !== undefined ? data.result.clipboard : fallback;
            const copied = await copyText(clipboard);
            notify(copied ? (data.message || t('已复制到剪贴板')) : t('复制失败，请手动复制'), copied ? 'success' : 'error');
        } else if (!options.silent && data.message) {
            notify(data.message, 'success');
        }
        if (typeof options.onSuccess === 'function') options.onSuccess(data);
        return true;
    }

    // The room directory and the home panel share one field vocabulary.
    const ROOM_DETAIL_KEYS = ['display', 'owner', 'host_text', 'members', 'players_text', 'state_text'];

    function renderHome() {
        const state = currentState || {};
        const status = isObject(state.status) ? state.status : {};
        setText('home-state', status.state);
        setText('home-path', status.path);
        setText('home-address', state.address);
        setText('home-role', status.role);
        setText('home-ping', status.ping);
        setText('home-peer-ping', status.peer_ping);
        setText('home-speed', status.speed);
        setText('home-traffic', status.traffic);
        setTone(byId('home-state-dot'), toneFromText(status.state));
        setTone(byId('sidebar-live-dot'), sessionInvalid ? 'bad' : 'ok');
        all('[data-action="mode"]').forEach((button) => {
            const selected = state.config && button.dataset.value === state.config.mode;
            button.classList.toggle('selected', selected);
            button.setAttribute('aria-pressed', selected ? 'true' : 'false');
        });
        const room = isObject(state.room) ? state.room : null;
        setText('home-room-summary', room ? (room.display || room.room || status.room) : t('尚未加入房间。输入房间名，创建新房间或加入朋友的房间。'));
        const details = byId('current-room-details');
        const roomSignature = signature(room) + '|' + labelsSignature;
        if (renderCache.homeRoom !== roomSignature) {
            renderCache.homeRoom = roomSignature;
            details.replaceChildren();
            details.hidden = !room;
            if (room) {
                // A FIXED display list. orderedKeys() appends every extra key of
                // the object, which leaked raw engine fields (owner_name,
                // world_players, is_owner, ...) into the interface.
                const list = element('dl', 'room-detail-list');
                const fields = ROOM_DETAIL_KEYS.map((key) => [key, fieldLabel(key)]);
                fields.forEach(([key, label]) => {
                    const value = room[key];
                    if (value === undefined || value === null || value === '') return;
                    const item = element('div', 'room-detail');
                    item.append(element('dt', '', label), element('dd', '', display(value)));
                    list.appendChild(item);
                });
                details.appendChild(list);

                // One readable sentence about this room's role, so the panel
                // does not leave the user to interpret the numbers alone.
                const roleLine = element('p', 'room-role-line');
                const format = (key, host) => t(key).replace('%s', host);
                if (room.role === 'owner') {
                    roleLine.textContent = room.host_claimed
                        ? format('你是房主，当前由 %s 持有主机身份。', display(room.host_text))
                        : t('你是房主，还没有主机身份；认领后朋友才能进入你的世界。');
                } else if (room.role === 'host') {
                    roleLine.textContent = t('你持有主机身份，玩家连接后即可进入你的世界。');
                } else if (room.host_claimed) {
                    roleLine.textContent = format('你是房间成员，主机身份由 %s 持有。', display(room.host_text));
                } else {
                    roleLine.textContent = t('你是房间成员，当前还没有人认领主机身份。');
                }
                details.appendChild(roleLine);
            }
        }
    }

    function renderHeaderAndAccount() {
        const state = currentState || {};
        const account = isObject(state.account) ? state.account : {};
        const room = isObject(state.room) ? state.room : null;
        setText('server-status', state.server_status || t('未测试'));
        setTone(byId('server-status-dot'), toneFromText(state.server_status));
        byId('server-badge').title = display(state.server_status, t('未测试'));
        setText('header-room', room ? (room.display || room.room) : t('未加入房间'));
        const username = account.logged_in ? (account.username || account.label) : t('未登录');
        setText('header-account', username);
        setText('header-role', account.logged_in ? (account.role || account.label || t('玩家')) : t('未登录'));
        const avatarText = Array.from(clampText(account.logged_in ? account.username : '?'))[0] || '?';
        setText('account-avatar', avatarText.toUpperCase());
        setText('settings-account-avatar', avatarText.toUpperCase());
        setText('settings-account-label', account.logged_in ? (account.label || account.username) : t('未登录'));
        setText('settings-account-hint', account.hint || '', '');
        const metaSignature = signature(account) + '|' + labelsSignature;
        if (renderCache.accountMeta !== metaSignature) {
            renderCache.accountMeta = metaSignature;
            const meta = byId('account-meta');
            meta.replaceChildren();
            [['server', '服务器'], ['protocol', '协议'], ['role', '身份'], ['self_ops', '自助操作']].forEach(([key, label]) => {
                if (account[key] === undefined || account[key] === null || account[key] === '') return;
                const chip = element('span', 'meta-chip', t(label) + ': ' + display(account[key]));
                meta.appendChild(chip);
            });
        }
        const version = display(state.version, t('本机'));
        const versionLabel = version === 'LOCAL' ? t('本机') : (/^v/i.test(version) ? version : 'v' + version);
        setText('sidebar-version', versionLabel);
        setText('app-version', versionLabel);
    }

    function renderForms() {
        const config = currentState && isObject(currentState.config) ? currentState.config : {};
        const account = currentState && isObject(currentState.account) ? currentState.account : {};
        setInputValue(byId('room-name'), config.room);
        setInputValue(byId('server-host'), config.server_host);
        setInputValue(byId('server-port'), config.server_port);
        setInputValue(byId('mc-port'), config.mc_port);
        setInputValue(byId('local-port'), config.local_port);
        setInputValue(byId('max-players'), config.max_players);
        setInputValue(byId('language-select'), config.ui_language || currentLanguage);
        setInputValue(byId('theme-select'), config.ui_theme || currentTheme);
        if (!byId('login-dialog').open) {
            setInputValue(byId('login-host'), config.server_host);
            setInputValue(byId('login-port'), config.server_port);
            if (!byId('login-username').value) setInputValue(byId('login-username'), account.username);
        }
    }

    function buildTableHead(head, keys, options = {}) {
        const row = element('tr');
        if (options.select) row.appendChild(element('th', 'select-column', t('选择')));
        keys.forEach((key) => {
            const cell = element('th', '', fieldLabel(key));
            cell.scope = 'col';
            cell.dataset.key = key;
            row.appendChild(cell);
        });
        if (options.actions) row.appendChild(element('th', 'action-column', t('操作')));
        head.replaceChildren(row);
        return (options.select ? 1 : 0) + keys.length + (options.actions ? 1 : 0);
    }

    function emptyTableRow(body, columns, message) {
        const row = element('tr', 'empty-row');
        const cell = element('td', 'empty-cell', message);
        cell.colSpan = Math.max(1, columns);
        row.appendChild(cell);
        body.replaceChildren(row);
    }

    function renderRooms(force = false) {
        const state = currentState || {};
        const rooms = Array.isArray(state.rooms) ? state.rooms.filter(isObject) : [];
        const cacheKey = signature(rooms) + '|' + labelsSignature + '|' + selectedRoom;
        if (!force && renderCache.rooms === cacheKey) return;
        renderCache.rooms = cacheKey;
        if (selectedRoom && !rooms.some((room) => clampText(room.room) === selectedRoom)) selectedRoom = '';
        const keys = [...ROOM_KEYS];
        const columns = buildTableHead(byId('rooms-head'), keys);
        const body = byId('rooms-body');
        if (!rooms.length) {
            emptyTableRow(body, columns, state.room_list_hint || t('暂无房间'));
        } else {
            const fragment = document.createDocumentFragment();
            rooms.forEach((room) => {
                const roomID = clampText(room.room);
                const row = element('tr', 'room-row');
                row.dataset.room = roomID;
                row.tabIndex = 0;
                row.setAttribute('aria-selected', roomID === selectedRoom ? 'true' : 'false');
                row.classList.toggle('selected', roomID === selectedRoom);
                const account = isObject(state.account) ? state.account : {};
                if (account.logged_in && room.owner && room.owner === account.username) row.classList.add('mine');
                if (Number(room.players) > 0) row.classList.add('busy');
                keys.forEach((key) => {
                    const value = key === 'display' ? (room.display || room.room) : room[key];
                    const cell = element('td', key === 'display' ? 'primary-cell' : '', display(value));
                    cell.dataset.label = fieldLabel(key);
                    row.appendChild(cell);
                });
                fragment.appendChild(row);
            });
            body.replaceChildren(fragment);
        }
        setText('room-list-hint', state.room_list_hint || (rooms.length ? t('选中一行后即可加入') : t('暂无房间')));
        renderButtonStates();
    }

    function selectRoom(roomID, focusInput = false) {
        selectedRoom = clampText(roomID);
        all('#rooms-body tr[data-room]').forEach((row) => {
            const selected = row.dataset.room === selectedRoom;
            row.classList.toggle('selected', selected);
            row.setAttribute('aria-selected', selected ? 'true' : 'false');
        });
        const rooms = currentState && Array.isArray(currentState.rooms) ? currentState.rooms : [];
        const room = rooms.find((item) => clampText(item.room) === selectedRoom);
        if (room && focusInput) setInputValue(byId('room-name'), room.display || room.room);
        renderButtonStates();
    }

    function renderStatus() {
        const state = currentState || {};
        const status = isObject(state.status) ? state.status : (isObject(state.status_vars) ? state.status_vars : {});
        const cacheKey = signature(status) + '|' + labelsSignature;
        if (renderCache.status === cacheKey) return;
        renderCache.status = cacheKey;
        const groups = byId('status-grid');
        if (!groups) return;
        const fragment = document.createDocumentFragment();
        STATUS_GROUPS.forEach((group) => {
            const section = element('section', 'card status-group');
            section.appendChild(element('h3', '', t(group.title)));
            const metrics = element('div', 'status-grid');
            group.keys.forEach((key) => {
                const rawValue = status[key];
                const item = element('div', 'status-item');
                item.dataset.statusKey = key;
                const label = element('span', 'status-item-label', t(STATUS_LABELS[key] || FIELD_KEYS[key] || key));
                const value = element('strong', 'status-item-value', display(rawValue));
                value.title = display(rawValue, '');
                setTone(value, statusMetricTone(key, rawValue));
                item.append(label, value);
                metrics.appendChild(item);
            });
            section.appendChild(metrics);
            fragment.appendChild(section);
        });
        groups.replaceChildren(fragment);
    }

    function renderConnections(force = false) {
        const rows = currentState && Array.isArray(currentState.connection_rows) ? currentState.connection_rows.filter(isObject) : [];
        const cacheKey = signature(rows) + '|' + labelsSignature;
        if (!force && renderCache.connections === cacheKey) return;
        renderCache.connections = cacheKey;
        const list = byId('connections-list');
        if (!list) return;
        if (!rows.length) {
            const empty = element('li', 'empty-state', t('暂无连接详情'));
            list.replaceChildren(empty);
            return;
        }
        const fragment = document.createDocumentFragment();
        rows.forEach((item) => {
            const tone = connectionTone(item);
            const listItem = element('li');
            const card = element('article', 'connection-card tone-' + tone);
            const head = element('header', 'connection-head');
            const identity = element('div', 'connection-identity');
            const peerName = item.display_name || item.name || item.peer || '';
            if (peerName) {
                identity.appendChild(element('h3', 'connection-peer', display(peerName)));
            } else {
                identity.appendChild(element('h3', 'connection-peer', t('未识别对端')));
            }
            // The backend summary repeats the structured fields below it, so it
            // is only used when there is nothing structured to show.
            const hasStructuredDetails = CONNECTION_DETAIL_FIELDS.some(([key, type]) => connectionFieldHasValue(item, key, type));
            if (!hasStructuredDetails && item.display_text) {
                identity.appendChild(element('p', 'connection-summary', display(item.display_text)));
            }
            const badges = element('div', 'connection-badges');
            const statusBadge = element('span', 'badge ' + (tone === 'muted' ? 'info' : tone), connectionHintLabel(item.display_hint || tone));
            const pathBadge = element('span', 'badge info', connectionPathLabel(item.active_path || item.path));
            badges.append(statusBadge, pathBadge);
            head.append(identity, badges);

            const fields = element('dl', 'connection-fields');
            CONNECTION_DETAIL_FIELDS.forEach(([key, type]) => {
                if (!connectionFieldHasValue(item, key, type)) return;
                const field = element('div', 'connection-field');
                const label = key === 'backup_relay' ? t('备用中继') : t(CONNECTION_FIELD_LABELS[key] || readableFieldLabel(key));
                const value = element('dd', type === 'mono' ? '' : 'text-value', connectionFieldValue(item, key, type));
                field.append(element('dt', '', label), value);
                fields.appendChild(field);
            });

            const extraKeys = Object.keys(item).filter((key) => !CONNECTION_KNOWN_KEYS.has(key));
            card.append(head, fields);
            if (extraKeys.length) {
                const extra = element('div', 'connection-extra');
                extra.appendChild(element('h4', '', t('其他指标')));
                const extraFields = element('dl', 'connection-fields');
                extraKeys.forEach((key) => {
                    const field = element('div', 'connection-field');
                    const rawValue = item[key];
                    const valueSource = isObject(rawValue) && rawValue.label !== undefined
                        ? (rawValue.value !== undefined ? rawValue.value : rawValue)
                        : rawValue;
                    const label = key === 'label'
                        ? t('标签')
                        : (isObject(rawValue) && rawValue.label !== undefined
                            ? display(rawValue.label)
                            : readableFieldLabel(key));
                    const value = element('dd', 'text-value', display(valueSource));
                    field.append(element('dt', '', label), value);
                    extraFields.appendChild(field);
                });
                extra.appendChild(extraFields);
                card.appendChild(extra);
            }
            listItem.appendChild(card);
            fragment.appendChild(listItem);
        });
        list.replaceChildren(fragment);
    }

    function memberTarget(member) {
        const keys = ['key', 'target', 'client_id', 'member_id', 'id', 'username', 'name'];
        for (const key of keys) {
            if (member[key] !== undefined && member[key] !== null && member[key] !== '') return clampText(member[key]);
        }
        return '';
    }

    function renderMembers(force = false) {
        const rows = currentState && Array.isArray(currentState.members) ? currentState.members.filter(isObject) : [];
        const cacheKey = signature(rows) + '|' + labelsSignature + '|' + Array.from(pendingActions).join(',');
        if (!force && renderCache.members === cacheKey) return;
        renderCache.members = cacheKey;
        const keys = orderedKeys(rows, MEMBER_KEYS);
        const columns = buildTableHead(byId('members-head'), keys, { actions: true });
        const body = byId('members-body');
        if (!rows.length) {
            emptyTableRow(body, columns, t('暂无房间成员'));
            return;
        }
        const fragment = document.createDocumentFragment();
        rows.forEach((member) => {
            const row = element('tr');
            keys.forEach((key) => row.appendChild(element('td', ['username', 'name', 'display_name'].includes(key) ? 'primary-cell' : '', display(member[key]))));
            const actionCell = element('td', 'action-column');
            const target = memberTarget(member);
            if (target) {
                const button = element('button', 'button compact danger-ghost kick-button', t('踢出'));
                button.type = 'button';
                button.dataset.action = 'kick_member';
                button.dataset.target = target;
                button.dataset.pendingKey = 'kick_member:' + target;
                button.setAttribute('aria-label', t('踢出') + ' ' + target);
                button.disabled = member.can_kick === false || member.kickable === false || pendingActions.has(button.dataset.pendingKey);
                actionCell.appendChild(button);
            }
            row.appendChild(actionCell);
            fragment.appendChild(row);
        });
        body.replaceChildren(fragment);
        const room = currentState && isObject(currentState.room) ? currentState.room : null;
        setText('members-room-name', room ? (room.display || room.room) : '', '');
    }

    function renderLogs() {
        const logs = currentState && currentState.logs !== undefined ? clampText(currentState.logs) : '';
        if (renderCache.logs === logs) return;
        const output = byId('log-output');
        const nearBottom = output.scrollHeight - output.scrollTop - output.clientHeight < 32;
        const previousScroll = output.scrollTop;
        renderCache.logs = logs;
        output.textContent = logs;
        output.scrollTop = nearBottom ? output.scrollHeight : previousScroll;
    }

    function applyState(nextState) {
        if (!isObject(nextState)) return;
        if (currentState && Number.isFinite(Number(currentState.revision)) && Number.isFinite(Number(nextState.revision)) && Number(nextState.revision) < Number(currentState.revision)) return;
        currentState = nextState;
        const config = isObject(nextState.config) ? nextState.config : {};
        if (['zh', 'en', 'ja'].includes(config.ui_language)) currentLanguage = config.ui_language;
        applyTheme(config.ui_theme || currentTheme);
        const nextLabelsSignature = signature(nextState.labels) + '|' + currentLanguage;
        const labelsChanged = labelsSignature !== nextLabelsSignature;
        labelsSignature = nextLabelsSignature;
        if (labelsChanged) {
            Object.keys(renderCache).forEach((key) => { delete renderCache[key]; });
            applyStaticTranslations();
        } else {
            applyStaticTranslations();
        }
        renderHeaderAndAccount();
        renderHome();
        renderForms();
        renderRooms();
        renderStatus();
        renderConnections();
        renderMembers();
        renderLogs();
        renderButtonStates();
        processNotifications(nextState.notifications);
        const account = isObject(nextState.account) ? nextState.account : {};
        if (account.logged_in) autoLoginShown = false;
        if (nextState.login_required && !autoLoginShown && !byId('login-dialog').open) {
            autoLoginShown = true;
            openLogin();
        }
    }

    function schedulePoll() {
        window.clearTimeout(pollTimer);
        pollTimer = window.setTimeout(pollState, 1000);
    }

    async function pollState() {
        if (pollInFlight || pendingActions.size) {
            schedulePoll();
            return;
        }
        pollInFlight = true;
        const generation = actionGeneration;
        try {
            const { response, data } = await requestJSON('/api/state?logs=1');
            if (generation !== actionGeneration) return;
            if (response.status === 401) {
                handleSessionExpired();
                return;
            }
            if (!response.ok || !isObject(data)) throw new Error(responseMessage(data, response));
            sessionInvalid = false;
            showSync('');
            applyState(data);
        } catch (error) {
            if (generation === actionGeneration) showSync(error.message || t('无法连接本机服务，正在重试…'));
        } finally {
            pollInFlight = false;
            schedulePoll();
        }
    }

    function collectServer(form = byId('server-form')) {
        const host = form.querySelector('[name="server_host"]');
        const port = form.querySelector('[name="server_port"]');
        return {
            server_host: host ? host.value.trim() : '',
            server_port: port ? port.value.trim() : ''
        };
    }

    function roomPayload() {
        return { room: byId('room-name').value.trim() };
    }

    function validateRoom(payload) {
        if (payload.room) return true;
        notify(t('请输入房间名'), 'warn');
        byId('room-name').focus();
        return false;
    }

    function openLogin() {
        const config = currentState && isObject(currentState.config) ? currentState.config : {};
        const account = currentState && isObject(currentState.account) ? currentState.account : {};
        setInputValue(byId('login-host'), config.server_host);
        setInputValue(byId('login-port'), config.server_port);
        if (!byId('login-username').value) byId('login-username').value = clampText(account.username);
        setText('login-status', '', '');
        showDialog(byId('login-dialog'));
        // Read the optional local credential only after the user explicitly
        // opens this dialog; it is never part of the periodic state snapshot.
        runAction('credential_prefill', null, {
            silent: true,
            suppressErrors: true,
            onSuccess: (data) => {
                const result = isObject(data.result) ? data.result : {};
                if (result.username) byId('login-username').value = clampText(result.username);
                if (result.password) byId('login-password').value = clampText(result.password);
                byId('login-remember').checked = Boolean(result.remember);
            }
        });
        window.setTimeout(() => {
            const target = byId('login-username').value ? byId('login-password') : byId('login-username');
            target.focus();
        }, 0);
    }

    function openRename() {
        const account = currentState && isObject(currentState.account) ? currentState.account : {};
        byId('rename-new-name').value = clampText(account.username);
        setText('rename-status', '', '');
        showDialog(byId('rename-dialog'));
        window.setTimeout(() => { byId('rename-new-name').focus(); byId('rename-new-name').select(); }, 0);
    }

    function openMembers() {
        membersOpen = true;
        renderMembers(true);
        showDialog(byId('members-dialog'));
    }

    function closeMembers() {
        closeDialog(byId('members-dialog'));
    }

    async function downloadLogs() {
        if (downloadPending) return;
        downloadPending = true;
        renderButtonStates();
        try {
            const response = await window.fetch('/api/logs/download', {
                headers: { 'Accept': 'text/plain', 'X-CraftLink-Token': authToken },
                credentials: 'same-origin'
            });
            if (response.status === 401) { handleSessionExpired(); return; }
            if (!response.ok) throw new Error(t('日志下载失败') + ' (' + response.status + ')');
            const blob = await response.blob();
            const disposition = response.headers.get('Content-Disposition') || '';
            let filename = 'craftlink-log.txt';
            const utfMatch = disposition.match(/filename\*=UTF-8''([^;]+)/i);
            const plainMatch = disposition.match(/filename="?([^";]+)"?/i);
            if (utfMatch) {
                try { filename = decodeURIComponent(utfMatch[1]); } catch (_error) { filename = utfMatch[1]; }
            } else if (plainMatch) filename = plainMatch[1];
            filename = filename.replace(/[\\/:*?"<>|]/g, '_') || 'craftlink-log.txt';
            const url = URL.createObjectURL(blob);
            const link = element('a', 'download-link');
            link.href = url;
            link.download = filename;
            document.body.appendChild(link);
            link.click();
            link.remove();
            window.setTimeout(() => URL.revokeObjectURL(url), 1500);
            notify(t('日志下载已开始'), 'success');
        } catch (error) {
            notify(error.message || t('日志下载失败'), 'error');
        } finally {
            downloadPending = false;
            renderButtonStates();
        }
    }

    document.addEventListener('click', (event) => {
        const pageTarget = event.target.closest('[data-page-target]');
        if (pageTarget) {
            event.preventDefault();
            showPage(pageTarget.dataset.pageTarget);
            return;
        }
        if (event.target.closest('[data-drawer-open]')) { openDrawer(); return; }
        if (event.target.closest('[data-drawer-close]')) { closeDrawer(); return; }
        if (event.target.closest('[data-members-close]')) { closeMembers(); return; }
        const dialogClose = event.target.closest('[data-dialog-close]');
        if (dialogClose) { closeDialog(dialogClose.closest('dialog')); return; }
        const roomRow = event.target.closest('#rooms-body tr[data-room]');
        if (roomRow && !event.target.closest('[data-action]')) {
            selectRoom(roomRow.dataset.room, true);
            return;
        }
        const control = event.target.closest('[data-action]');
        if (!control || control.disabled || control.type === 'submit') return;
        const action = control.dataset.action;
        if (action === 'mode') {
            runAction('mode', { mode: control.dataset.value });
        } else if (action === 'create_room' || action === 'join_room') {
            const payload = roomPayload();
            if (validateRoom(payload)) runAction(action, payload);
        } else if (action === 'test_server') {
            runAction('test_server', collectServer());
        } else if (action === 'join_selected') {
            if (!selectedRoom) notify(t('请先选中一个房间'), 'warn');
            else runAction('join_selected', { room: selectedRoom });
        } else if (action === 'show_members') {
            runAction('show_members', null, { onSuccess: openMembers });
        } else if (action === 'copy_address') {
            runAction('copy_address', null, {
                copy: true, copyFallback: () => currentState && currentState.address
            });
        } else if (action === 'copy_log') {
            runAction('copy_log', null, {
                copy: true, copyFallback: () => currentState && currentState.logs
            });
        } else if (action === 'kick_member') {
            const target = control.dataset.target || '';
            if (target) runAction('kick_member', { target }, { key: 'kick_member:' + target });
        } else {
            runAction(action);
        }
    });

    byId('room-form').addEventListener('submit', (event) => {
        event.preventDefault();
        const payload = roomPayload();
        if (validateRoom(payload)) runAction('join_room', payload);
    });

    byId('server-form').addEventListener('submit', (event) => {
        event.preventDefault();
        runAction('set_server', collectServer());
    });

    all('.config-form').forEach((form) => {
        form.addEventListener('submit', (event) => {
            event.preventDefault();
            const key = form.dataset.configKey;
            const value = form.querySelector('[name="value"]').value.trim();
            const action = key === 'max_players' ? 'commit_max_players' : 'commit_port';
            runAction(action, { key, value }, { key: action + ':' + key });
        });
    });

    byId('login-form').addEventListener('submit', async (event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const payload = {
            ...collectServer(form),
            username: byId('login-username').value.trim(),
            password: byId('login-password').value,
            remember: byId('login-remember').checked
        };
        const ok = await runAction('login', payload, {
            dialog: byId('login-dialog'), statusElement: byId('login-status'), busyMessage: t('正在登录…')
        });
        if (ok) {
            byId('login-password').value = '';
            autoLoginShown = false;
            closeDialog(byId('login-dialog'));
            if (!currentState || !currentState.account || !currentState.account.logged_in) notify(t('登录成功'), 'success');
        }
    });

    byId('rename-form').addEventListener('submit', async (event) => {
        event.preventDefault();
        const newName = byId('rename-new-name').value.trim();
        if (/\s/.test(newName)) {
            setText('rename-status', t('用户名不能包含空白'), '');
            return;
        }
        const ok = await runAction('rename', { new_name: newName }, {
            dialog: byId('rename-dialog'), statusElement: byId('rename-status'), busyMessage: t('正在修改用户名…')
        });
        if (ok) closeDialog(byId('rename-dialog'));
    });

    byId('login-open').addEventListener('click', openLogin);
    byId('rename-open').addEventListener('click', openRename);
    byId('download-logs').addEventListener('click', downloadLogs);

    byId('language-select').addEventListener('change', (event) => {
        const language = event.currentTarget.value;
        currentLanguage = language;
        runAction('language', { language });
    });
    byId('theme-select').addEventListener('change', (event) => {
        const theme = event.currentTarget.value;
        applyTheme(theme, true);
        runAction('theme', { theme });
    });

    byId('rooms-body').addEventListener('dblclick', (event) => {
        const row = event.target.closest('tr[data-room]');
        if (!row) return;
        selectRoom(row.dataset.room);
        runAction('join_selected', { room: row.dataset.room });
    });
    byId('rooms-body').addEventListener('keydown', (event) => {
        const row = event.target.closest('tr[data-room]');
        if (!row) return;
        if (event.key === ' ' || event.key === 'Enter') {
            event.preventDefault();
            selectRoom(row.dataset.room);
            if (event.key === 'Enter') runAction('join_selected', { room: row.dataset.room });
        }
    });

    byId('members-dialog').addEventListener('close', () => {
        if (!membersOpen) return;
        membersOpen = false;
        runAction('close_members', null, { silent: true, suppressErrors: true });
    });
    byId('login-dialog').addEventListener('close', () => {
        byId('login-password').value = '';
        setText('login-status', '', '');
    });
    [byId('login-dialog'), byId('rename-dialog')].forEach((dialog) => {
        dialog.addEventListener('cancel', (event) => {
            if (dialog.dataset.busy === 'true') event.preventDefault();
        });
    });
    byId('confirm-dialog').addEventListener('close', () => {
        if (!activeConfirmation) return;
        const completed = activeConfirmation;
        activeConfirmation = null;
        completed.resolve(byId('confirm-dialog').returnValue === 'confirm');
        pumpConfirmation();
    });

    document.addEventListener('keydown', (event) => {
        if (event.key === 'Escape' && document.body.classList.contains('drawer-open')) {
            event.preventDefault();
            closeDrawer();
        }
    });
    window.addEventListener('hashchange', () => showPage(window.location.hash.slice(1), false));
    window.addEventListener('pagehide', () => window.clearTimeout(pollTimer));
    window.addEventListener('pageshow', () => { if (!pollInFlight) schedulePoll(); });

    const onSystemThemeChange = () => { if (currentTheme === 'system') applyTheme('system'); };
    if (typeof systemTheme.addEventListener === 'function') systemTheme.addEventListener('change', onSystemThemeChange);
    else systemTheme.addListener(onSystemThemeChange);
    if (typeof drawerMedia.addEventListener === 'function') drawerMedia.addEventListener('change', syncDrawer);
    else drawerMedia.addListener(syncDrawer);

    window.addEventListener('scroll', scheduleDockVisibility, { passive: true });
    window.addEventListener('resize', scheduleDockVisibility);
    document.addEventListener('close', scheduleDockVisibility, true);
    document.addEventListener('cancel', scheduleDockVisibility, true);

    applyTheme(currentTheme);
    syncDrawer();
    updateDockVisibility();
    showPage(currentPage);
    applyStaticTranslations();
    renderButtonStates();
    pollState();
})();
