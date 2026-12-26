/* I2C hattı, ESP-IDF tarafı. Hat 100 kHz: PCF8574'ün veri sayfası en çok 100 kHz diyor, öbürleri de bunda çalışır. */
#include "hat.h"
#include <stdio.h>
#include "driver/i2c_master.h"
#include "esp_log.h"
#include "esp_rom_sys.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "soc/i2c_struct.h"

#define HIZ_HZ 100000
#define SURE_MS 10   /* en uzun okuma (14 bayt) ~1,6 ms */

static i2c_master_bus_handle_t veriyolu;

/* Cevap gelmeyen (NACK) bir işlemden sonra sürücü, hattın "durdum" kesmesi gelmeden çıkıyor (IDF 5.5.6, i2c_master_probe); bekleyen
 * kesme sıradaki işlemi "bitti" gösteriyor: 25 Aralık'ta tarama her dört adreste bir olmayan parça buldu. İşaret burada silinir. */
static bool sonuc(esp_err_t e)
{
    if (e == ESP_OK) return true;
    esp_rom_delay_us(60);
    I2C0.int_clr.val = 0xFFFFFFFF;
    return false;
}

bool hat_kur(int sda, int scl)
{
    i2c_master_bus_config_t bc = {.i2c_port = I2C_NUM_0, .sda_io_num = sda, .scl_io_num = scl, .clk_source = I2C_CLK_SRC_DEFAULT,
                                  .glitch_ignore_cnt = 7, .flags.enable_internal_pullup = true};
    esp_err_t e = i2c_new_master_bus(&bc, &veriyolu);
    if (e != ESP_OK) printf("I2C kurulamadı: %s\n", esp_err_to_name(e));
    esp_log_level_set("i2c.master", ESP_LOG_NONE);   /* hatalar burada sayılıyor (duyu_bilgi.hat_hatasi) */
    return e == ESP_OK;
}

bool hat_yokla(uint8_t adres) { return veriyolu && sonuc(i2c_master_probe(veriyolu, adres, 20)); }

hat_cihaz_t hat_ekle(uint8_t adres)
{
    i2c_device_config_t dc = {.dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = adres, .scl_speed_hz = HIZ_HZ};
    i2c_master_dev_handle_t c = NULL;
    if (!veriyolu || i2c_master_bus_add_device(veriyolu, &dc, &c) != ESP_OK) return NULL;
    return c;
}

void hat_cikar(hat_cihaz_t c) { if (c) i2c_master_bus_rm_device((i2c_master_dev_handle_t)c); }
bool hat_yaz(hat_cihaz_t c, const uint8_t *b, size_t n) { return c && sonuc(i2c_master_transmit(c, b, n, SURE_MS)); }
bool hat_oku(hat_cihaz_t c, uint8_t yazmac, uint8_t *b, size_t n) { return c && sonuc(i2c_master_transmit_receive(c, &yazmac, 1, b, n, SURE_MS)); }
bool hat_al(hat_cihaz_t c, uint8_t *b, size_t n) { return c && sonuc(i2c_master_receive(c, b, n, SURE_MS)); }
void hat_kurtar(void) { if (veriyolu) i2c_master_bus_reset(veriyolu); }
int64_t hat_us(void) { return esp_timer_get_time(); }
void hat_bekle(int ms) { vTaskDelay(pdMS_TO_TICKS(ms) ? pdMS_TO_TICKS(ms) : 1); }
