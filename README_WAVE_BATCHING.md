# Warehouse Control Tower — حزمة تطبيق الـ Wave Batching

هذه الحزمة **طبقة فوق مشروعك الأصلي** `picking-route-main` (المبني على مشروع Samir Saci). انسخ محتوياتها داخل مجلد مشروعك واقبل استبدال `app.py` و`Dockerfile` و`docker-compose.yml` و`.streamlit/config.toml`.

## ما بداخلها
| المسار | الوظيفة |
|---|---|
| `app.py` | واجهة Streamlit: 10 صفحات (Dashboard، Wave planner، Wave size، Batching methods، Warehouse map، Slotting، Labour planning، Business KPIs، Network، Export) |
| `features.py` `kpi.py` `batching.py` | المنطق (بلا Streamlit): المسارات، slotting، العمالة، KPI، فحص البيانات، مخطط الـ waves |
| `generate_dz_dataset.py` | مولّد بيانات اصطناعية: غذائية جزائرية وBrandt سطيف |
| `static/in/*.csv` | 6 ملفات بيانات اصطناعية جاهزة |
| `api/` | طبقة FastAPI (10 ملفات): رفع dataset إلى PostgreSQL، KPI، المحاكاة، المخطط، slotting، العمالة، تصدير Excel |
| `tests/` | 38 اختبار منطق + اختبارات HTTP للـ API |
| `Dockerfile` `docker-compose*.yml` `.env.example` | التشغيل بـ Docker (Streamlit، وخدمتا API وPostgreSQL اختياريتان) |
| `.github/workflows/ci.yml` | فحص آلي على GitHub: اختبارات (إلزامية)، lint وفحص تبعيات (استشارية) |
| `control-tower-web/index.html` | صفحة ويب ثابتة (EN/FR/AR) بمخطط أرضي تفاعلي، قابلة للنشر على Vercel |
| `docs/` | صور التصميم ورزمة ذاكرة Claude Code |

## ما ليس بداخلها (يبقى في مشروعك)
`utils/` و`pyproject.toml` و`uv.lock` و`LICENSE` و`README.md` وملف `static/in/df_lines.csv` الأصلي. **صفحتا Wave size وBatching methods تعتمدان على `utils/` الأصلية.**

## التثبيت (من جذر مشروعك، في PowerShell)
```powershell
uv add openpyxl sqlalchemy psycopg2-binary fastapi "uvicorn[standard]" python-multipart
uv add --dev httpx pytest
uv run pytest -q                              # الاختبارات
uv run python -m streamlit run app.py         # التطبيق
```
أضف محتوى `GITIGNORE_ADD.txt` إلى `.gitignore`.

## طبقة الـ API (اختيارية)
```powershell
copy .env.example .env        # ثم عدّل POSTGRES_PASSWORD وAPI_KEYS
docker compose -f docker-compose.yml -f docker-compose.api.yml up --build
curl.exe -H "X-API-Key: <مفتاحك>" http://127.0.0.1:8000/v1/datasets
```
`ENABLE_DOCS=1` في `.env` يفتح `http://127.0.0.1:8000/docs`. قاعدة البيانات غير منشورة خارج Docker، والـ API متاحة من جهازك فقط.

## حالة التحقق (بصدق)
- **اختُبر:** منطق الـ API (المفتاح، الإعدادات، تحويل JSON، تحويل الجداول، الخدمات) ومنطق الـ batching والمسارات: 38 اختبارًا ناجحًا بمشغّل بديل لـ pytest. وشُغّلت الصفحات العشر بنسخة مبسّطة من Streamlit.
- **لم يُختبر في تشغيل حقيقي:** Streamlit نفسه، وFastAPI، وPostgreSQL، وDocker، وGitHub Actions. اختبارات `test_api_endpoints.py` كُتبت ولم تُشغَّل.
- **افتراضات:** البيانات اصطناعية؛ تصميم منطقة سطيف والأجور والسرعة افتراضات. المسارات بخوارزمية أقرب جار وليست حلًا أمثل.
- **لا تنشر للعامة** قبل تسجيل دخول (مزوّد OIDC) وHTTPS. التطبيق الحالي بلا مصادقة.
