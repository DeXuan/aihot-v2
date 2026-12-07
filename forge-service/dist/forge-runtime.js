/* FORGE standalone runtime — 与工作台同源同契约，但没有模型、没有网络 */
/**
 * FORGE · 铸 — 内核契约（唯一真相源）
 *
 * 设计铁律：**契约即代码，prompt 由契约生成**。
 * 模型的系统提示词、输出校验器、渲染器能力表，全部从这一份定义派生，
 * 三者永不漂移。任何新增组件只需在此处加一条，提示词与校验同时生效。
 *
 * 第二铁律：**宿主提供 CRUD 原语，模型只写领域逻辑与视图**。
 * 增删改查这类机械代码由内核实现（保证正确），模型只负责"这个工具到底想干什么"。
 * 这是把生成成功率从"看运气"抬到"可交付"的关键。
 */
const TONES = ['accent', 'good', 'warn', 'bad', 'muted'];

/** 内核内置动作：模型无需实现，直接引用即可 */
const BUILTIN_ACTIONS = {
  __set: {
    doc: '把状态顶层字段设为 payload.value（payload: {key, value}）',
    run: (s, p) => ({ ...s, [p.key]: p.value }),
  },
  __patch: {
    doc: '把 payload.patch 合并进状态顶层（浅合并）',
    run: (s, p) => ({ ...s, ...(p.patch || {}) }),
  },
  __push: {
    doc: '向数组字段追加一条（payload: {key, value}），value 会自动补 id 与 createdAt',
    run: (s, p) => {
      const arr = Array.isArray(s[p.key]) ? s[p.key] : [];
      const v = p.value && typeof p.value === 'object' ? p.value : { value: p.value };
      const item = { id: v.id || uid(), createdAt: v.createdAt || nowIso(), ...v };
      return { ...s, [p.key]: arr.concat([item]) };
    },
  },
  __update: {
    doc: '按 id 局部更新数组字段中的一条（payload: {key, id, patch}）',
    run: (s, p) => ({
      ...s,
      [p.key]: (Array.isArray(s[p.key]) ? s[p.key] : []).map((it) =>
        it && it.id === p.id ? { ...it, ...(p.patch || {}) } : it
      ),
    }),
  },
  __remove: {
    doc: '按 id 删除数组字段中的一条（payload: {key, id}）',
    run: (s, p) => ({
      ...s,
      [p.key]: (Array.isArray(s[p.key]) ? s[p.key] : []).filter((it) => !it || it.id !== p.id),
    }),
  },
  __toggle: {
    doc: '翻转数组字段中某条的布尔字段（payload: {key, id, field}）',
    run: (s, p) => ({
      ...s,
      [p.key]: (Array.isArray(s[p.key]) ? s[p.key] : []).map((it) =>
        it && it.id === p.id ? { ...it, [p.field]: !it[p.field] } : it
      ),
    }),
  },
};

function uid() {
  return Math.random().toString(36).slice(2, 10);
}
function nowIso() {
  return new Date().toISOString().slice(0, 10);
}

/**
 * 组件词汇表。字段：doc（说明）、req（必填）、props（允许的属性白名单）。
 * 白名单之外一律判为幻觉，直接进修复回路——宁可重试，不可让坏结构进库。
 */
const COMPONENTS = {
  hero: {
    doc: '顶部标题区。整页最多一个，放最外层数组第一个。',
    req: ['title'],
    props: { title: '文本', sub: '文本', right: '节点数组（右下角小按钮）' },
    children: ['right'],
  },
  grid: {
    doc: '等宽栅格，把卡片排成多列。cols 默认 2。',
    req: [],
    props: { cols: '数字 1-4', gap: '数字', children: '节点数组' },
    children: ['children'],
  },
  card: {
    doc: '一张卡片，可带标题。绝大多数内容都该装在 card 里。',
    req: [],
    props: { title: '文本', sub: '文本', tone: '语气', children: '节点数组', span: '数字，跨列数' },
    children: ['children'],
  },
  row: {
    doc: '横向排列，常用于并排放一个输入框和一个按钮。',
    req: [],
    props: { gap: '数字', align: 'start|center|end|between', wrap: '布尔', children: '节点数组' },
    children: ['children'],
  },
  spacer: { doc: '竖向留白。', req: [], props: { h: '数字，像素' } },
  divider: { doc: '水平分隔线。', req: [], props: {} },

  stat: {
    doc: '一个醒目的数字指标。value 可直接给数字或字符串。',
    req: ['label', 'value'],
    props: { label: '文本', value: '文本或数字', unit: '文本', hint: '文本', tone: '语气', delta: '文本，如 "-12%"' },
  },
  kv: {
    doc: '键值对清单，适合展示若干短字段。',
    req: ['items'],
    props: { items: '数组 [{k, v}]' },
  },
  list: {
    doc: '带标题的条目列表，条目可点击触发动作。',
    req: ['items'],
    props: {
      items: '数组 [{title, sub, meta, tone, action, payload, right}]，action 需为已定义动作名',
      empty: '空数组时的文案',
      compact: '布尔',
    },
  },
  table: {
    doc: '表格。rows 是二维数组，单元格为字符串或数字。',
    req: ['cols', 'rows'],
    props: { cols: '字符串数组', rows: '二维数组', empty: '空态文案', align: '字符串数组，如 ["left","right"]' },
  },
  bar: {
    doc: '柱状图。data 为 [{label, value, tone}]。',
    req: ['data'],
    props: { data: '数组 [{label, value, tone}]', unit: '文本', height: '数字，默认 120', max: '数字' },
  },
  line: {
    doc: '折线图。data 为 [{label, value}]，适合时间序列。',
    req: ['data'],
    props: { data: '数组 [{label, value}]', unit: '文本', height: '数字，默认 120', tone: '语气' },
  },
  donut: {
    doc: '环形占比图。data 为 [{label, value, tone}]，center 显示中心文字。',
    req: ['data'],
    props: { data: '数组 [{label, value, tone}]', center: '中心文本', unit: '文本' },
  },
  heatmap: {
    doc: '热力网格。rows 为行名，cols 为列名，values 为二维数字数组。',
    req: ['rows', 'cols', 'values'],
    props: { rows: '字符串数组', cols: '字符串数组', values: '二维数字数组', unit: '文本' },
  },
  progress: {
    doc: '进度条，适合"还剩多少/已用多少"。',
    req: ['value'],
    props: { value: '数字', max: '数字，默认 100', label: '文本', tone: '语气' },
  },
  badge: { doc: '小标签。', req: ['text'], props: { text: '文本', tone: '语气' } },
  timeline: {
    doc: '时间轴，适合历史记录。',
    req: ['items'],
    props: { items: '数组 [{when, title, sub, tone}]' },
  },
  countdown: {
    doc: '倒计时天数。用于"还有几天到期"。',
    req: ['target'],
    props: { target: '日期字符串 YYYY-MM-DD', label: '文本', tone: '语气' },
  },
  callout: {
    doc: '提示条，用于提醒、警告、结论。',
    req: ['text'],
    props: { tone: '语气', title: '文本', text: '文本' },
  },
  text: { doc: '一小段 Markdown 文本。', req: ['md'], props: { md: 'Markdown 文本', tone: '语气' } },

  input: {
    doc: '受控输入框。bind 必须是 initial 里存在的顶层字段名，输入即自动写回状态，无需写动作。',
    req: ['bind'],
    props: {
      bind: '状态顶层字段名',
      label: '文本',
      type: 'text|number|date|select|textarea',
      placeholder: '文本',
      options: 'select 时的选项，字符串数组或 [{label, value}]',
      hint: '文本',
      min: '数字',
      max: '数字',
    },
  },
  button: {
    doc: '按钮。action 必须是已在 actions 中定义或内核内置的动作名。',
    req: ['label', 'action'],
    props: { label: '文本', action: '动作名', payload: '传给动作的对象', tone: 'accent|good|warn|bad|ghost|muted', size: 'sm|md' },
    // 按钮多一个 ghost：它不是一个语义语气，而是"次要按钮"的样式，所以单列。
    tones: ['accent', 'good', 'warn', 'bad', 'ghost', 'muted'],
  },
  tabs: {
    doc: '分页切换。tabs 为 [{label, children}]，纯前端切换无需动作。',
    req: ['tabs'],
    props: { tabs: '数组 [{label, children}]' },
    children: ['tabs[].children'],
  },
};
const NODE_TYPES = Object.keys(COMPONENTS);
const CHILD_KEYS = new Set(['children', 'right']);

/* ─────────────────────────── 校验器 ─────────────────────────── */

function isPlainObject(v) {
  return v && typeof v === 'object' && !Array.isArray(v);
}

/**
 * 校验一份工具定义。返回 { ok, errors[], warnings[] }。
 * errors 非空即视为不可交付，进修复回路。
 */
function validateSpec(spec, opts = {}) {
  const errors = [];
  const warnings = [];
  const E = (m) => errors.push(m);
  const W = (m) => warnings.push(m);

  if (!isPlainObject(spec)) return { ok: false, errors: ['顶层不是对象'], warnings };

  for (const k of ['name', 'icon', 'tagline', 'initial', 'actions', 'view']) {
    if (!(k in spec)) E('缺少必填字段 ' + k);
  }
  if (typeof spec.name === 'string' && spec.name.length > 16) W('name 偏长（>' + 16 + ' 字）');
  if (typeof spec.icon !== 'string' || [...(spec.icon || '')].length > 2) W('icon 建议为单个 emoji');
  if (!isPlainObject(spec.initial)) E('initial 必须是对象');
  if (!isPlainObject(spec.actions)) E('actions 必须是对象');
  if (typeof spec.view !== 'string') E('view 必须是函数源码字符串');
  if (errors.length) return { ok: false, errors, warnings };

  // 状态必须可 JSON 序列化，且不含 undefined
  let initial;
  try {
    initial = JSON.parse(JSON.stringify(spec.initial));
  } catch (e) {
    E('initial 无法 JSON 序列化: ' + e.message);
    return { ok: false, errors, warnings };
  }
  if (JSON.stringify(initial).includes('undefined')) W('initial 含 undefined 字样');

  // 编译 view 与 actions
  let viewFn = null;
  try {
    viewFn = compileFn(spec.view, 'view');
  } catch (e) {
    E('view 编译失败: ' + e.message);
  }
  const acts = {};
  for (const [k, src] of Object.entries(spec.actions)) {
    if (BUILTIN_ACTIONS[k]) E('actions 不得覆盖内核内置动作 ' + k);
    try {
      acts[k] = compileFn(src, 'action ' + k);
    } catch (e) {
      E('action ' + k + ' 编译失败: ' + e.message);
    }
  }
  const allActions = new Set([...Object.keys(acts), ...Object.keys(BUILTIN_ACTIONS)]);
  if (errors.length) return { ok: false, errors, warnings };

  // 试运行 view
  let tree;
  const t0 = Date.now();
  try {
    tree = viewFn(deepClone(initial));
  } catch (e) {
    E('view 试运行抛错: ' + e.message);
    return { ok: false, errors, warnings };
  }
  const elapsed = Date.now() - t0;
  if (elapsed > 120) W('view 渲染耗时 ' + elapsed + 'ms，偏慢');
  if (!Array.isArray(tree)) {
    E('view 必须返回数组，实际返回 ' + (tree === null ? 'null' : typeof tree));
    return { ok: false, errors, warnings };
  }

  // 深度检查渲染树
  let nodeCount = 0;
  const bound = new Set();
  (function walk(n, path) {
    if (n === null || n === undefined) return; // 数组里的空位是合法的：条件渲染常这么写
    if (Array.isArray(n)) return n.forEach((c, i) => walk(c, path + '[' + i + ']'));
    if (typeof n !== 'object') return; // 字符串/数字是合法的子节点占位
    if (typeof n.t !== 'string') {
      E('节点 ' + path + ' 缺少 t 字段');
      return;
    }
    const def = COMPONENTS[n.t];
    if (!def) {
      E('未知组件 t="' + n.t + '"（' + path + '）');
      return;
    }
    nodeCount++;
    for (const r of def.req) {
      if (!(r in n)) E('组件 ' + n.t + ' 缺少必填属性 ' + r + '（' + path + '）');
    }
    for (const k of Object.keys(n)) {
      if (k === 't') continue;
      if (!(k in def.props)) E('组件 ' + n.t + ' 不支持属性 ' + k + '（' + path + '）');
    }
    if (n.tone !== undefined) {
      const allowed = def.tones || TONES;
      if (!allowed.includes(n.tone)) E('非法语气 tone="' + n.tone + '"（' + path + '），' + n.t + ' 只接受 ' + allowed.join('/'));
    }
    if (n.t === 'input') {
      if (n.bind && !(n.bind in initial)) {
        E(/[.[]/.test(n.bind) ? 'input.bind="' + n.bind + '" 用了嵌套路径，只接受顶层字段名' : 'input.bind="' + n.bind + '" 不在 initial 中');
      }
      if (n.bind) bound.add(n.bind);
    }
    if (n.t === 'button') {
      if (n.action && !allActions.has(n.action)) E('button.action="' + n.action + '" 未定义');
    }
    if (n.t === 'list' && Array.isArray(n.items)) {
      n.items.forEach((it, i) => {
        if (it && it.action && !allActions.has(it.action)) E('list.items[' + i + '].action="' + it.action + '" 未定义');
      });
    }
    for (const [k, v] of Object.entries(n)) {
      if (k === 't') continue;
      if (CHILD_KEYS.has(k)) walk(v, path + '.' + k);
      else if (k === 'tabs' && Array.isArray(v)) v.forEach((tb, i) => walk(tb && tb.children, path + '.tabs[' + i + '].children'));
      else if (k === 'items' && Array.isArray(v)) walk(v.map((x) => (x && x.right) || null).filter(Boolean), path + '.items.right');
    }
  })(tree, '$');

  // 逐值体检：NaN / 非有限数 / undefined 是渲染事故的头号来源，必须在交付前抓住。
  // null 在数组里是合法的（条件渲染的常见写法），不报错；undefined 则一定是写错了。
  (function scan(n, path, inArray) {
    if (n === null) return;
    if (n === undefined) {
      if (!inArray) E(path + ' 是 undefined');
      return;
    }
    if (typeof n === 'number') {
      if (!Number.isFinite(n)) E(path + ' 不是有限数字（' + String(n) + '）');
      return;
    }
    if (typeof n === 'string') {
      if (n === 'NaN' || n === 'undefined') E(path + ' 是字符串 “' + n + '”');
      return;
    }
    if (Array.isArray(n)) return n.forEach((c, i) => scan(c, path + '[' + i + ']', true));
    if (typeof n === 'object') for (const [k, v] of Object.entries(n)) scan(v, path + '.' + k, false);
  })(tree, '$', true);

  if (nodeCount === 0) E('渲染树为空：view 没有产出任何组件');
  if (nodeCount > 400) W('渲染树节点数 ' + nodeCount + '，过于庞大');

  // 动作往返：每个动作至少能在初始状态上跑通、不原地修改、返回可序列化的新状态。
  // 直接传 snap 本身而非副本，否则"原地修改"这个检查永远抓不到东西。
  for (const [k, fn] of Object.entries(acts)) {
    const snap = deepClone(initial);
    const frozen = JSON.stringify(snap);
    let out;
    try {
      out = fn(snap, {});
    } catch (e) {
      E('action ' + k + ' 空载执行抛错: ' + e.message);
      continue;
    }
    if (out === undefined) {
      E('action ' + k + ' 返回 undefined（必须返回新状态）');
      continue;
    }
    try {
      JSON.parse(JSON.stringify(out));
    } catch (e) {
      E('action ' + k + ' 返回的状态无法序列化: ' + e.message);
    }
    if (JSON.stringify(snap) !== frozen) E('action ' + k + ' 原地修改了传入状态（必须是纯函数）');
  }

  // 生成元数据
  const meta = { nodeCount, boundFields: [...bound], actionNames: Object.keys(acts), renderMs: elapsed };
  return { ok: errors.length === 0, errors, warnings, meta, tree };
}

/**
 * 在受限作用域内编译函数源码。
 * 注意：这是**第一道闸门**（尽早失败、给出人话错误），不是安全边界。
 * 真正的隔离在 sandbox.js —— 执行发生在没有 DOM 的 Worker 里，且带硬超时。
 */
const BLOCKED_PATTERN =
  '\\b(window|document|globalThis|self|top|parent|opener|fetch|XMLHttpRequest|WebSocket|EventSource|importScripts|import|require|eval|Function|localStorage|sessionStorage|indexedDB|caches|navigator|location|history|postMessage|process|Deno|Bun|Worker|SharedWorker|constructor|__proto__|prototype|arguments|callee)\\b';
const BLOCKED = new RegExp(BLOCKED_PATTERN);

/**
 * 黑名单标识符清单（由 BLOCKED_PATTERN 派生，供提示词使用）。
 * 从正则里抽而不是手写第二份，是为了让"闸门拦什么"和"提示词禁什么"永远一致——
 * 手抄一份的下场必然是漂移，而漂移的代价是模型反复撞墙、白烧几轮修复回路。
 */
const RESERVED_IDENTIFIERS = (BLOCKED_PATTERN.match(/\(([^)]*)\)/) || [, ''])[1].split('|').filter(Boolean);

/** 注入给工具代码的纯函数白名单（宿主与沙箱必须完全一致） */
const SAFE_GLOBALS = ['Math', 'Date', 'JSON', 'Number', 'String', 'Array', 'Object', 'Boolean', 'isNaN', 'parseInt', 'parseFloat', 'isFinite', 'encodeURIComponent', 'decodeURIComponent'];
const SAFE_VALUES = [Math, Date, JSON, Number, String, Array, Object, Boolean, isNaN, parseInt, parseFloat, isFinite, encodeURIComponent, decodeURIComponent];
function compileFn(src, label = 'fn') {
  if (typeof src !== 'string') throw new Error(label + ' 不是字符串');
  const hit = src.match(BLOCKED);
  if (hit) throw new Error(label + ' 使用了被禁止的标识符 “' + hit[0] + '”');
  // eslint-disable-next-line no-new-func
  const fn = new Function(...SAFE_GLOBALS, '"use strict"; return (' + src + ');')(...SAFE_VALUES);
  if (typeof fn !== 'function') throw new Error(label + ' 求值结果不是函数');
  return fn;
}
function deepClone(v) {
  return JSON.parse(JSON.stringify(v));
}

/* ─────────────────── 系统提示词（由契约生成） ─────────────────── */
function buildSystemPrompt() {
  const lines = [];
  lines.push('你是 FORGE 的工具编译器。用户用一句自然语言描述他想要的一个小工具，你输出**一个 JSON 对象**来定义它。');
  lines.push('只输出 JSON 本身，不要解释、不要 Markdown 代码块、不要前后缀。');
  lines.push('');
  lines.push('## 输出契约');
  lines.push('```');
  lines.push('{');
  lines.push('  "name": "工具名，≤10 个汉字",');
  lines.push('  "icon": "一个 emoji",');
  lines.push('  "tagline": "一句话说明这个工具做什么，≤24 字",');
  lines.push('  "initial": { /* 初始状态，纯 JSON 对象，字段名用英文小驼峰 */ },');
  lines.push('  "actions": { "动作名": "(state, payload) => newState 的函数源码字符串" },');
  lines.push('  "view": "(state) => 组件节点数组 的函数源码字符串"');
  lines.push('}');
  lines.push('```');
  lines.push('');
  lines.push('## 内核已内置的动作（直接用，不要自己再写一遍）');
  for (const [k, v] of Object.entries(BUILTIN_ACTIONS)) lines.push('- `' + k + '`：' + v.doc);
  lines.push('');
  lines.push('所以 `actions` 里只写**领域逻辑**（统计、派生、格式化、批量操作）。增删改查一律用内置动作。');
  lines.push('');
  lines.push('## 可用组件（t 值白名单，用了别的就是错的）');
  for (const [t, def] of Object.entries(COMPONENTS)) {
    const req = def.req.length ? ' 必填: ' + def.req.join(', ') : '';
    const props = Object.entries(def.props).map(([k, v]) => k + '(' + v + ')').join(' ');
    lines.push('- `' + t + '` — ' + def.doc + req + (props ? '\n    - ' + props : ''));
  }
  lines.push('');
  lines.push('语气 tone 只能取：' + TONES.join(' / '));
  lines.push('');
  lines.push('## 硬性规则');
  lines.push('1. `view` 是纯函数，只读 state，**必须 return 一个数组**。禁止访问 window/document/fetch/localStorage 等任何宿主对象。允许 Math、Date、JSON、Number、String、Array、Object、isNaN、parseInt、parseFloat。');
  lines.push('2. `actions` 里的函数必须**纯**：返回新对象，禁止原地修改传入的 state。');
  lines.push('3. `input` 的 bind 必须是 `initial` 里真实存在的**顶层字段名**（如 `fName`），不允许写成 `form.name` 或 `items[0].x` 这种带点或方括号的路径——内核只认顶层字段。输入会自动写回状态，不用给它配动作。');
  lines.push('4. `button` 和 `list` 条目的 action 必须是 `actions` 里的键，或上面列出的内置动作名。');
  lines.push('5. 状态必须能 JSON 序列化；渲染结果里绝不能出现 undefined 或 NaN。空数据要给出有意义的空态文案。');
  lines.push('6. 数组里的条目如果没有 id，用内置 `__push` 时会自动补 id；如果要自己生成 id，用 `String(Math.random()).slice(2,10)`。');
  lines.push('7. 日期统一用 `YYYY-MM-DD` 字符串。要算"还有几天"，用 `Math.ceil((new Date(d) - new Date(today)) / 86400000)`。');
  lines.push('8. 语法用稳妥的 ES2019 风格：允许箭头函数、模板字符串、扩展运算符、`?.` 与 `??` 不要用。');
  lines.push('');
  // 这一条是从实测里补出来的：黑名单是第一道闸门，做的是**标识符匹配**，不理解上下文。
  // 模型只要用 top / self / history 这类词当**变量名**，就会被整份定义打回重写一轮——
  // 实测 12 条基准意图里有 2 条纯粹因为这个被退回（占全部退回的一半），
  // 把 P90 从 13 秒拖到 21 秒。与其放宽闸门（那是安全边界，不能松），
  // 不如把禁令直接写进提示词，从源头绕开。清单由 BLOCKED_PATTERN 派生，不会和闸门漂移。
  lines.push('9. **这些词不能出现在你的源码里，连当变量名、参数名、函数名都不行**——编译器的第一道闸门只做标识符匹配，不看上下文，`const top = ...` 一样会被整个打回：');
  lines.push('   ' + RESERVED_IDENTIFIERS.join(' '));
  lines.push('   想表达同样的意思就换个名字：`top` → `first` / `bestOne`，`self` → `me`，`history` → `pastRecords`，`parent` → `owner`，`location` → `place`，`process` → `steps`。');
  lines.push('   上面这些是**标识符**层面的禁令；写在**中文字符串**里的同名英文词同样会命中（闸门不区分字符串），所以文案也尽量用中文，别写 "fetch data" 这种英文说明。');
  lines.push('   `initial` 里的**字段名**同样不能用这些词——`{"history": []}` 会被整份打回，`s.history` 也一样。字段名改叫 `pastRecords`、`usageLog`、`visits` 都行。');
  lines.push('');
  // 真模型实测里最稳定的一个误解：模型在一个函数里定义辅助函数，在另一个函数里调用它。
  // 两轮各出现若干次，占全部打回的三成。契约里 view 与每个 action 是各自独立编译的字符串，
  // 作用域根本不共享——这条不说清楚，模型会反复踩。
  lines.push('10. `view` 和 `actions` 里的每个函数都是**彼此独立的源码字符串**，各自单独编译，作用域互不相通。**一个函数里不能调用另一个函数**，包括你自己写的辅助函数。每个函数需要什么就在它自己内部写完整；需要重复的表达式就直接重复写一遍，不要抽公共函数。');
  lines.push('');
  lines.push('## 质量标准（不达标等于失败）');
  lines.push('- **必须有录入入口**：用户能当场把数据加进去，而不是只能看。');
  lines.push('- **必须有推导**：统计、合计、趋势、排序、排序后的高亮、倒计时、相关性——让数据说出用户没说的话。');
  lines.push('- **首屏就要有信息**：没有数据时是引导空态，有数据时最重要的结论排在最上面。');
  lines.push('- **像一件成品**：用 card 分组、用 grid 排版、用 stat 突出关键数字、用 tone 表达好坏。不要把所有东西堆成一个列表。');
  lines.push('- 工具要小而精：4–12 个交互元素，不要试图做一个完整 App。');
  return lines.join('\n');
}
function buildUserPrompt(intent, opts = {}) {
  const parts = [];
  if (opts.base) {
    parts.push('这是我**现在正在用的**工具。请在它的基础上修改，凡是我不要求改的地方一律保持原样。');
    parts.push('```json');
    parts.push(JSON.stringify(opts.base).slice(0, 7000));
    parts.push('```');
    parts.push('');
    parts.push('**最重要的约束**：`initial` 和我状态里已有的字段名必须原样保留（除非我明确要求改数据形状），否则我的历史数据会丢。');
    parts.push('');
    parts.push('我要的修改：' + intent);
  } else {
    parts.push('我要的工具：' + intent);
  }
  if (opts.library && opts.library.length) {
    parts.push('');
    parts.push('我已有的工具（避免重复造，如相关可以考虑复用数据形状）：');
    for (const t of opts.library) parts.push('- ' + t.name + '：' + t.tagline);
  }
  if (opts.repair) {
    parts.push('');
    parts.push('## 上一次的输出被校验器打回了，请修正后重新输出完整 JSON');
    parts.push('失败原因：');
    for (const e of opts.repair.errors.slice(0, 12)) parts.push('- ' + e);
    if (opts.repair.previous) {
      parts.push('');
      parts.push('上一次的输出（供参考，可大改）：');
      parts.push('```json');
      parts.push(String(opts.repair.previous).slice(0, 6000));
      parts.push('```');
    }
  }
  return parts.join('\n');
}

/** 给模型看的"能力清单"摘要，用于设置页展示 */
function capabilitySummary() {
  return {
    components: NODE_TYPES.length,
    builtinActions: Object.keys(BUILTIN_ACTIONS).length,
    tones: TONES.length,
  };
}

/**
 * FORGE · 渲染器
 *
 * 输入：校验通过的受限 UI 树（纯 JSON）。
 * 输出：DOM。
 *
 * 铁律：**永不使用标记注入 API**（HTML 字符串直写一律禁止）。
 * 所有文本走 textContent，所有结构走 createElement。
 * 因此模型无论生成什么，都无法注入标记——XSS 面在架构层被消除，而不是靠转义函数。
 * 图表全部用内联 SVG 手绘，零依赖、零外链。
 */


const TONE_SET = new Set(TONES);

/* ───────────────────────── 基础工具 ───────────────────────── */

function el(tag, cls, attrs) {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (attrs) for (const [k, v] of Object.entries(attrs)) if (v !== undefined && v !== null) n.setAttribute(k, String(v));
  return n;
}

function txt(s) {
  return document.createTextNode(s === undefined || s === null ? '' : String(s));
}

/** 数字排版：整数千分位，小数最多 1 位，避免 0.30000000000000004 这类噪音 */
function fmtNum(v) {
  if (typeof v !== 'number' || !Number.isFinite(v)) return String(v === undefined || v === null ? '' : v);
  const abs = Math.abs(v);
  if (Number.isInteger(v)) return v.toLocaleString('zh-CN');
  if (abs >= 100) return v.toLocaleString('zh-CN', { maximumFractionDigits: 0 });
  if (abs >= 1) return v.toLocaleString('zh-CN', { maximumFractionDigits: 1 });
  return v.toLocaleString('zh-CN', { maximumFractionDigits: 2 });
}

function val(v) {
  return typeof v === 'number' ? fmtNum(v) : v === undefined || v === null ? '' : String(v);
}

function node(t, cls) {
  const n = el('div', 'fg-node ' + cls);
  n.dataset.fgType = t;
  return n;
}

function applyTone(n, tone) {
  if (tone && TONE_SET.has(tone)) n.classList.add('is-' + tone);
  return n;
}

/* ──────────────────────── 各组件渲染 ──────────────────────── */

const R = {};

R.hero = (n, ctx) => {
  const w = node('hero', 'fg-hero');
  const left = el('div', 'fg-hero__main');
  const h = el('h1', 'fg-hero__title');
  h.append(txt(n.title));
  left.append(h);
  if (n.sub) {
    const s = el('p', 'fg-hero__sub');
    s.append(txt(n.sub));
    left.append(s);
  }
  w.append(left);
  if (n.right) {
    const r = el('div', 'fg-hero__right');
    r.append(renderNodes(n.right, ctx));
    w.append(r);
  }
  return w;
};

R.grid = (n, ctx) => {
  const w = node('grid', 'fg-grid');
  w.style.setProperty('--fg-cols', String(Math.max(1, Math.min(4, Number(n.cols) || 2))));
  if (n.gap) w.style.setProperty('--fg-gap', Number(n.gap) + 'px');
  w.append(renderNodes(n.children, ctx));
  return w;
};

R.card = (n, ctx) => {
  const w = applyTone(node('card', 'fg-card'), n.tone);
  if (n.span) w.style.setProperty('--fg-span', String(Number(n.span) || 1));
  if (n.title || n.sub) {
    const head = el('div', 'fg-card__head');
    if (n.title) {
      const t = el('h3', 'fg-card__title');
      t.append(txt(n.title));
      head.append(t);
    }
    if (n.sub) {
      const s = el('p', 'fg-card__sub');
      s.append(txt(n.sub));
      head.append(s);
    }
    w.append(head);
  }
  const body = el('div', 'fg-card__body');
  body.append(renderNodes(n.children, ctx));
  w.append(body);
  return w;
};

R.row = (n, ctx) => {
  const w = node('row', 'fg-row');
  if (n.gap) w.style.setProperty('--fg-gap', Number(n.gap) + 'px');
  if (n.align) w.dataset.align = n.align;
  if (n.wrap) w.dataset.wrap = '1';
  w.append(renderNodes(n.children, ctx));
  return w;
};

R.spacer = (n) => {
  const w = node('spacer', 'fg-spacer');
  w.style.height = Math.max(2, Math.min(120, Number(n.h) || 12)) + 'px';
  return w;
};

R.divider = () => node('divider', 'fg-divider');

R.stat = (n) => {
  const w = applyTone(node('stat', 'fg-stat'), n.tone);
  const l = el('div', 'fg-stat__label');
  l.append(txt(n.label));
  w.append(l);
  const row = el('div', 'fg-stat__row');
  const v = el('div', 'fg-stat__value');
  v.append(txt(val(n.value)));
  row.append(v);
  if (n.unit) {
    const u = el('span', 'fg-stat__unit');
    u.append(txt(n.unit));
    row.append(u);
  }
  if (n.delta) {
    const d = el('span', 'fg-stat__delta');
    d.append(txt(n.delta));
    row.append(d);
  }
  w.append(row);
  if (n.hint) {
    const h = el('div', 'fg-stat__hint');
    h.append(txt(n.hint));
    w.append(h);
  }
  return w;
};

R.kv = (n) => {
  const w = node('kv', 'fg-kv');
  const items = Array.isArray(n.items) ? n.items : [];
  items.forEach((it) => {
    if (!it || typeof it !== 'object') return;
    const i = el('div', 'fg-kv__item');
    const k = el('div', 'fg-kv__k');
    k.append(txt(it.k));
    const v = el('div', 'fg-kv__v');
    v.append(txt(val(it.v)));
    i.append(k, v);
    w.append(i);
  });
  return w;
};

R.list = (n, ctx) => {
  const w = node('list', 'fg-list');
  if (n.compact) w.dataset.compact = '1';
  const items = Array.isArray(n.items) ? n.items : [];
  if (!items.length) {
    const e = el('div', 'fg-empty');
    const t = el('div', 'fg-empty__title');
    t.append(txt(n.empty || '这里还是空的'));
    e.append(t);
    w.append(e);
    return w;
  }
  items.forEach((it) => {
    if (!it || typeof it !== 'object') return;
    const clickable = !!it.action;
    const i = el(clickable ? 'button' : 'div', 'fg-list__item' + (clickable ? ' is-clickable' : ''));
    if (clickable) {
      i.type = 'button';
      i.addEventListener('click', () => ctx.dispatch(it.action, it.payload || {}));
    }
    applyTone(i, it.tone);
    const main = el('div', 'fg-list__main');
    const t = el('div', 'fg-list__title');
    t.append(txt(it.title));
    main.append(t);
    if (it.sub) {
      const s = el('div', 'fg-list__sub');
      s.append(txt(it.sub));
      main.append(s);
    }
    i.append(main);
    if (it.meta !== undefined) {
      const m = el('div', 'fg-list__meta');
      m.append(txt(val(it.meta)));
      i.append(m);
    }
    if (it.right) {
      const r = el('div', 'fg-list__right');
      r.append(renderNodes(it.right, ctx));
      i.append(r);
    }
    w.append(i);
  });
  return w;
};

R.table = (n) => {
  const w = node('table', 'fg-table-wrap');
  const cols = Array.isArray(n.cols) ? n.cols : [];
  const rows = Array.isArray(n.rows) ? n.rows : [];
  if (!rows.length) {
    const e = el('div', 'fg-empty');
    const t = el('div', 'fg-empty__title');
    t.append(txt(n.empty || '还没有数据'));
    e.append(t);
    w.append(e);
    return w;
  }
  const table = el('table', 'fg-table');
  const thead = el('thead', 'fg-table__head');
  const htr = el('tr');
  cols.forEach((c, i) => {
    const th = el('th');
    th.append(txt(c));
    if (Array.isArray(n.align) && n.align[i] === 'right') th.classList.add('num');
    htr.append(th);
  });
  thead.append(htr);
  table.append(thead);
  const tb = el('tbody');
  rows.forEach((r) => {
    const tr = el('tr', 'fg-table__row');
    const cells = Array.isArray(r) ? r : [r];
    cells.forEach((c, i) => {
      const td = el('td');
      td.append(txt(val(c)));
      if ((Array.isArray(n.align) && n.align[i] === 'right') || typeof c === 'number') td.classList.add('num');
      tr.append(td);
    });
    tb.append(tr);
  });
  table.append(tb);
  w.append(table);
  return w;
};

const BAR_TONES = ['accent', 'good', 'warn', 'bad'];

R.bar = (n) => {
  const w = node('bar', 'fg-bars');
  w.style.setProperty('--fg-chart-h', Math.max(40, Math.min(320, Number(n.height) || 120)) + 'px');
  const data = (Array.isArray(n.data) ? n.data : []).filter((d) => d && typeof d === 'object');
  const max = Number.isFinite(Number(n.max)) ? Number(n.max) : Math.max(1, ...data.map((d) => Number(d.value) || 0));
  data.forEach((d, i) => {
    const b = el('div', 'fg-bar');
    const v = Number(d.value) || 0;
    const pct = max > 0 ? Math.max(0, Math.min(1, v / max)) : 0;
    const track = el('div', 'fg-bar__track');
    const fill = el('div', 'fg-bar__fill');
    fill.style.height = (pct * 100).toFixed(2) + '%';
    const tone = d.tone && TONE_SET.has(d.tone) ? d.tone : BAR_TONES[i % BAR_TONES.length];
    fill.classList.add('is-' + tone);
    track.append(fill);
    const value = el('div', 'fg-bar__value');
    value.append(txt(val(d.value) + (n.unit || '')));
    const label = el('div', 'fg-bar__label');
    label.append(txt(d.label));
    b.append(value, track, label);
    w.append(b);
  });
  if (!data.length) {
    const e = el('div', 'fg-empty');
    e.append(txt('暂无数据'));
    w.append(e);
  }
  return w;
};

R.line = (n) => {
  const w = node('line', 'fg-line');
  const h = Math.max(48, Math.min(360, Number(n.height) || 120));
  w.style.setProperty('--fg-chart-h', h + 'px');
  const data = (Array.isArray(n.data) ? n.data : []).filter((d) => d && typeof d === 'object');
  if (data.length < 2) {
    const e = el('div', 'fg-empty');
    e.append(txt(data.length ? '至少需要两个点才能画出趋势' : '暂无数据'));
    w.append(e);
    return w;
  }
  const W = 600;
  const H = 160;
  const pad = 8;
  const vals = data.map((d) => Number(d.value) || 0);
  let min = Math.min(...vals);
  let max = Math.max(...vals);
  if (min === max) {
    min -= 1;
    max += 1;
  }
  const padV = (max - min) * 0.12;
  min -= padV;
  max += padV;
  const x = (i) => pad + (i * (W - pad * 2)) / (data.length - 1);
  const y = (v) => H - pad - ((v - min) / (max - min)) * (H - pad * 2);
  const pts = data.map((d, i) => x(i).toFixed(2) + ',' + y(Number(d.value) || 0).toFixed(2));
  const NS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('class', 'fg-line__svg');
  svg.setAttribute('viewBox', '0 0 ' + W + ' ' + H);
  svg.setAttribute('preserveAspectRatio', 'none');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', '趋势图：' + data.map((d) => d.label + ' ' + val(d.value)).join('，'));

  const gid = 'fggrad' + Math.random().toString(36).slice(2, 8);
  const defs = document.createElementNS(NS, 'defs');
  const grad = document.createElementNS(NS, 'linearGradient');
  grad.setAttribute('id', gid);
  grad.setAttribute('x1', '0');
  grad.setAttribute('y1', '0');
  grad.setAttribute('x2', '0');
  grad.setAttribute('y2', '1');
  const s1 = document.createElementNS(NS, 'stop');
  s1.setAttribute('offset', '0%');
  s1.setAttribute('stop-color', 'currentColor');
  s1.setAttribute('stop-opacity', '0.28');
  const s2 = document.createElementNS(NS, 'stop');
  s2.setAttribute('offset', '100%');
  s2.setAttribute('stop-color', 'currentColor');
  s2.setAttribute('stop-opacity', '0');
  grad.append(s1, s2);
  defs.append(grad);
  svg.append(defs);

  const area = document.createElementNS(NS, 'polygon');
  area.setAttribute('points', x(0).toFixed(2) + ',' + H + ' ' + pts.join(' ') + ' ' + x(data.length - 1).toFixed(2) + ',' + H);
  area.setAttribute('fill', 'url(#' + gid + ')');
  svg.append(area);

  const line = document.createElementNS(NS, 'polyline');
  line.setAttribute('points', pts.join(' '));
  line.setAttribute('fill', 'none');
  line.setAttribute('stroke', 'currentColor');
  line.setAttribute('stroke-width', '1.75');
  line.setAttribute('stroke-linejoin', 'round');
  line.setAttribute('stroke-linecap', 'round');
  line.setAttribute('vector-effect', 'non-scaling-stroke');
  svg.append(line);

  const last = data.length - 1;
  const dot = document.createElementNS(NS, 'circle');
  dot.setAttribute('cx', x(last).toFixed(2));
  dot.setAttribute('cy', y(vals[last]).toFixed(2));
  dot.setAttribute('r', '2.5');
  dot.setAttribute('fill', 'currentColor');
  dot.setAttribute('vector-effect', 'non-scaling-stroke');
  svg.append(dot);

  if (n.tone && TONE_SET.has(n.tone)) w.classList.add('is-' + n.tone);
  w.append(svg);

  const axis = el('div', 'fg-line__axis');
  const first = el('span');
  first.append(txt(data[0].label));
  const lastL = el('span');
  lastL.append(txt(data[last].label));
  axis.append(first, lastL);
  w.append(axis);
  return w;
};

R.donut = (n) => {
  const w = node('donut', 'fg-donut');
  const data = (Array.isArray(n.data) ? n.data : []).filter((d) => d && typeof d === 'object');
  const total = data.reduce((s, d) => s + (Number(d.value) || 0), 0);
  const NS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('class', 'fg-donut__svg');
  svg.setAttribute('viewBox', '0 0 42 42');
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', '占比图：' + data.map((d) => d.label + ' ' + val(d.value)).join('，'));
  const ring = document.createElementNS(NS, 'circle');
  ring.setAttribute('cx', '21');
  ring.setAttribute('cy', '21');
  ring.setAttribute('r', '15.9155');
  ring.setAttribute('fill', 'none');
  ring.setAttribute('stroke', 'var(--fg-surface-2)');
  ring.setAttribute('stroke-width', '5');
  svg.append(ring);
  let offset = 25;
  data.forEach((d, i) => {
    const pct = total > 0 ? ((Number(d.value) || 0) / total) * 100 : 0;
    const c = document.createElementNS(NS, 'circle');
    c.setAttribute('cx', '21');
    c.setAttribute('cy', '21');
    c.setAttribute('r', '15.9155');
    c.setAttribute('fill', 'none');
    c.setAttribute('stroke-width', '5');
    c.setAttribute('stroke-dasharray', pct.toFixed(2) + ' ' + (100 - pct).toFixed(2));
    c.setAttribute('stroke-dashoffset', offset.toFixed(2));
    const tone = d.tone && TONE_SET.has(d.tone) ? d.tone : BAR_TONES[i % BAR_TONES.length];
    c.setAttribute('class', 'is-' + tone);
    svg.append(c);
    offset -= pct;
  });
  w.append(svg);
  if (n.center) {
    const c = el('div', 'fg-donut__center');
    c.append(txt(n.center));
    w.append(c);
  }
  const legend = el('div', 'fg-donut__legend');
  data.forEach((d, i) => {
    const l = el('div', 'fg-donut__legend-item');
    const dot = el('span', 'fg-donut__dot is-' + (d.tone && TONE_SET.has(d.tone) ? d.tone : BAR_TONES[i % BAR_TONES.length]));
    const lab = el('span');
    lab.append(txt(d.label));
    const v = el('span', 'fg-donut__val');
    v.append(txt(val(d.value) + (n.unit || '')));
    l.append(dot, lab, v);
    legend.append(l);
  });
  w.append(legend);
  return w;
};

R.heatmap = (n) => {
  const w = node('heatmap', 'fg-heat');
  const rows = Array.isArray(n.rows) ? n.rows : [];
  const cols = Array.isArray(n.cols) ? n.cols : [];
  const values = Array.isArray(n.values) ? n.values : [];
  const flat = [];
  values.forEach((r) => (Array.isArray(r) ? r : []).forEach((v) => flat.push(Number(v) || 0)));
  const max = Math.max(1, ...flat);
  const grid = el('div', 'fg-heat__grid');
  grid.style.setProperty('--fg-heat-cols', String(Math.max(1, cols.length)));
  const head = el('div', 'fg-heat__row is-head');
  head.append(el('div', 'fg-heat__label'));
  cols.forEach((c) => {
    const l = el('div', 'fg-heat__label');
    l.append(txt(c));
    head.append(l);
  });
  grid.append(head);
  rows.forEach((rname, ri) => {
    const r = el('div', 'fg-heat__row');
    const rl = el('div', 'fg-heat__label');
    rl.append(txt(rname));
    r.append(rl);
    cols.forEach((_, ci) => {
      const v = Number((values[ri] || [])[ci]) || 0;
      const cell = el('div', 'fg-heat__cell');
      cell.style.setProperty('--v', (max > 0 ? Math.max(0, Math.min(1, v / max)) : 0).toFixed(3));
      cell.title = rname + ' · ' + cols[ci] + '：' + val(v) + (n.unit || '');
      r.append(cell);
    });
    grid.append(r);
  });
  w.append(grid);
  return w;
};

R.progress = (n) => {
  const w = applyTone(node('progress', 'fg-progress'), n.tone);
  const max = Number(n.max) || 100;
  const v = Number(n.value) || 0;
  const pct = max > 0 ? Math.max(0, Math.min(100, (v / max) * 100)) : 0;
  const track = el('div', 'fg-progress__track');
  const fill = el('div', 'fg-progress__fill');
  fill.style.width = pct.toFixed(1) + '%';
  track.append(fill);
  w.append(track);
  if (n.label) {
    const l = el('div', 'fg-progress__label');
    l.append(txt(n.label));
    w.append(l);
  }
  return w;
};

R.badge = (n) => {
  const w = applyTone(node('badge', 'fg-badge'), n.tone);
  w.append(txt(n.text));
  return w;
};

R.timeline = (n) => {
  const w = node('timeline', 'fg-timeline');
  const items = (Array.isArray(n.items) ? n.items : []).filter((i) => i && typeof i === 'object');
  if (!items.length) {
    const e = el('div', 'fg-empty');
    e.append(txt('还没有记录'));
    w.append(e);
    return w;
  }
  items.forEach((it) => {
    const i = applyTone(el('div', 'fg-timeline__item'), it.tone);
    const dot = el('div', 'fg-timeline__dot');
    i.append(dot);
    const body = el('div', 'fg-timeline__body');
    const when = el('div', 'fg-timeline__when');
    when.append(txt(it.when));
    const t = el('div', 'fg-timeline__title');
    t.append(txt(it.title));
    body.append(when, t);
    if (it.sub) {
      const s = el('div', 'fg-timeline__sub');
      s.append(txt(it.sub));
      body.append(s);
    }
    i.append(body);
    w.append(i);
  });
  return w;
};

R.countdown = (n) => {
  const w = applyTone(node('countdown', 'fg-countdown'), n.tone);
  let days = null;
  const t = new Date(n.target);
  if (!isNaN(t.getTime())) {
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    days = Math.ceil((t.getTime() - today.getTime()) / 86400000);
  }
  const num = el('div', 'fg-countdown__num');
  num.append(txt(days === null ? '—' : days));
  const lab = el('div', 'fg-countdown__label');
  lab.append(txt(n.label || (days === null ? '日期无效' : days < 0 ? '天前已到期' : '天后')));
  w.append(num, lab);
  return w;
};

R.callout = (n) => {
  const w = applyTone(node('callout', 'fg-callout'), n.tone || 'accent');
  w.setAttribute('role', 'note');
  if (n.title) {
    const t = el('div', 'fg-callout__title');
    t.append(txt(n.title));
    w.append(t);
  }
  const b = el('div', 'fg-callout__text');
  b.append(txt(n.text));
  w.append(b);
  return w;
};

R.text = (n) => {
  const w = applyTone(node('text', 'fg-text'), n.tone);
  w.append(mdNodes(String(n.md === undefined ? '' : n.md)));
  return w;
};

/** 极小 Markdown → DOM（只支持 **粗** *斜* `码` 与换行/短横线列表），全程 createElement，零标记注入 */
function mdNodes(src) {
  const frag = document.createDocumentFragment();
  const lines = src.split(/\r?\n/);
  let ul = null;
  lines.forEach((raw) => {
    const line = raw.trim();
    const li = line.match(/^[-*]\s+(.*)$/);
    if (li) {
      if (!ul) {
        ul = el('ul');
        frag.append(ul);
      }
      const item = el('li');
      appendInline(item, li[1]);
      ul.append(item);
      return;
    }
    ul = null;
    const p = el('p');
    appendInline(p, line);
    frag.append(p);
  });
  return frag;
}

function appendInline(parent, s) {
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g;
  let last = 0;
  let m;
  while ((m = re.exec(s))) {
    if (m.index > last) parent.append(txt(s.slice(last, m.index)));
    const tok = m[0];
    if (tok.startsWith('**')) {
      const b = el('strong');
      b.append(txt(tok.slice(2, -2)));
      parent.append(b);
    } else if (tok.startsWith('`')) {
      const c = el('code');
      c.append(txt(tok.slice(1, -1)));
      parent.append(c);
    } else {
      const i = el('em');
      i.append(txt(tok.slice(1, -1)));
      parent.append(i);
    }
    last = m.index + tok.length;
  }
  if (last < s.length) parent.append(txt(s.slice(last)));
}

R.input = (n, ctx) => {
  const w = el('div', 'fg-node fg-field');
  const id = 'f' + Math.random().toString(36).slice(2, 9);
  if (n.label) {
    const l = el('label', 'fg-field__label');
    l.setAttribute('for', id);
    l.append(txt(n.label));
    w.append(l);
  }
  const type = n.type || 'text';
  const cur = ctx.state ? ctx.state[n.bind] : undefined;
  let field;
  if (type === 'select') {
    field = el('select', 'fg-select');
    const opts = Array.isArray(n.options) ? n.options : [];
    opts.forEach((o) => {
      const ov = el('option');
      const isObj = o && typeof o === 'object';
      ov.value = String(isObj ? o.value : o);
      ov.append(txt(isObj ? o.label : o));
      if (String(cur) === ov.value) ov.selected = true;
      field.append(ov);
    });
    field.addEventListener('change', () => ctx.set(n.bind, field.value));
  } else if (type === 'textarea') {
    field = el('textarea', 'fg-textarea');
    field.value = cur === undefined || cur === null ? '' : String(cur);
    field.addEventListener('input', () => ctx.set(n.bind, field.value));
  } else {
    field = el('input', 'fg-input');
    field.type = type === 'number' ? 'number' : type === 'date' ? 'date' : 'text';
    field.value = cur === undefined || cur === null ? '' : String(cur);
    if (n.placeholder) field.placeholder = n.placeholder;
    if (n.min !== undefined) field.min = String(n.min);
    if (n.max !== undefined) field.max = String(n.max);
    field.addEventListener('input', () => {
      ctx.set(n.bind, type === 'number' ? (field.value === '' ? '' : Number(field.value)) : field.value);
    });
  }
  field.id = id;
  field.dataset.fgPath = ctx.__key || '';
  w.append(field);
  if (n.hint) {
    const h = el('div', 'fg-field__hint');
    h.append(txt(n.hint));
    w.append(h);
  }
  return w;
};

R.button = (n, ctx) => {
  const w = el('button', 'fg-node fg-btn');
  w.type = 'button';
  // ghost 是"次要按钮"的样式而非语义语气：不套 is-*，由 .fg-btn 的默认外观承担
  if (n.tone && n.tone !== 'ghost') applyTone(w, n.tone);
  else if (!n.tone) w.classList.add('is-accent');
  if (n.size === 'sm') w.classList.add('fg-btn--sm');
  w.append(txt(n.label));
  w.addEventListener('click', () => ctx.dispatch(n.action, n.payload || {}));
  return w;
};

R.tabs = (n, ctx) => {
  const w = node('tabs', 'fg-tabs');
  const tabs = (Array.isArray(n.tabs) ? n.tabs : []).filter((t) => t && typeof t === 'object');
  const key = ctx.uiKey ? ctx.uiKey(w) : 'tabs';
  let active = ctx.ui ? ctx.ui[key] : 0;
  if (typeof active !== 'number' || active < 0 || active >= tabs.length) active = 0;
  const nav = el('div', 'fg-tabs__nav');
  nav.setAttribute('role', 'tablist');
  const panel = el('div', 'fg-tabs__panel');
  const paint = (idx) => {
    if (ctx.ui) ctx.ui[key] = idx;
    [...nav.children].forEach((c, i) => {
      c.classList.toggle('is-active', i === idx);
      c.setAttribute('aria-selected', i === idx ? 'true' : 'false');
    });
    panel.replaceChildren();
    const outer = ctx.__key;
    ctx.__key = (outer || 'r') + '.t' + idx;
    panel.append(renderNodes(tabs[idx] ? tabs[idx].children : [], ctx));
    ctx.__key = outer;
  };
  tabs.forEach((t, i) => {
    const b = el('button', 'fg-tabs__tab' + (i === active ? ' is-active' : ''));
    b.type = 'button';
    b.setAttribute('role', 'tab');
    b.append(txt(t.label));
    b.addEventListener('click', () => paint(i));
    nav.append(b);
  });
  w.append(nav, panel);
  const outer0 = ctx.__key;
  ctx.__key = (outer0 || 'r') + '.t' + active;
  panel.append(renderNodes(tabs[active] ? tabs[active].children : [], ctx));
  ctx.__key = outer0;
  return w;
};

/* ─────────────────────────── 入口 ─────────────────────────── */
function renderNode(n, ctx) {
  if (n === null || n === undefined) return document.createDocumentFragment();
  if (typeof n === 'string' || typeof n === 'number') {
    const f = document.createDocumentFragment();
    f.append(txt(n));
    return f;
  }
  if (Array.isArray(n)) return renderNodes(n, ctx);
  const fn = R[n.t];
  if (!fn) {
    const w = node(n.t || '?', 'fg-unknown');
    w.append(txt('未知组件：' + String(n.t)));
    return w;
  }
  try {
    return fn(n, ctx);
  } catch (e) {
    const w = node(n.t, 'fg-node-error');
    w.append(txt('『' + n.t + '』组件渲染失败：' + (e && e.message ? e.message : String(e))));
    if (ctx.onError) ctx.onError(e, n);
    return w;
  }
}
function renderNodes(nodes, ctx) {
  const frag = document.createDocumentFragment();
  const list = Array.isArray(nodes) ? nodes : nodes === undefined || nodes === null ? [] : [nodes];
  const prev = ctx.__key || 'r';
  list.forEach((n, i) => {
    // 稳定路径：用于重绘后恢复输入焦点与光标位置
    ctx.__key = prev + '.' + i;
    frag.append(renderNode(n, ctx));
  });
  ctx.__key = prev;
  return frag;
}
const RENDERERS = R;

/**
 * FORGE · 沙箱执行层
 *
 * 为什么需要它：模型写的 view / actions 是**代码**。在宿主 realm 里跑 `new Function`
 * 不是安全边界——任何正则黑名单都能被 `[].constructor.constructor` 这类技巧绕过；
 * 更要命的现实风险是模型写出死循环，直接把整个应用锁死。
 *
 * 解法：把编译与执行搬进 **Web Worker**。
 *   1. Worker 里没有 document / window / localStorage / cookie —— DOM 逃逸面消失。
 *   2. 每次调用带**硬超时**，超时即 terminate —— 死循环不再能锁死应用。
 *   3. 页面 CSP 设 connect-src 'self'，即使真有代码逃回宿主，也无法把数据发到外网。
 *
 * 降级：环境不支持 Worker（少数 file:// 场景）时回退到宿主 realm 执行，
 * 并明确标记 mode: 'host'，在检视器里如实告知用户隔离等级下降了。
 */


/** Worker 主体。以函数形式书写，运行时 toString() 成 Blob —— 保持真实语法与可读性，且零构建步骤。 */
function forgeWorkerMain() {
  const cache = { blocked: null, view: null, actions: {}, id: null };

  function compile(src, blockedPattern) {
    if (typeof src !== 'string') throw new Error('源码不是字符串');
    const re = new RegExp(blockedPattern);
    const hit = src.match(re);
    if (hit) throw new Error('使用了被禁止的标识符 “' + hit[0] + '”');
    // eslint-disable-next-line no-new-func
    const fn = new Function(
      'Math', 'Date', 'JSON', 'Number', 'String', 'Array', 'Object', 'Boolean',
      'isNaN', 'parseInt', 'parseFloat', 'isFinite', 'encodeURIComponent', 'decodeURIComponent',
      '"use strict"; return (' + src + ');'
    )(Math, Date, JSON, Number, String, Array, Object, Boolean, isNaN, parseInt, parseFloat, isFinite, encodeURIComponent, decodeURIComponent);
    if (typeof fn !== 'function') throw new Error('求值结果不是函数');
    return fn;
  }

  function post(msg) {
    self.postMessage(msg);
  }

  self.onmessage = function (e) {
    const d = e.data || {};
    const rid = d.rid;
    try {
      if (d.op === 'load') {
        cache.blocked = d.blocked;
        cache.view = compile(d.view, d.blocked);
        cache.actions = {};
        const names = Object.keys(d.actions || {});
        for (let i = 0; i < names.length; i++) {
          const k = names[i];
          cache.actions[k] = compile(d.actions[k], d.blocked);
        }
        cache.id = d.id;
        post({ rid: rid, ok: true, result: { loaded: names.length + 1 } });
        return;
      }
      if (d.op === 'view') {
        if (!cache.view) throw new Error('工具尚未加载');
        const tree = cache.view(d.state);
        post({ rid: rid, ok: true, result: tree });
        return;
      }
      if (d.op === 'action') {
        const fn = cache.actions[d.action];
        if (!fn) throw new Error('动作不存在：' + d.action);
        const next = fn(d.state, d.payload || {});
        if (next === undefined) throw new Error('动作 ' + d.action + ' 返回了 undefined');
        post({ rid: rid, ok: true, result: next });
        return;
      }
      if (d.op === 'ping') {
        post({ rid: rid, ok: true, result: 'pong' });
        return;
      }
      throw new Error('未知操作 ' + d.op);
    } catch (err) {
      post({ rid: rid, ok: false, error: { message: err && err.message ? err.message : String(err), name: err && err.name } });
    }
  };
}

const WORKER_URL = (() => {
  try {
    const src = '(' + forgeWorkerMain.toString() + ')();';
    return URL.createObjectURL(new Blob([src], { type: 'text/javascript' }));
  } catch (e) {
    return null;
  }
})();

/**
 * 创建沙箱实例。
 * @returns {{load, view, action, dispose, mode}}
 */
function createSandbox(opts = {}) {
  const timeoutView = opts.timeoutView || 400;
  const timeoutAction = opts.timeoutAction || 400;
  let worker = null;
  let seq = 0;
  const pending = new Map();
  const mode = WORKER_URL && typeof Worker !== 'undefined' ? 'worker' : 'host';

  if (mode === 'worker') {
    try {
      worker = new Worker(WORKER_URL);
      worker.onmessage = (e) => {
        const d = e.data || {};
        const p = pending.get(d.rid);
        if (!p) return;
        pending.delete(d.rid);
        clearTimeout(p.timer);
        if (d.ok) p.resolve(d.result);
        else p.reject(new Error((d.error && d.error.message) || '沙箱执行失败'));
      };
      worker.onerror = (e) => {
        for (const [, p] of pending) {
          clearTimeout(p.timer);
          p.reject(new Error('沙箱崩溃：' + (e && e.message ? e.message : 'unknown')));
        }
        pending.clear();
      };
    } catch (e) {
      worker = null;
    }
  }

  const effectiveMode = worker ? 'worker' : 'host';
  const hostCache = { view: null, actions: {} };

  function call(op, payload, timeout) {
    if (!worker) return Promise.reject(new Error('no worker'));
    const rid = ++seq;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        pending.delete(rid);
        // 死循环：终止并重建，工具进入"需要修理"状态
        try {
          worker.terminate();
        } catch (e) {}
        worker = null;
        reject(new Error('执行超时（' + timeout + 'ms）——工具可能陷入死循环，已终止'));
      }, timeout);
      pending.set(rid, { resolve, reject, timer });
      worker.postMessage(Object.assign({ rid: rid, op: op }, payload));
    });
  }

  const api = { mode: effectiveMode };

  api.load = async (spec) => {
    const actions = spec.actions || {};
    if (worker) {
      return call('load', { id: spec.id, view: spec.view, actions: actions, blocked: BLOCKED_PATTERN }, timeoutView * 6);
    }
    // 宿主回退路径：隔离等级下降，但仍然先过同一套标识符闸门
    hostCache.view = compileFn(spec.view, 'view');
    hostCache.actions = {};
    for (const [k, v] of Object.entries(actions)) hostCache.actions[k] = compileFn(v, 'action ' + k);
    return { loaded: Object.keys(actions).length + 1 };
  };

  api.view = async (state) => {
    if (worker) return call('view', { state: state }, timeoutView);
    if (!hostCache.view) throw new Error('工具尚未加载');
    return hostCache.view(deepClone(state));
  };

  api.action = async (name, state, payload) => {
    if (worker) return call('action', { action: name, state: state, payload: payload }, timeoutAction);
    const fn = hostCache.actions[name];
    if (!fn) throw new Error('动作不存在：' + name);
    // 宿主路径下 state 曾经是内核的**活对象**，直接递进去有两个后果，都很糟：
    //   一、工具代码如果原地改它，真实数据当场被写脏，且没有任何撤销点；
    //   二、因为改的就是同一个对象，内核比对前后快照时会判成"没变化"，
    //       于是这次污染连账本都进不去——静默丢数据，最难查的那种。
    // 递一份克隆进去，工具怎么改都只改到克隆上。worker 路径天然结构化克隆，不需要这层。
    const next = fn(deepClone(state), payload || {});
    if (next === undefined) throw new Error('动作 ' + name + ' 返回了 undefined');
    return next;
  };

  api.dispose = () => {
    if (worker) {
      try {
        worker.terminate();
      } catch (e) {}
      worker = null;
    }
    for (const [, p] of pending) {
      clearTimeout(p.timer);
      p.reject(new Error('沙箱已销毁'));
    }
    pending.clear();
  };

  return api;
}

/**
 * FORGE · 运行时（State Machine）
 *
 * 一个工具的一生：状态 → 动作 → 新状态 → 渲染树 → DOM。
 * 三条不变量：
 *   1. 状态永远是不可变替换，绝不被原地修改（撤销因此是廉价的）。
 *   2. 每个动作都进账本（谁、何时、动了什么），所以"我昨天改了什么"永远答得出来。
 *   3. 一切执行都在沙箱里，带硬超时；工具崩了只影响它自己，不牵连工作台。
 */


const UNDO_LIMIT = 60;
function createRuntime(spec, initialState, opts = {}) {
  const sandbox = createSandbox(opts);
  let current = deepClone(initialState !== undefined ? initialState : spec.initial || {});
  let undoStack = [];
  let redoStack = [];
  const ledger = [];
  const listeners = new Set();
  const ui = {}; // 临时界面状态（如当前 tab），不进工具数据、不入库
  let disposed = false;
  let loadPromise = null;
  let chain = Promise.resolve();
  let health = { ok: true, lastError: null, failures: 0, lastRunAt: null, runs: 0 };
  let lastTree = null;

  function emit(kind, detail) {
    for (const cb of listeners) {
      try {
        cb(kind, detail);
      } catch (e) {
        /* 监听器出错不应影响工具 */
      }
    }
  }

  function ensureLoaded() {
    if (disposed) return Promise.reject(new Error('运行时已销毁'));
    if (!loadPromise) {
      loadPromise = sandbox.load(Object.assign({}, spec, { id: spec.id || 'tool' })).catch((e) => {
        loadPromise = null;
        throw e;
      });
    }
    return loadPromise;
  }

  const runtime = {
    get state() {
      return current;
    },
    get ui() {
      return ui;
    },
    get health() {
      return Object.assign({}, health);
    },
    get mode() {
      return sandbox.mode;
    },
    get canUndo() {
      return undoStack.length > 0;
    },
    get canRedo() {
      return redoStack.length > 0;
    },

    spec,

    async view() {
      await ensureLoaded();
      const snapshot = current;
      const t0 = performance.now();
      try {
        const tree = await sandbox.view(snapshot);
        health.ok = true;
        health.lastError = null;
        health.lastRunAt = new Date().toISOString();
        health.runs++;
        health.lastRenderMs = Math.round(performance.now() - t0);
        lastTree = tree;
        return tree;
      } catch (e) {
        health.ok = false;
        health.lastError = e.message;
        health.failures++;
        throw e;
      }
    },

    get lastTree() {
      return lastTree;
    },

    /**
     * 派发一个动作。
     *
     * 内置动作（增删改查）是纯对象变换，**同步执行**：这样"敲一个字 → 状态更新 → 重绘 →
     * 焦点归位"发生在同一个任务里，浏览器不会看到一帧失焦的输入框。走 Promise 链的话，
     * 每一击键都会闪一下。
     *
     * 领域动作要进沙箱，天然异步，排进队列。
     * 出错时返回的 Promise 会**如实拒绝**（调用方必须处理），但内部队列照常继续，
     * 一件工具出错不会让后续操作全部卡死。静默吞错是信任崩塌的起点，绝不这么做。
     */
    dispatch(action, payload) {
      if (BUILTIN_ACTIONS[action]) {
        try {
          commit(action, payload);
          return Promise.resolve();
        } catch (e) {
          health.ok = false;
          health.lastError = e.message;
          return Promise.reject(e);
        }
      }
      const p = chain.then(() => doDispatch(action, payload));
      chain = p.then(
        () => undefined,
        () => undefined
      );
      return p;
    },

    set(bind, value) {
      return runtime.dispatch('__set', { key: bind, value: value }).catch((e) => {
        health.ok = false;
        health.lastError = e.message;
        emit('error', e);
      });
    },

    undo() {
      if (!undoStack.length) return false;
      redoStack.push(current);
      current = undoStack.pop();
      ledger.push({ at: new Date().toISOString(), action: '撤销', undo: true });
      emit('change', { action: 'undo' });
      return true;
    },

    redo() {
      if (!redoStack.length) return false;
      undoStack.push(current);
      current = redoStack.pop();
      ledger.push({ at: new Date().toISOString(), action: '重做', redo: true });
      emit('change', { action: 'redo' });
      return true;
    },

    /** 换一份 spec 与状态（用于"改一句话"重铸或版本回滚） */
    async reload(nextSpec, nextState) {
      runtime.spec = nextSpec;
      spec = nextSpec;
      current = deepClone(nextState !== undefined ? nextState : nextSpec.initial || {});
      undoStack = [];
      redoStack = [];
      loadPromise = null;
      await ensureLoaded();
      emit('change', { action: 'reload' });
    },

    onChange(cb) {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },

    ledger(limit) {
      return limit ? ledger.slice(-limit) : ledger.slice();
    },

    stats() {
      return {
        mode: sandbox.mode,
        runs: health.runs,
        failures: health.failures,
        lastRenderMs: health.lastRenderMs,
        lastRunAt: health.lastRunAt,
        lastError: health.lastError,
        ledgerSize: ledger.length,
      };
    },

    dispose() {
      disposed = true;
      listeners.clear();
      sandbox.dispose();
    },
  };

  async function doDispatch(action, payload) {
    if (disposed) return;
    await ensureLoaded();
    const next = await sandbox.action(action, current, payload);
    commit(action, payload, next);
  }

  /** 提交一次状态变更：不可变替换 + 撤销栈 + 账本 + 通知。内置与沙箱动作共用。 */
  function commit(action, payload, providedNext) {
    if (disposed) return;
    const before = current;
    const next = providedNext !== undefined ? providedNext : BUILTIN_ACTIONS[action].run(current, payload || {});
    if (next === undefined || next === null) throw new Error('动作 ' + action + ' 没有返回新状态');
    if (typeof next !== 'object') throw new Error('动作 ' + action + ' 必须返回对象状态');
    if (JSON.stringify(next) === JSON.stringify(before)) {
      ledger.push({ at: new Date().toISOString(), action: action, noop: true });
      return;
    }
    undoStack.push(before);
    if (undoStack.length > UNDO_LIMIT) undoStack.shift();
    redoStack = [];
    current = next;
    ledger.push({
      at: new Date().toISOString(),
      action: action,
      payload: payload && Object.keys(payload).length ? summarise(payload) : undefined,
      changed: changedKeys(before, next),
    });
    emit('change', { action: action });
  }

  function summarise(p) {
    try {
      const s = JSON.stringify(p);
      return s.length > 120 ? s.slice(0, 117) + '…' : s;
    } catch (e) {
      return '(不可序列化)';
    }
  }

  function changedKeys(a, b) {
    const keys = new Set([...Object.keys(a || {}), ...Object.keys(b || {})]);
    const out = [];
    for (const k of keys) {
      if (JSON.stringify(a ? a[k] : undefined) !== JSON.stringify(b ? b[k] : undefined)) out.push(k);
    }
    return out.slice(0, 6);
  }

  return runtime;
}

/** 供外壳使用：从状态里挑几个数字，做"这个工具为你省了什么"的粗略度量 */
function stateSize(state) {
  try {
    return JSON.stringify(state).length;
  } catch (e) {
    return 0;
  }
}

const FORGE = { createRuntime: createRuntime, renderNodes: renderNodes, validateSpec: validateSpec, BUILTIN_ACTIONS: BUILTIN_ACTIONS };
globalThis.FORGE = FORGE;