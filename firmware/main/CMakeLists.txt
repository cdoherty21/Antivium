idf_component_register(
    SRCS "app_main.c" "board.c" "storage.c"
         "../core/farm.c" "../core/appliance.c" "../core/render.c" "../core/save.c" "../core/device.c"
    INCLUDE_DIRS "." "../core"
    REQUIRES esp_lcd esp_driver_gpio esp_driver_ledc nvs_flash esp_partition esp_timer esp_hw_support)
# The renderer is written for the single-precision FPU; the simulation stays in double so it matches
# the web app bit for bit (save files and behaviour are identical on both).
set_source_files_properties(../core/render.c PROPERTIES COMPILE_OPTIONS "-fsingle-precision-constant")
