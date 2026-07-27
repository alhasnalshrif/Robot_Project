import serial
import time
import logging


logger = logging.getLogger('volt.robot_transport')


class BluetoothRobot:
    """
    مدير الاتصال بالروبوت/ESP32.

    - لو port != None: نفتح اتصال سيريال حقيقي (السلوك الأصلي على ويندوز COM4).
    - لو port == None: ندخل وضع المحاكاة (Simulation) علشان نشغل التطبيق
      على ماك/لينكس أو من غير ما الـ ESP32 يكون متوصّل. في الوضع ده
      send()/read() بيمشوا سيناريو الملاحة بالكامل (وصول + رجوع) من غير هاردوير.
    """

    def __init__(self, port='COM4', baudrate=115200):
        self.port = port
        self.baudrate = baudrate
        self.connection = None
        self.last_retry_time = 0
        self.last_ping_time = 0  # مؤقت لفحص حالة الاتصال الحقيقية

        # وضع المحاكاة بيشتغل لو مفيش بورت محدد (ماك/لينكس أو من غير هاردوير)
        self.simulate = (port is None)
        # رسائل محاكاة مجدولة: قائمة من (وقت_التسليم_تقريبي, القيمة)
        self._sim_pending = []

        if self.simulate:
            # في وضع المحاكاة مفيش حاجة تعمل auto-connect حقيقي
            logger.info("Simulation mode enabled — no real ESP32 required.")
        else:
            self.connect()

    # ------------------------------------------------------------
    # الاتصال
    # ------------------------------------------------------------
    def connect(self):
        if self.simulate:
            logger.info("Connected to simulated ESP32 link.")
            self.last_ping_time = time.time()
            return True

        current_time = time.time()
        if current_time - self.last_retry_time < 3:
            return False

        self.last_retry_time = current_time

        try:
            if self.connection:
                try:
                    self.connection.close()
                except (serial.SerialException, OSError):
                    logger.warning("Could not close previous serial connection cleanly.")

            logger.info("Attempting to connect to %s", self.port)
            # إضافة write_timeout للتأكد من قنص الأخطاء فوراً عند فصل الباور
            self.connection = serial.Serial(self.port, self.baudrate, timeout=1, write_timeout=1)
            time.sleep(1.5)
            logger.info("Connected successfully to %s", self.port)
            self.last_ping_time = time.time()
            return True
        except (serial.SerialException, OSError, ValueError) as error:
            logger.warning("Connection to %s failed: %s", self.port, error)
            self.connection = None
            return False

    # ------------------------------------------------------------
    # الإرسال
    # ------------------------------------------------------------
    def send(self, data):
        if self.simulate:
            self._sim_send(data)
            return

        try:
            if not self.connection or not self.connection.is_open:
                self.connect()

            if self.connection and self.connection.is_open:
                self.connection.write(str(data).encode())
                logger.info("Serial sent command %s", data)
        except (serial.SerialException, OSError):
            logger.exception("Serial send failed; connection dropped.")
            self.connection = None

    def _sim_send(self, data):
        """ترجم أوامر الملاحة لرسائل محاكاة قابلة للقراءة لاحقاً."""
        data_str = str(data)
        logger.info("Simulation sent command %s", data_str)
        # 1 = ابدأ الملاحة → الروبوت هيوصل ويبعت "2" بعد ثانيتين تقريباً
        # 3 = ارجع للقاعدة → الروبوت هيوصل ويبعت "0" بعد ثانيتين تقريباً
        if data_str == "1":
            self._sim_pending.append((time.time() + 2.0, "2"))
        elif data_str == "3":
            self._sim_pending.append((time.time() + 2.0, "0"))

    # ------------------------------------------------------------
    # الاستقبال
    # ------------------------------------------------------------
    def read(self):
        if self.simulate:
            return self._sim_read()

        try:
            if self.connection and self.connection.is_open:
                if self.connection.in_waiting > 0:
                    data = self.connection.readline().decode('utf-8', errors='ignore').strip()
                    if data:
                        logger.info("Serial received %s", data)
                    return data

                # 🔍 حل مشكلة الـ Ghost Connection:
                # لو مفيش بيانات وصلت، بنعمل اختبار إرسال نبضة (Ping) كل 3 ثواني
                # لو الـ ESP32 فصلت باور، الإرسال ده هيجبر النظام يكتشف الانقطاع فوراً ويضرب Error
                current_time = time.time()
                if current_time - self.last_ping_time > 3:
                    self.last_ping_time = current_time
                    self.connection.write(b'\n')  # إرسال سطر فارغ كاختبار نبض
            else:
                self.connect()
        except (serial.SerialException, OSError):
            logger.exception("Hardware disconnected during serial read.")
            self.connection = None
        return None

    def _sim_read(self):
        """يرجع أي رسالة محاكاة مجدولة وأوانها قد جاء، وإلا None."""
        now = time.time()
        remaining = []
        result = None
        for due_at, value in self._sim_pending:
            if result is None and now >= due_at:
                result = value
                logger.info("Simulation received %s", value)
            else:
                remaining.append((due_at, value))
        self._sim_pending = remaining
        return result

    # ------------------------------------------------------------
    def close(self):
        if self.simulate:
            logger.info("Simulation connection closed.")
            return
        if self.connection:
            try:
                self.connection.close()
            except (serial.SerialException, OSError):
                logger.warning("Could not close serial connection cleanly.")
            logger.info("Connection closed.")
