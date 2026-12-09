idf_component_register(SRCS "main.c" "llama2.c" "led.c"
                       PRIV_REQUIRES esp_driver_rmt esp_driver_uart esp_partition esp_timer esp_psram json
                       INCLUDE_DIRS ".")
