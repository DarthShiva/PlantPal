#include <WiFi.h>
#include <HTTPClient.h>
#include <DHT.h>
const char* WIFI_SSID = "YOUR_WIFI_NAME";
const char* WIFI_PASSWORD = "YOUR_WIFI_PASSWORD";
const char* API_URL = "http://YOUR_LAPTOP_IP:8001/api/v1/telemetry";
#define SOIL_PIN 4
#define DHT_PIN 5
#define DHT_TYPE DHT11
const int DRY_RAW = 3000; // EXAMPLE only: calibrate your sensor
const int WET_RAW = 1400; // EXAMPLE only: calibrate your sensor
DHT dht(DHT_PIN,DHT_TYPE); unsigned long lastSend=0;
float moisturePct(int raw){float p=(float)(DRY_RAW-raw)*100.0f/(DRY_RAW-WET_RAW);return constrain(p,0,100);}
void setup(){Serial.begin(115200);delay(1000);analogReadResolution(12);dht.begin();WiFi.mode(WIFI_STA);WiFi.begin(WIFI_SSID,WIFI_PASSWORD);Serial.print("Wi-Fi");unsigned long start=millis();while(WiFi.status()!=WL_CONNECTED&&millis()-start<20000){delay(500);Serial.print(".");}Serial.println();if(WiFi.status()==WL_CONNECTED){Serial.print("ESP32 IP: ");Serial.println(WiFi.localIP());}}
void loop(){if(millis()-lastSend<5000){delay(20);return;}lastSend=millis();if(WiFi.status()!=WL_CONNECTED){WiFi.reconnect();Serial.println("Wi-Fi disconnected");return;}int raw=analogRead(SOIL_PIN);float moist=moisturePct(raw),t=dht.readTemperature(),h=dht.readHumidity();bool ok=!isnan(t)&&!isnan(h);Serial.printf("soil_raw=%d moisture_est=%.1f%% ",raw,moist);if(ok)Serial.printf("temp=%.1fC humidity=%.1f%%\n",t,h);else Serial.println("DHT11 read failed");String body="{\"device_id\":\"plantpal-esp32\",\"soil_raw\":"+String(raw)+",\"soil_moisture_pct\":"+String(moist,1)+",\"sensor_ok\":"+(ok?String("true"):String("false"))+",\"temperature_c\":"+(ok?String(t,1):String("null"))+",\"humidity_pct\":"+(ok?String(h,1):String("null"))+"}";HTTPClient http;http.setTimeout(2500);http.begin(API_URL);http.addHeader("Content-Type","application/json");int code=http.POST(body);Serial.printf("POST status=%d\n",code);if(code>0)Serial.println(http.getString());http.end();}
