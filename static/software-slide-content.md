# Software Slide — S.Y.N.A.P.S.E

Copy-paste content for PowerPoint. Slide title suggestion:

**Software Architecture — Key Integrations**

---

## Slide layout (5 boxes)

### 1. Arduino Bridge
- Serial връзка с Arduino през USB (`/dev/ttyACM0`, 115200 baud)
- Изпраща команди 1–8 за включване/изключване на разпрашители
- Чака отговор от firmware с timeout (~600 ms)
- **Роля:** hardware bridge между FastAPI backend и физическия контролер

**Какво да кажеш:**  
„Arduino Bridge е модулът, който превежда web/API командите в serial команди към Arduino. Това отделя software логиката от hardware управлението и прави системата по-надеждна.“

---

### 2. Google OAuth 2.0
- Login с Google акаунт (OAuth 2.0 Authorization Code flow)
- `state` token в session → защита от CSRF
- Автоматично създаване на потребител в SQLite
- Redirect URI работи и локално, и през production URL

**Какво да кажеш:**  
„Google OAuth позволява бърз и сигурен вход без да пазим Google пароли. След успешна автентикация backend-ът създава или намира локален user profile.“

---

### 3. Twilio SMS + 2FA
- След login се генерира 6-цифрен код (валиден 5 мин.)
- Изпращане по SMS чрез Twilio REST API
- Допълнителен security layer преди достъп до системата
- Ако SMS fail-не → fallback в server log (development)

**Какво да кажеш:**  
„Twilio се използва за двустепенна автентикация. Това е важно, защото системата управлява физически устройства и трябва да ограничим неоторизиран достъп.“

---

### 4. CAPTCHA
- Математическа CAPTCHA (напр. `3 + 7 = ?`) при login/register
- Отговорът се пази в server-side session
- One-time validation — след употреба се изтрива
- Лека защита срещу automated bot атаки

**Какво да кажеш:**  
„CAPTCHA-та е прост bot shield преди auth API-то. Не е сложна, но намалява brute-force опити без външни captcha услуги.“

---

### 5. Cloudflare Tunnel
- Постоянен public URL: `diplomaproject.synapse-direct.net`
- Outbound-only tunnel — без отваряне на портове на router
- HTTPS от Cloudflare + custom offline page
- QR code link preview (Open Graph image)

**Какво да кажеш:**  
„Cloudflare Tunnel дава постоянен достъп до Jetson от всяка мрежа, без да зависим от променливо IP. Това е ключово за демонстрация на дипломния проект.“

---

## Footer (optional)
`Stack: Python · FastAPI · SQLite · OpenCV · YOLO · DeepFace · Arduino`

---

## Architecture one-liner (for speaker)
Web UI → FastAPI → {Auth (OAuth/CAPTCHA/2FA) · AI modules · Arduino Bridge} → Hardware

---

## Mermaid diagram (optional second slide)

```mermaid
flowchart LR
    User[User / QR Code] --> CF[Cloudflare Tunnel]
    CF --> API[FastAPI Backend]
    API --> Auth[Auth Layer]
    Auth --> OAuth[Google OAuth]
    Auth --> Cap[CAPTCHA]
    Auth --> SMS[Twilio 2FA]
    API --> AI[AI Modules]
    API --> Bridge[Arduino Bridge]
    Bridge --> Arduino[Arduino Controller]
    Arduino --> Diff[Diffusers]
```
