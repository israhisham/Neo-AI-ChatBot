#include <Adafruit_SSD1306.h>
#include <FluxGarage_RoboEyes.h>

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1

Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);
RoboEyes<Adafruit_SSD1306> roboEyes(display);

void setup() {
 void setup() {
  Serial.begin(9600);
  Serial.setTimeout(20); 
  delay(500);

  if (!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println(F("OLED failed"));
    for (;;);
  }

  roboEyes.begin(SCREEN_WIDTH, SCREEN_HEIGHT, 100);
  roboEyes.setWidth(40, 40);
  roboEyes.setHeight(40, 40);
  roboEyes.open();
  roboEyes.setAutoblinker(ON, 7, 3);
  roboEyes.setIdleMode(ON, 4, 2);
  roboEyes.setMood(DEFAULT);
}

void loop() {
  roboEyes.update();

  if (Serial.available() > 0) {
    String input = Serial.readStringUntil('\n');
    input.trim();
    input.toLowerCase();

    if (input == "wakeword") {
      roboEyes.open();
      roboEyes.setAutoblinker(ON, 7, 3);
      roboEyes.setIdleMode(ON, 4, 2);
      roboEyes.setMood(DEFAULT);
      roboEyes.anim_confused();
    }
    else if (input == "stopthink") {
      roboEyes.setPosition(DEFAULT);
      roboEyes.setAutoblinker(ON, 7, 3);
      roboEyes.setIdleMode(ON, 4, 2);
      roboEyes.setMood(DEFAULT);
    }
    else if (input == "sad") {
      roboEyes.setPosition(DEFAULT);
      roboEyes.setAutoblinker(ON, 7, 3);
      roboEyes.setIdleMode(ON, 4, 2);
      roboEyes.setMood(TIRED);
    }
    else if (input == "angry") {
      roboEyes.setPosition(DEFAULT);
      roboEyes.setAutoblinker(ON, 7, 3);
      roboEyes.setIdleMode(ON, 4, 2);
      roboEyes.setMood(ANGRY);
    }
    else if (input == "happy") {
      roboEyes.setPosition(DEFAULT);
      roboEyes.setAutoblinker(ON, 7, 3);
      roboEyes.setIdleMode(ON, 4, 2);
      roboEyes.setMood(HAPPY);
    }
    else if (input == "idle") {
      roboEyes.setAutoblinker(ON, 7, 3);
      roboEyes.setIdleMode(ON, 4, 3);
      roboEyes.setMood(DEFAULT);
    }
    else if (input == "confused") {
      roboEyes.setPosition(DEFAULT);
      roboEyes.setAutoblinker(ON, 7, 3);
      roboEyes.setIdleMode(ON, 4, 2);
      roboEyes.setMood(TIRED);
      roboEyes.anim_confused();
    }
    else if (input == "laugh") {
      roboEyes.setPosition(DEFAULT);
      roboEyes.setAutoblinker(ON, 7, 3);
      roboEyes.setIdleMode(ON, 4, 2);
      roboEyes.setMood(HAPPY);
      roboEyes.anim_laugh();
    }
    else if (input == "wave" || input == "point" || input == "nod") {
      roboEyes.setPosition(DEFAULT);
      roboEyes.setAutoblinker(ON, 7, 3);
      roboEyes.setIdleMode(ON, 4, 2);
      roboEyes.setMood(HAPPY);
    }
    else if (input == "shrug") {
      roboEyes.setPosition(DEFAULT);
      roboEyes.setAutoblinker(ON, 7, 3);
      roboEyes.setIdleMode(ON, 4, 2);
      roboEyes.setMood(TIRED);
      roboEyes.anim_confused();
    }
  }
}