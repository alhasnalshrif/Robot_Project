#include "BluetoothSerial.h"

// إنشاء كائن البلوتوث
BluetoothSerial SerialBT;

void setup() {
  // بدء الاتصال التسلسلي للمراقبة على الكمبيوتر
  Serial.begin(115200);
  
  // بدء تشغيل البلوتوث باسم "ESP32_Robot"
  // يمكنك تغيير الاسم كما تحب
  SerialBT.begin("Robot_ESP32"); 
  
  Serial.println("The device started, now you can pair it with bluetooth!");
}

void loop() {
  // التحقق مما إذا كانت هناك بيانات قادمة من البلوتوث
  if (SerialBT.available() > 0) {
    char command = SerialBT.read();
    
    Serial.print("Received: ");
    Serial.println(command);

    if (command == '1') {
      Serial.println("Moving to location...");
      // moveRobot(); // ضع كود الحركة الخاص بك هنا
      delay(10000);
      SerialBT.println("2"); // إرسال التأكيد
    } 
    else if (command == '3') {
      Serial.println("Going home...");
      // goHome(); // ضع كود العودة للقاعدة هنا
      delay(2000);
      SerialBT.println("0"); // إرسال التأكيد
    }
  }
}