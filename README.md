# VOLT — روبوت تعليمي محلي

VOLT تطبيق Flask محلي للتحكم في روبوت تعليمي عبر ESP32، مع محادثة صوتية عربية/إنجليزية وبوابة قسم أكاديمية. يعمل على Flask وSQLite وThreads وESP32، ويستخدم Piper للنطق المحلي.

## التشغيل السريع

```bash
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

افتح `http://localhost:8080`.

للاستيراد المباشر للحزمة في أدوات أو سكربتات خارجية، ثبّت المشروع مرة واحدة بوضع التطوير:

```bash
pip install -e .
```

## وضع المحاكاة والـESP32

- عند عدم ضبط `ROBOT_PORT` يعمل التطبيق تلقائياً في وضع المحاكاة على macOS/Linux؛ يرد الروبوت بإشارات الوصول والعودة بعد ثانيتين تقريباً.
- لتشغيل ESP32 حقيقي أنشئ `.env` من `.env.example` واضبط المنفذ، مثلاً `ROBOT_PORT=COM4` على Windows أو منفذ الجهاز المناسب على Linux/macOS.
- البروتوكول الحالي ثابت: `1` بدء الحركة، `2` الوصول، `3` العودة، `0` الوصول للقاعدة.
- حالة الروبوت متاحة من `GET /api/robot/status`؛ يبقى `GET /api/connection-status` متوافقًا مع الواجهة القديمة.

## النطق المحلي — Piper

المشروع مضبوط لنماذج Piper التالية:

```text
assets/models/ar_JO-kareem-medium.onnx
assets/models/en_US-lessac-medium.onnx
```

لتنزيلهما عند إعداد نسخة جديدة:

```bash
python -m piper.download_voices ar_JO-kareem-medium en_US-lessac-medium --download-dir assets/models
```

يمكن تغيير المسارات من `.env`:

```dotenv
PIPER_AR_MODEL=assets/models/ar_JO-kareem-medium.onnx
PIPER_EN_MODEL=assets/models/en_US-lessac-medium.onnx
```

إذا لم يجد التطبيق نموذج Piper صالحاً، يستخدم `pyttsx3` كبديل محلي للطوارئ.

## قواعد البيانات

- `data/robot_config.db`: المواقع، سرعة الصوت، أوامر المحادثة، سجل الرحلات، وسجل المحادثات.
- `data/portal.db`: المستخدمون والإعلانات والمواد والمقررات والدرجات.

يمكن مسح ذاكرة المحادثة للجلسة الحالية محلياً عبر `DELETE /api/chat-history`. لا يؤثر ذلك في بيانات البوابة أو سجلات الرحلات.

## التحقق

```bash
.venv/bin/python -m pytest -q
```

راجع [دليل التشغيل والتشخيص](docs/RUNBOOK_AR.md) قبل ربط ESP32 أو العرض الميداني.

لملخص ما تم تنفيذه وأدلة التحقق، راجع [حالة التنفيذ](docs/IMPLEMENTATION_STATUS_AR.md).

## ملاحظات محلية

لوحة تحكم الروبوت مقصودة للتشغيل المباشر محلياً، ولا تفرض طبقة حماية إضافية على مسارات الروبوت. لا تشغّلها على شبكة عامة أو على الإنترنت بهذه الإعدادات.
