/**
 * S.Y.N.A.P.S.E — language switch (English / Bulgarian).
 *
 * The pages are written in Bulgarian. When the language is English (the
 * default), this script translates every Bulgarian text on the page — static
 * text, text that scripts add later and messages coming from the server —
 * using the dictionary below. Switching language saves the choice and reloads.
 *
 * Load it first in <head>:  <script src="/static/js/i18n.js"></script>
 */
(function () {
  const STORAGE_KEY = 'synapse-lang';
  const lang = localStorage.getItem(STORAGE_KEY) === 'bg' ? 'bg' : 'en';
  document.cookie = 'synapse_lang=' + lang + '; path=/; max-age=31536000; SameSite=Lax';
  document.documentElement.setAttribute('lang', lang);

  /* ── Exact phrases: Bulgarian → English ── */
  const DICT = {
    // Page titles & navigation
    'Вход - S.Y.N.A.P.S.E': 'Login - S.Y.N.A.P.S.E',
    'Регистрация - S.Y.N.A.P.S.E': 'Register - S.Y.N.A.P.S.E',
    'Админ - S.Y.N.A.P.S.E': 'Admin - S.Y.N.A.P.S.E',
    'Ръчен режим - S.Y.N.A.P.S.E': 'Manual mode - S.Y.N.A.P.S.E',
    'Сценарий - S.Y.N.A.P.S.E': 'Scenario - S.Y.N.A.P.S.E',
    'Цвят - S.Y.N.A.P.S.E': 'Color - S.Y.N.A.P.S.E',
    'Емоция - S.Y.N.A.P.S.E': 'Emotion - S.Y.N.A.P.S.E',
    'Обект - S.Y.N.A.P.S.E': 'Object - S.Y.N.A.P.S.E',
    'Профил - S.Y.N.A.P.S.E': 'Profile - S.Y.N.A.P.S.E',
    'S.Y.N.A.P.S.E — Админ': 'S.Y.N.A.P.S.E — Admin',
    'S.Y.N.A.P.S.E — Вход': 'S.Y.N.A.P.S.E — Login',
    'S.Y.N.A.P.S.E — Регистрация': 'S.Y.N.A.P.S.E — Register',
    'S.Y.N.A.P.S.E — Интелигентна ароматна система': 'S.Y.N.A.P.S.E — Intelligent aroma system',
    'Меню': 'Menu',
    'Навигация': 'Navigation',
    'Назад': 'Back',
    'Назад към менюто': 'Back to menu',
    'Изход': 'Log out',
    'Тема': 'Theme',
    'Превключи тема': 'Toggle theme',
    'Профил': 'Profile',
    'Потребител': 'User',
    'Админ панел': 'Admin panel',

    // Modes
    'Ръчен': 'Manual',
    'Ръчен режим': 'Manual mode',
    'Сценарий': 'Scenario',
    'Цвят': 'Color',
    'Емоция': 'Emotion',
    'Обект': 'Object',
    'Директен': 'Direct',
    'Програма': 'Program',
    'Камера': 'Camera',
    'Статистика': 'Statistics',
    'Интелигентна ароматна система · изберете режим': 'Intelligent aroma system · choose a mode',
    'Управление на всеки разпрашител': 'Control each diffuser',
    'Последователности и шаблони': 'Sequences and templates',
    'Аромат според разпознат цвят': 'Aroma based on the detected color',
    'Аромат според настроението': 'Aroma based on your mood',
    'Разпознаване на предмети': 'Object recognition',
    'Диаграма на текущите нива на всички аромати': 'Chart of the current levels of all aromas',
    'дифузера': 'diffusers',
    'режима': 'modes',
    'средно': 'average',

    // Login / register / 2FA
    'Вход': 'Log in',
    'Вход с Google': 'Sign in with Google',
    'Влезте в системата, за да управлявате разпрашителите.': 'Sign in to control the diffusers.',
    'Email / Телефон / Потребител': 'Email / Phone / Username',
    'Парола': 'Password',
    'Нямате акаунт?': "Don't have an account?",
    'Имате акаунт?': 'Already have an account?',
    'Регистрация': 'Register',
    'Влизане...': 'Signing in...',
    'Грешка при вход': 'Login error',
    'Пренасочване към Google...': 'Redirecting to Google...',
    'Проверка на 2FA...': 'Checking 2FA...',
    'Потвърди 2FA': 'Confirm 2FA',
    'Въведете 2FA кода.': 'Enter the 2FA code.',
    'Вашият 2FA код:': 'Your 2FA code:',
    'Невалиден код': 'Invalid code',
    '2FA код (6 цифри)': '2FA code (6 digits)',
    'Сесията ви е прекратена от администратор. Влезте отново.': 'Your session was ended by an administrator. Please log in again.',
    'Създайте акаунт за достъп до S.Y.N.A.P.S.E.': 'Create an account to access S.Y.N.A.P.S.E.',
    'Създай акаунт': 'Create account',
    'Създаване на акаунт...': 'Creating account...',
    'Грешка при регистрация': 'Registration error',
    'Успешна регистрация! Пренасочване към вход...': 'Registered successfully! Redirecting to login...',
    'Име': 'Name',
    'Телефон': 'Phone',
    'Телефон (по избор)': 'Phone (optional)',
    'Email (по избор)': 'Email (optional)',

    // Server messages
    'Невалидна CAPTCHA': 'Invalid CAPTCHA',
    'Невалидни данни за вход': 'Invalid login details',
    'Моля изчакайте 20 секунди преди нов код': 'Please wait 20 seconds before requesting a new code',
    'Въведете 2FA кода от SMS.': 'Enter the 2FA code from the SMS.',
    'Кодът е изпратен по SMS на регистрирания телефон.': 'The code was sent by SMS to your registered phone.',
    'Няма телефон в профила — вижте кода по-долу.': 'No phone in your profile — see the code below.',
    'SMS не може да се изпрати (Twilio Trial — номерът не е верифициран). Използвайте кода по-долу.':
      'SMS could not be sent (Twilio trial — number not verified). Use the code below.',
    'SMS не се изпрати — използвайте кода по-долу.': 'SMS was not sent — use the code below.',
    'Няма активна 2FA сесия': 'No active 2FA session',
    '2FA кодът е изтекъл': 'The 2FA code has expired',
    'Невалиден 2FA код': 'Invalid 2FA code',
    'Потребителят не е намерен': 'User not found',
    'Сесията е прекратена от admin': 'Session ended by an admin',
    'Липсва GOOGLE_CLIENT_ID': 'GOOGLE_CLIENT_ID is missing',
    'Потребител/Email/Телефон вече съществува': 'Username/email/phone already exists',
    'Потребителското име трябва да е поне 3 символа': 'Username must be at least 3 characters',
    'Паролата трябва да е поне 6 символа': 'Password must be at least 6 characters',
    'Новата парола трябва да е поне 6 символа': 'The new password must be at least 6 characters',
    'Нужен е email или телефон': 'An email or phone number is required',
    'Въведете текущата парола': 'Enter your current password',
    'Текущата парола е грешна': 'The current password is wrong',
    'Този email вече се използва': 'This email is already in use',
    'Този телефон вече се използва': 'This phone number is already in use',
    'Името е задължително': 'Name is required',
    'Името на шаблона е задължително': 'Template name is required',
    'Шаблонът е празен': 'The template is empty',
    'Шаблонът не е намерен': 'Template not found',
    'Невалиден дифузер': 'Invalid diffuser',
    'Невалиден номер': 'Invalid number',
    'Няма връзка': 'No connection',
    'Няма отговор': 'No response',
    'Няма промени': 'No changes',
    'Не може да махнете admin правата от себе си': "You can't remove admin rights from yourself",
    'Не може да махнете последния admin': "You can't remove the last admin",
    'Не може да прекратите собствената си сесия оттук': "You can't end your own session from here",
    'Използвайте „Изгонить сесия“ за отделни сесии (не всички ваши).': 'Use "Kick" for single sessions (not all of your own).',

    // Diffusers / manual
    'Вентилатор': 'Fan',
    'Активен': 'Active',
    'Изключен': 'Off',
    'Блокирано': 'Blocked',
    'Готов за команди': 'Ready for commands',
    'Изпращане...': 'Sending...',
    'Изчакайте, изпълнява се команда...': 'Please wait, a command is running...',
    'Натиснете бутон, за да активирате разпрашител': 'Press a button to activate a diffuser',
    'Презареди': 'Refill',
    'Презареди избраните': 'Refill selected',
    'Презареждане на разпрашители': 'Refill diffusers',
    'Маркирайте кои разпрашители са презаредени с течност': 'Mark which diffusers have been refilled with liquid',
    'Изберете поне един разпрашител': 'Select at least one diffuser',
    'Избери всички': 'Select all',
    'Отказ': 'Cancel',
    'Запази': 'Save',
    'По подразбиране': 'Default',
    'Преименувай аромат': 'Rename aroma',
    'Въведете персонално име за този разпрашител': 'Enter a custom name for this diffuser',
    'Напр. Sweet Cinnamon': 'E.g. Sweet Cinnamon',
    'Грешка при зареждане на нивата:': 'Error loading levels:',
    'Грешка при запазване': 'Error saving',

    // Scenario / queue
    'Опашка': 'Queue',
    'Все още няма добавени стъпки': 'No steps added yet',
    'Добавете стъпки от бутоните долу': 'Add steps with the buttons below',
    'Добавете стъпки и стартирайте последователността': 'Add steps and start the sequence',
    'Добави': 'Add',
    'Добави стъпка': 'Add step',
    'Добави вентилатор': 'Add fan',
    'Вентилатор (почивка)': 'Fan (pause)',
    'Натисни за добавяне': 'Tap to add',
    'Колко секунди да работи?': 'How many seconds should it run?',
    'Минимум 3 секунди (Arduino се нуждае от поне 640ms за вкл/изкл)': 'Minimum 3 seconds (the Arduino needs at least 640 ms to switch on/off)',
    'секунди': 'seconds',
    'Старт': 'Start',
    'Спри': 'Stop',
    'Спиране...': 'Stopping...',
    'Спряно': 'Stopped',
    'Изчисти': 'Clear',
    'Премахни': 'Remove',
    'Изпълнява се': 'Running',
    'Сценарият завърши успешно': 'The scenario finished successfully',
    'Мои шаблони': 'My templates',
    'Запази шаблон': 'Save template',
    'Зареди': 'Load',
    'Изтрий': 'Delete',
    'Изберете шаблон —': 'Choose a template —',
    '— Изберете шаблон —': '— Choose a template —',
    'Име на шаблона:': 'Template name:',
    'Шаблонът е запазен': 'Template saved',
    'Шаблонът е изтрит': 'Template deleted',
    'Изтриване на този шаблон?': 'Delete this template?',
    'Грешка при изтриване': 'Error deleting',

    // Camera modes
    'Стартирай': 'Start',
    'Покажи камера': 'Show camera',
    'Скрий камера': 'Hide camera',
    'Натиснете Стартирай': 'Press Start',
    'Натиснете Стартирай за да започнете': 'Press Start to begin',
    'Грешка при стартиране': 'Error starting',
    'Разпознава се': 'Detecting',
    'Стабилизира се': 'Stabilizing',
    'Цветова палитра': 'Color palette',
    'Покажете цветен обект': 'Show a colored object',
    'Покажете цветен обект пред камерата': 'Show a colored object to the camera',
    'Търси цвят...': 'Looking for a color...',
    'Червен': 'Red', 'Оранжев': 'Orange', 'Жълт': 'Yellow', 'Зелен': 'Green',
    'Син': 'Blue', 'Лилав': 'Purple', 'Бял': 'White', 'Кафяв': 'Brown', 'Тъмен': 'Dark',
    'Аромат според настроението (DeepFace — 7 емоции)': 'Aroma based on your mood (DeepFace — 7 emotions)',
    'Емоции → дифузер': 'Emotions → diffuser',
    'Покажете лице пред камерата': 'Show your face to the camera',
    'Търси лице и емоция...': 'Looking for a face and emotion...',
    'Дифузер 8': 'Diffuser 8',
    'не се използва в този режим': 'not used in this mode',
    'Щастие': 'Happy', 'Неутрално': 'Neutral', 'Тъга': 'Sad', 'Изненада': 'Surprise',
    'Гняв': 'Angry', 'Страх': 'Fear', 'Отвращение': 'Disgust',
    'Разпознаване на предмети с AI камера': 'Object recognition with an AI camera',
    'Разпознавани обекти': 'Recognized objects',
    'Търси обекти...': 'Looking for objects...',
    'Няма детекции': 'No detections',
    'Последно задействан': 'Last triggered',
    'увереност': 'confidence',
    'Торта': 'Cake', 'Цвете': 'Flower', 'Растение': 'Plant', 'Чаша кафе': 'Coffee cup', 'Десерт': 'Dessert',

    // Profile
    'Лична информация': 'Personal information',
    'Персонализирайте акаунта си, ароматите и настройките.': 'Personalize your account, aromas and settings.',
    'За мен': 'About me',
    'Кратко описание...': 'Short description...',
    'Пол': 'Gender',
    'Мъж': 'Male', 'Жена': 'Female', 'Друго': 'Other',
    'Предпочитам да не казвам': 'Prefer not to say',
    'Не е избран —': 'Not selected —',
    '— Не е избран —': '— Not selected —',
    'Хобита (разделени със запетая)': 'Hobbies (comma-separated)',
    'напр. йога, четене, музика': 'e.g. yoga, reading, music',
    'Запази профила': 'Save profile',
    'Профилът е запазен': 'Profile saved',
    'Мои аромати (дифузери 1–8)': 'My aromas (diffusers 1–8)',
    'Промените се запазват за този акаунт и се виждат в Ръчен режим и Сценарий.':
      'Changes are saved to this account and appear in Manual mode and Scenario.',
    'Запази аромати': 'Save aromas',
    'Запазване на аромати...': 'Saving aromas...',
    'Ароматите са запазени за акаунта': 'Aromas saved to your account',
    'Смени паролата': 'Change password',
    'Текуща парола': 'Current password',
    'Текуща парола (по избор)': 'Current password (optional)',
    'Нова парола': 'New password',
    'Въведете текущата и новата парола.': 'Enter your current and new password.',
    'Смяна на парола...': 'Changing password...',
    'Паролата е сменена': 'Password changed',
    'Запазване...': 'Saving...',

    // Admin
    'Потребители': 'Users',
    'Активни сесии': 'Active sessions',
    'Разпрашители (1–9)': 'Diffusers (1–9)',
    'Действия': 'Actions',
    'Време': 'Time',
    'Събитие': 'Event',
    'Детайли': 'Details',
    'Последно': 'Last seen',
    'Ниво': 'Level',
    'Състояние': 'State',
    'Изгони': 'Kick',
    'Изгони всички сесии': 'Kick all sessions',
    'Изгони тази сесия? Потребителят ще трябва да влезе отново.': 'Kick this session? The user will have to log in again.',
    'Няма активни сесии': 'No active sessions',
    'Няма събития': 'No events',
    'Нямате достъп': 'Access denied',
    'Не можете да махнете admin от себе си': "You can't remove admin from yourself",
    'Запазено.': 'Saved.',
    'Зареждане...': 'Loading...',
    'тази сесия': 'this session',
    'вие': 'you',
    'вкл': 'on',
    'изкл': 'off',
    'конфигуриран': 'configured',
    'липсва': 'missing',

    // Generic
    'Грешка': 'Error',
    'Грешка:': 'Error:',
    'Максимум още:': 'Max. more:',
    '2FA кодът не можа да бъде изпратен по SMS. Свържете се с администратор.': 'The 2FA code could not be sent by SMS. Please contact the administrator.',
    'Твърде много грешни кодове. Влезте отново.': 'Too many wrong codes. Please log in again.',
    '2FA / вход (последни събития)': '2FA / login (latest events)',
    'SMS не стигна (Twilio Trial). Въведете този код по-долу.': 'The SMS did not arrive (Twilio trial). Enter this code below.',
  };

  /* ── Phrases with numbers / names inside ── */
  const PATTERNS = [
    [/^Разпрашител (\d+) е на ([\d.]+)% - моля презаредете$/, 'Diffuser $1 is at $2% - please refill'],
    [/^Разпрашител (\d+) \((.+?)\) няма достатъчно течност! Налични: (\d+)с, заявени: (\d+)с(.*)$/, (m, a, b, c, d, rest) => `Diffuser ${a} (${b}) doesn't have enough liquid! Available: ${c}s, already queued: ${d}s${tr(rest)}`],
    [/^Разпрашител (\d+)$/, 'Diffuser $1'],
    [/^Добави разпрашител (\d+)$/, 'Add diffuser $1'],
    [/^Преименувай аромат (\d+)$/, 'Rename aroma $1'],
    [/^Запазено име за разпрашител (\d+) \(акаунт\)$/, 'Name saved for diffuser $1 (account)'],
    [/^Възстановено име по подразбиране за (\d+)$/, 'Default name restored for $1'],
    [/^Презаредени (\d+) разпрашителя$/, 'Refilled $1 diffusers'],
    [/^Налично: ([\d.]+)с \(([\d.]+)%\)$/, 'Available: $1s ($2%)'],
    [/^Добавено: (.+) — (\d+)с$/, 'Added: $1 — $2s'],
    [/^Пускам (.+?)(\.\.\.)?$/, 'Starting $1$2'],
    [/^Спирам (.+?)(\.\.\.)?$/, 'Stopping $1$2'],
    [/^Остават (\d+)с$/, '$1s left'],
    [/^Зареден шаблон: (.+)$/, 'Template loaded: $1'],
    [/^(\d+)м (\d+)с$/, '$1m $2s'],
    [/^(\d+)с$/, '$1s'],
    [/^Общо:$/, 'Total:'],
    [/^Активен: (.+)$/, (m, x) => 'Active: ' + tr(x)],
    [/^Вижда: (.+)$/, (m, x) => 'Sees: ' + tr(x)],
    [/^Стабилизира се: (.+)$/, (m, x) => 'Stabilizing: ' + tr(x)],
    [/^Увереност: (.+)$/, 'Confidence: $1'],
    [/^(\d+)% увереност$/, '$1% confidence'],
    [/^Изгони всички сесии на (.+)\?$/, 'Kick all sessions of $1?'],
    [/^Изгонени (\d+) сесии за (.+)$/, 'Kicked $1 sessions of $2'],
    [/^Twilio: (конфигуриран|липсва) · обновено (.+)$/, (m, a, b) => `Twilio: ${tr(a)} · updated ${b}`],
    [/^код:$/, 'code:'],
    [/^канал: (.*)$/, 'channel: $1'],
    [/^изгонени: (.*)$/, 'kicked: $1'],
    [/^Твърде много неуспешни опити\. Опитайте отново след (\d+) мин\.$/, 'Too many failed attempts. Try again in $1 min.'],
    [/^Грешка: (.*)$/, (m, x) => 'Error: ' + tr(x)],
  ];

  const CYR = /[А-Яа-яЁёЪъЬьЮюЩщ]/;
  // longest first, for translating phrases inside longer texts
  const PHRASES = Object.keys(DICT).filter((k) => k.length >= 4).sort((a, b) => b.length - a.length);

  function tr(text) {
    if (!text || !CYR.test(text)) return text;
    // keep surrounding spaces and leading icons/symbols (✅ 🎨 ⚠ ▶ …)
    const m = text.match(/^([^А-Яа-яЁёA-Za-z0-9„"(—–-]*)([\s\S]*?)(\s*)$/);
    const lead = m ? m[1] : '';
    const core = m ? m[2] : text;
    const trail = m ? m[3] : '';

    if (Object.prototype.hasOwnProperty.call(DICT, core)) return lead + DICT[core] + trail;
    for (const [re, rep] of PATTERNS) {
      if (re.test(core)) return lead + core.replace(re, rep) + trail;
    }
    // fallback: replace known phrases inside the text
    let out = core.replace(/(\d+)\s?с(?![А-Яа-яЁё])/g, '$1s').replace(/(\d+)м(?![А-Яа-яЁё])/g, '$1m');
    for (const p of PHRASES) {
      if (out.includes(p)) out = out.split(p).join(DICT[p]);
      if (!CYR.test(out)) break;
    }
    return lead + out + trail;
  }

  window.SynapseI18n = {
    lang,
    t: (s) => (lang === 'en' ? tr(s) : s),
    setLang(next) {
      localStorage.setItem(STORAGE_KEY, next);
      document.cookie = 'synapse_lang=' + next + '; path=/; max-age=31536000; SameSite=Lax';
      location.reload();
    },
  };

  /* ── Language button ── */
  function makeButton(className) {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = className;
    btn.id = 'langToggle';
    btn.textContent = lang === 'en' ? 'BG' : 'EN';
    btn.title = lang === 'en' ? 'Switch to Bulgarian' : 'Превключи на английски';
    btn.setAttribute('aria-label', btn.title);
    btn.addEventListener('click', () => window.SynapseI18n.setLang(lang === 'en' ? 'bg' : 'en'));
    return btn;
  }

  function addButton() {
    if (document.getElementById('langToggle')) return;
    // pages with the sidebar: next to the theme button in the sidebar footer
    const actions = document.querySelector('.sidebar-footer-actions');
    if (actions) {
      actions.insertBefore(makeButton('sidebar-btn sidebar-btn-lang'), actions.firstChild);
      return;
    }
    // login / register: next to the visible theme toggle in the header
    const theme = document.getElementById('themeToggle');
    if (theme && !theme.hidden && theme.offsetParent !== null) {
      const group = document.createElement('div');
      group.style.cssText = 'display:flex;align-items:center;gap:8px;';
      theme.parentNode.insertBefore(group, theme);
      group.appendChild(makeButton('theme-toggle lang-toggle'));
      group.appendChild(theme);
      return;
    }
    // anything else (admin): small floating button
    document.body.appendChild(makeButton('lang-toggle lang-toggle--floating'));
  }

  const style = document.createElement('style');
  style.textContent = `
    .lang-toggle { font-weight: 700; font-size: 0.85rem; letter-spacing: 0.04em; }
    .lang-toggle--floating {
      position: fixed; right: 16px; bottom: 16px; z-index: 999;
      width: 48px; height: 40px; border-radius: 12px; cursor: pointer;
      border: 1px solid var(--border, rgba(255,255,255,0.15));
      background: rgba(16, 16, 38, 0.85); color: var(--text-primary, #fff);
      backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px); margin: 0;
    }
    .sidebar-btn-lang { flex: 0 0 auto; min-width: 48px; font-weight: 700; }
  `;
  document.head.appendChild(style);

  document.addEventListener('DOMContentLoaded', () => {
    addButton();
    // the sidebar is built by a script at the end of <body>; try again once it exists
    setTimeout(addButton, 0);
  });

  if (lang !== 'en') return;

  /* ── Translate the page (English only) ── */
  const ATTRS = ['placeholder', 'title', 'aria-label', 'alt'];

  function translateNode(node) {
    if (node.nodeType === Node.TEXT_NODE) {
      const p = node.parentNode;
      if (p && (p.nodeName === 'SCRIPT' || p.nodeName === 'STYLE')) return;
      const v = node.nodeValue;
      if (CYR.test(v)) {
        const t = tr(v);
        if (t !== v) node.nodeValue = t;
      }
      return;
    }
    if (node.nodeType !== Node.ELEMENT_NODE) return;
    if (node.nodeName === 'SCRIPT' || node.nodeName === 'STYLE') return;
    translateAttrs(node);
    const walker = document.createTreeWalker(node, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
    let n = walker.nextNode();
    while (n) {
      if (n.nodeType === Node.TEXT_NODE) translateNode(n);
      else translateAttrs(n);
      n = walker.nextNode();
    }
  }

  function translateAttrs(el) {
    for (const a of ATTRS) {
      const v = el.getAttribute && el.getAttribute(a);
      if (v && CYR.test(v)) {
        const t = tr(v);
        if (t !== v) el.setAttribute(a, t);
      }
    }
    if (el.nodeName === 'INPUT' && /^(button|submit)$/i.test(el.type) && CYR.test(el.value)) {
      const t = tr(el.value);
      if (t !== el.value) el.value = t;
    }
  }

  // catch everything: parser output and text that scripts add later
  const observer = new MutationObserver((mutations) => {
    for (const m of mutations) {
      if (m.type === 'characterData') translateNode(m.target);
      else if (m.type === 'attributes') translateAttrs(m.target);
      else m.addedNodes.forEach(translateNode);
    }
  });
  observer.observe(document.documentElement, {
    subtree: true, childList: true, characterData: true,
    attributes: true, attributeFilter: ATTRS,
  });

  document.addEventListener('DOMContentLoaded', () => translateNode(document.documentElement));

  // pop-up dialogs
  const _alert = window.alert.bind(window);
  const _confirm = window.confirm.bind(window);
  const _prompt = window.prompt.bind(window);
  window.alert = (msg) => _alert(tr(String(msg)));
  window.confirm = (msg) => _confirm(tr(String(msg)));
  window.prompt = (msg, def) => _prompt(tr(String(msg)), def);
})();
