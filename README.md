# Re-Card — Backend API

**Re-Card**, Aralıklı Tekrar (**SRS — Spaced Repetition System**) tabanlı, İngilizce kelime öğrenmeye yönelik geliştirilmiş tam yığın (full-stack) bir **Progressive Web App (PWA)** uygulamasıdır. Bu depo, uygulamanın **FastAPI** tabanlı backend servisini içerir.

- 🌐 **Uygulama:** [re-card.app](https://re-card.app)
- 🔌 **API:** `https://api.re-card.app/api/v2`

---

## 🛠️ Teknoloji Yığını

| Alan | Teknoloji |
| --- | --- |
| Dil / Framework | **Python 3.11**, **FastAPI** |
| ORM / Doğrulama | **SQLAlchemy ORM**, **Pydantic** |
| Veritabanı | **PostgreSQL** (canlıda **Supabase** — Session Pooler) |
| Kimlik Doğrulama | **JWT** (`python-jose`), **Bcrypt** (`passlib`) |
| Dış API'ler | **Pexels API** (görsel arama), **Resend Batch API** (e-posta) — asenkron `httpx` |
| Test | **pytest** + in-memory **SQLite** |
| Dağıtım | **Docker**, **GitHub Actions**, **Docker Hub**, **Azure App Service**, **Cloudflare** |

---

## 🏛️ Mimari ve Proje Yapısı

Proje, sürdürülebilirlik ve test edilebilirlik için katmanlı bir mimariyle tasarlanmıştır:

```text
backend/
├── .github/workflows/
│   ├── deploy.yml            # CI/CD: Docker build → Docker Hub → Azure App Service
│   └── daily-reminders.yml   # Günlük hatırlatıcı e-postalarını tetikleyen zamanlanmış iş
├── routers/      # HTTP endpoint'leri (auth, flashcards, review, users, notifications)
├── services/     # İş mantığı (SM-2 algoritması, Pexels istemcisi, e-posta servisi)
├── crud/         # SQLAlchemy veri erişim katmanı (user, flashcard, progress)
├── models/       # ORM modelleri (User, Flashcard, Progress)
├── schemas/      # Pydantic istek/yanıt şemaları ve ortak validator'lar
├── tests/        # pytest birim ve entegrasyon testleri
├── config.py     # Ortam değişkenleri yönetimi
├── database.py   # Veritabanı bağlantısı ve session yönetimi
├── main.py       # FastAPI uygulaması, CORS ve router kayıtları
└── Dockerfile
```

| Katman | Sorumluluk |
| --- | --- |
| **Routers** | İstekleri karşılar, Pydantic ile doğrular, servis/CRUD katmanına iletir. |
| **Services** | SM-2 tekrar algoritması, Pexels görsel arama ve Resend e-posta gönderimi. |
| **CRUD** | Veritabanı sorguları; `pg_trgm` / `unaccent` destekli akıllı arama. |
| **Models** | Veritabanı tablolarının ORM karşılıkları. |
| **Schemas** | Veri tip denetimi ve serileştirme. |

---

## 🚀 Temel Özellikler

### 👤 Kullanıcı Yönetimi ve Profil
- Kayıt sırasında **opsiyonel e-posta** alma, JWT tabanlı giriş.
- Profilde **çalışılan / öğrenilmiş / toplam kart** istatistikleri.
- Günlük hatırlatıcı e-posta adresinin güncellenmesi.

### 📚 Kütüphane, Pexels ve Akıllı Arama
- Kart ekleme, düzenleme, silme ve **herkese açık kartları keşfetme** (sayfalı yanıtlar).
- **Pexels API** entegrasyonu ile kelimeler için otomatik görsel arama ve sonraki görsellere geçiş.
- PostgreSQL **`pg_trgm`** ve **`unaccent`** eklentileri sayesinde hem İngilizce kelimede hem Türkçe çeviride **yazım hatası ve aksan toleranslı arama**.

### 🧠 Akıllı Tekrar (SRS)
- Özelleştirilmiş **SM-2 algoritması** ile kartların tekrar aralıkları hesaplanır.
- **Günü geçmiş kartlara öncelik** verilir; kart bazlı ilerleme verisi sunulur.

### 📧 Günlük E-posta Hatırlatıcıları
- Tekrar zamanı gelmiş veya hiç çalışılmamış kartı olan kullanıcılara **Resend Batch API** üzerinden toplu hatırlatma e-postası gönderilir.
- Endpoint `X-API-Key` / Bearer ile korunur ve `dry_run` modunu destekler.
- Tetikleme her gün **19:15 UTC (22:15 TSİ)**'de `daily-reminders.yml` GitHub Actions iş akışı / `cron-job.org` ile yapılır.

---

## 🔌 API Endpoint'leri

Tüm endpoint'ler `/api/v2` öneki altındadır. Etkileşimli dokümantasyon için FastAPI'nin **Swagger UI** (`/docs`) ve **ReDoc** (`/redoc`) arayüzleri kullanılabilir.

| Metot | Endpoint | Açıklama |
| --- | --- | --- |
| `POST` | `/auth/register` | Yeni kullanıcı kaydı |
| `POST` | `/auth/login` | Giriş ve JWT token alma |
| `GET` | `/users/me/stats` | Profil istatistikleri |
| `PATCH` | `/users/me/email` | Hatırlatıcı e-posta adresini güncelleme |
| `GET` | `/cards` | Kullanıcının kartları (arama + sayfalama) |
| `GET` | `/cards/public` | Herkese açık kartlar |
| `POST` | `/cards` | Kart oluşturma |
| `PATCH` | `/cards/{card_id}` | Kart güncelleme |
| `DELETE` | `/cards/{card_id}` | Kart silme |
| `GET` | `/cards/images/search` | Pexels üzerinden görsel arama |
| `GET` | `/reviews/due` | Bugün çalışılması gereken kartlar |
| `GET` | `/reviews/due-progress` | Bugünkü kartların ilerleme verisi |
| `GET` | `/reviews/library` | Tüm kartların ilerleme verisi |
| `GET` | `/reviews/progress/{card_id}` | Tek bir kartın ilerleme verisi |
| `PUT` | `/reviews` | Tekrar sonucunu gönderme (SM-2 güncellemesi) |
| `POST` | `/notifications/daily-reminders` | Günlük hatırlatıcı e-postalarını gönderme (API Key korumalı) |

---

## ☁️ Altyapı ve Dağıtım

Başlangıçta DigitalOcean Droplet ve Azure Sanal Makine üzerinde çalışan altyapı, maliyetleri sıfırlamak amacıyla yönetilen **PaaS / Serverless** mimariye taşınmıştır.

```mermaid
flowchart LR
    Dev["git push (main)"] --> GA["GitHub Actions (deploy.yml)"]
    GA --> DH["Docker Hub"]
    DH --> AZ["Azure App Service (Free F1)"]
    User["İstemci"] --> CF["Cloudflare (WAF + Worker)"]
    CF -->|api.re-card.app| AZ
    AZ --> DB[("Supabase PostgreSQL")]
    AZ --> PX["Pexels API"]
    AZ --> RS["Resend API"]
```

- **CI/CD:** `main` branch'ine gönderilen her commit'te **GitHub Actions** (`deploy.yml`) Docker imajını oluşturur, **Docker Hub**'a yükler ve **Azure App Service (Free F1)** üzerindeki uygulamayı otomatik günceller.
- **Veritabanı:** Canlı ortamda **Supabase** PostgreSQL (Session Pooler) kullanılır.
- **Cloudflare Katmanı:**
  - Azure F1 planındaki özel domain kısıtlamasını aşmak için `api.re-card.app` trafiğini Azure'a yönlendiren bir **Cloudflare Worker** kullanılır.
  - **Full (strict)** SSL ile uçtan uca şifreleme sağlanır.
  - **WAF Rate Limiting** ile bot ve DDoS koruması yapılır.

### Ortam Değişkenleri

| Değişken | Açıklama |
| --- | --- |
| `DATABASE_URL` | PostgreSQL bağlantı adresi |
| `SECRET_KEY` | JWT imzalama anahtarı |
| `ALGORITHM` | JWT algoritması (ör. `HS256`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token geçerlilik süresi |
| `PEXELS_API_KEY` | Pexels API anahtarı |
| `CRON_API_KEY` | Hatırlatıcı endpoint'ini koruyan anahtar |
| `RESEND_API_KEY` | Resend API anahtarı |
| `RESEND_FROM_EMAIL` | Gönderici e-posta adresi |

---

## 🧪 Test Altyapısı

`tests/` klasörü altında, izole **in-memory SQLite** veritabanıyla çalışan **86 adet `pytest` birim ve entegrasyon testi** bulunur. Testler şunları doğrular:

- Pydantic şemaları ve validator'lar
- SM-2 algoritması
- Pexels istemcisi
- E-posta servisi
- CRUD sorguları
- Tüm API router'ları (auth, users, cards, reviews, notifications)
