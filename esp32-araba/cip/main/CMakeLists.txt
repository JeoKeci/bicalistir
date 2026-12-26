idf_component_register(SRCS "main.c" "web.c" "kayit.c" "kart.c" "hat.c" "goz.c" "duyular.c" "hareket.c" "kalip.c" "beyin.c" "anla.c" "llama2.c"
                       PRIV_REQUIRES esp_driver_ledc esp_driver_uart esp_driver_i2c esp_driver_rmt esp_driver_gpio esp_adc esp_timer
                                     esp_psram esp_wifi esp_netif esp_event esp_http_server nvs_flash
                       INCLUDE_DIRS "."
                       EMBED_FILES "sayfa.html" "arabakomut.bin" "arabakomut_tok.bin")
