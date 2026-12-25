# Sonidos del juego: origen y licencia

Los sonidos se montan con `tools/gen_recorded.py` a partir de estas grabaciones (los `fright_*`, aparte: `FRIGHTS_CREDITS.md`; los de la Visita, su sintonía y su zumbido son síntesis propia: `gen_visita_audio.py` y `gen_visita_body.py`). Todas las grabaciones son **CC0 1.0** (dominio público): permiten uso comercial, streaming y monetización, sin obligación de citar.

| Prefijo | Paquete (npm) | Versión | Autores | Licencia declarada |
|---|---|---|---|---|
| `oga`, `rpg`, `hit`, `ui`, `but` | [game-sound-effects](https://www.npmjs.com/package/game-sound-effects) | 0.2.2 | Kenney (kenney.nl) y autores de OpenGameArt | CC0 1.0 para los sonidos (README y LICENSE del paquete) |
| `kit` | [sfx-brain-kit](https://www.npmjs.com/package/sfx-brain-kit) | 1.0.1 | SFX Kit, de Wyzowl | CC0-1.0 (package.json) |
| `fx`, `bed` | [com.mavrodiev.asset-library](https://www.npmjs.com/package/com.mavrodiev.asset-library) | 1.4.0 | Freesound; autor de cada archivo, abajo | CC0 1.0 por archivo (Third Party Notices.md) |
| `sp` | [supersonic-scsynth-samples](https://www.npmjs.com/package/supersonic-scsynth-samples) | 0.107.0 | Muestras de Sonic Pi, de Freesound (enlaces en su PROVENANCE.md) | CC0 1.0 |
| `vsco1`, `vsco2`, `vcsl` | [@minicut/music-samples-1](https://www.npmjs.com/package/@minicut/music-samples-1) y [-2](https://www.npmjs.com/package/@minicut/music-samples-2) | 1.0.0 | VSCO 2 CE y VCSL, de Versilian Studios / Sam Gossner | CC0 1.0 |

**`voz`: no es una grabación.** Las frases las lee una voz generada con [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) (Supertone; paquetes npm `@3sln/donki-lle-voice-multi`, `-2` y `-3`, 0.1.1). El código es MIT y el modelo, [OpenRAIL-M](https://huggingface.co/Supertone/supertonic-3/blob/main/LICENSE): quien lo hizo no reclama derechos sobre lo generado y no prohíbe el uso comercial, pero **obliga a avisar de que está generado por máquina** (lo dicen los créditos del menú; no quitarlo) y prohíbe, entre otras cosas, suplantar a personas, engañar o acosar.

## Archivos de Freesound (`fx`, `bed`)

<!-- freesound -->
| Archivo | Autor | Original | Licencia |
|---|---|---|---|
| `bed/Bed/Bed-Room-Tone` | Sheyvan | https://freesound.org/people/Sheyvan/sounds/570015/ | CC0 1.0 |
| `bed/Bed/Bed-Room-Tone-Electrical-Buzz` | Resaural | https://freesound.org/people/Resaural/sounds/626096/ | CC0 1.0 |
| `bed/Details/Detail-Neon-Hum` | ftpalad | https://freesound.org/people/ftpalad/sounds/119910/ | CC0 1.0 |
| `bed/Details/Detail-Tube-Buzz` | Nox_Sound | https://freesound.org/people/Nox_Sound/sounds/553075/ | CC0 1.0 |
| `bed/Mid/Mid-Ventilation-Hum` | moai15 | https://freesound.org/people/moai15/sounds/336387/ | CC0 1.0 |
| `fx/Footsteps/Footsteps-Concrete-Corridor` | cris | https://freesound.org/people/cris/sounds/167685/ | CC0 1.0 |
| `fx/Footsteps/Footsteps-Floorboards` | conleec | https://freesound.org/people/conleec/sounds/148466/ | CC0 1.0 |
| `fx/Impacts/Thud-Heavy-Dirt` | leonelmail | https://freesound.org/people/leonelmail/sounds/504626/ | CC0 1.0 |
| `fx/Impacts/Wood-Crack` | utsuru | https://freesound.org/people/utsuru/sounds/183450/ | CC0 1.0 |
| `fx/Interior/Drip-Single` | beskhu | https://freesound.org/people/beskhu/sounds/273870/ | CC0 1.0 |
| `fx/Interior/Light-Tube-Flicker-On` | TemperMode | https://freesound.org/people/TemperMode/sounds/484157/ | CC0 1.0 |
| `fx/Interior/Spark-Zap-Short` | elliott.klein | https://freesound.org/people/elliott.klein/sounds/189630/ | CC0 1.0 |
| `fx/Interior/Switch-Breaker-Heavy` | kyles | https://freesound.org/people/kyles/sounds/451933/ | CC0 1.0 |
| `fx/Interior/Switch-Breaker-Household` | sribubba | https://freesound.org/people/sribubba/sounds/130153/ | CC0 1.0 |
| `fx/Weather/Wind-Gust-Corridor` | joseph.larralde | https://freesound.org/people/joseph.larralde/sounds/352421/ | CC0 1.0 |
<!-- /freesound -->

## Qué lleva cada sonido

<!-- sonidos -->
| Sonido | Grabaciones |
|---|---|
| `ann_chime` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-interference, oga/doorbell-1, oga/steam_whistle-2 |
| `ann_hum` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, fx/Interior/Spark-Zap-Short, oga/steam_whistle-2 |
| `ann_screech` | kit/digital/digital-interference, oga/scream-1, oga/steam_whistle-2 |
| `ann_step` | fx/Footsteps/Footsteps-Concrete-Corridor, hit/footstep_concrete_001 |
| `ann_wake` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, fx/Interior/Switch-Breaker-Heavy, kit/impacts/impact-deep-hard, oga/steam_whistle-1 |
| `battery_insert` | kit/foley/foley-plastic-slide, kit/mechanical/mechanical-latch-light, oga/reload-4, rpg/metalLatch |
| `click` | kit/mechanical/mechanical-switch-light |
| `clock_tick` | oga/clock_tick-3, oga/clock_tick-4 |
| `door_close` | hit/impactWood_heavy_002, oga/whoosh-3, rpg/doorClose_4 |
| `door_creak` | rpg/creak1, rpg/creak2 |
| `door_open` | rpg/creak3, rpg/doorOpen_1 |
| `drip` | fx/Interior/Drip-Single |
| `drip2` | fx/Interior/Drip-Single |
| `drip3` | fx/Interior/Drip-Single |
| `duct` | hit/impactMetal_heavy_000, hit/impactMetal_heavy_001, rpg/metalPot1 |
| `duct2` | hit/impactMetal_heavy_002, hit/impactMetal_heavy_003, hit/impactMetal_heavy_004, rpg/metalPot1 |
| `flash_charge` | oga/electric-1, sp/ambi_glass_rub |
| `flash_fire` | fx/Interior/Spark-Zap-Short, fx/Interior/Switch-Breaker-Heavy, oga/camera-2, oga/electric-1, oga/gunshot-3 |
| `fridge_hum` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, bed/Mid/Mid-Ventilation-Hum |
| `fridge_stop` | bed/Mid/Mid-Ventilation-Hum, hit/impactGlass_light_002, hit/impactTin_medium_000, hit/impactTin_medium_001, hit/impactTin_medium_002, hit/impactTin_medium_003, hit/impactTin_medium_004, oga/dishes-1 |
| `grab` | rpg/bookPlace2, rpg/cloth2 |
| `house_ambience` | bed/Bed/Bed-Room-Tone, oga/ice-2, oga/wind-4, rpg/creak1, rpg/creak2, rpg/creak3 |
| `hum` | bed/Bed/Bed-Room-Tone-Electrical-Buzz |
| `intrusion_buzz` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-interference, kit/digital/digital-static, oga/rain-1 |
| `lamp_creak` | oga/chain-2, rpg/creak3 |
| `lamp_creak2` | oga/chain-2, rpg/creak3 |
| `lamp_hum` | bed/Details/Detail-Neon-Hum, bed/Details/Detail-Tube-Buzz |
| `lamp_tick` | fx/Interior/Light-Tube-Flicker-On, fx/Interior/Spark-Zap-Short |
| `lamp_tick2` | fx/Interior/Light-Tube-Flicker-On, fx/Interior/Spark-Zap-Short |
| `lamp_tick3` | fx/Interior/Light-Tube-Flicker-On, fx/Interior/Spark-Zap-Short |
| `menu_theme` | kit/digital/digital-static, oga/doorbell-1, oga/rain-1, vsco1/Keys/Upright Piano/Player_dyn2_rr1_008, vsco1/Keys/Upright Piano/Player_dyn2_rr1_010, vsco1/Keys/Upright Piano/Player_dyn2_rr1_012, vsco1/Keys/Upright Piano/Player_dyn2_rr1_014, vsco1/Keys/Upright Piano/Player_dyn2_rr1_016, vsco1/Keys/Upright Piano/Player_dyn2_rr1_018, vsco1/Keys/Upright Piano/Player_dyn2_rr1_020, vsco2/Keys/Upright Piano/Player_dyn2_rr1_022, vsco2/Keys/Upright Piano/Player_dyn2_rr1_024, vsco2/Keys/Upright Piano/Player_dyn2_rr1_030, vsco2/Keys/Upright Piano/Player_dyn2_rr1_032, vsco2/Keys/Upright Piano/Player_dyn2_rr1_034, vsco2/Keys/Upright Piano/Player_dyn2_rr1_036, vsco2/Keys/Upright Piano/Player_dyn2_rr1_038, vsco2/Strings/Cello Section/susvib/susvib_A2_v1_1, vsco2/Strings/Cello Section/susvib/susvib_B1_v1_1, vsco2/Strings/Cello Section/susvib/susvib_C1_v1_1, vsco2/Strings/Cello Section/susvib/susvib_C3_v1_1, vsco2/Strings/Cello Section/susvib/susvib_E1_v1_1, vsco2/Strings/Cello Section/susvib/susvib_E3_v1_1, vsco2/Strings/Cello Section/susvib/susvib_G1_v1_1, vsco2/Strings/Cello Section/susvib/susvib_G3_v1_1, vsco2/Strings/Violin Section/susVib/VlnEns_susVib_A3_v1, vsco2/Strings/Violin Section/susVib/VlnEns_susVib_C4_v1, vsco2/Strings/Violin Section/susVib/VlnEns_susVib_E4_v1, vsco2/Strings/Violin Section/susVib/VlnEns_susVib_F#3_v1 |
| `pickup` | kit/mechanical/mechanical-switch-light, oga/plastic-2 |
| `pilot_heart` | oga/heartbeat-1 |
| `pilot_land` | fx/Impacts/Thud-Heavy-Dirt, hit/impactSoft_heavy_001 |
| `pilot_sense` | oga/zombie-2, sp/ambi_dark_woosh |
| `pipe_knock` | hit/impactMetal_heavy_000, hit/impactMetal_heavy_001, hit/impactMetal_heavy_002, oga/clang-1, oga/clang-3 |
| `pipe_knock2` | hit/impactMetal_heavy_000, hit/impactMetal_heavy_001, hit/impactMetal_heavy_002, hit/impactMetal_heavy_003, hit/impactMetal_heavy_004, oga/clang-1, oga/clang-3 |
| `power_down` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, fx/Interior/Switch-Breaker-Heavy, kit/impacts/impact-deep-hard |
| `pr_ad` | kit/mechanical/mechanical-switch-heavy, oga/applause-1 |
| `pr_applause` | kit/mechanical/mechanical-switch-heavy, oga/applause-1 |
| `pr_chase` | kit/digital/digital-interference, kit/digital/digital-static, oga/heartbeat-1, oga/rain-1 |
| `pr_close` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/doorbell-1, oga/rain-1, voz |
| `pr_close_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/doorbell-1, oga/rain-1, voz |
| `pr_crouch` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_crouch_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_end` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_end_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_fail` | kit/digital/digital-interference |
| `pr_find` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_find_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_freeze` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_freeze_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_giggle` | oga/laugh-2 |
| `pr_good` | oga/doorbell-1 |
| `pr_hello` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_hello_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_hide_out` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_hide_out_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_light_off` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_light_off_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_light_on` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_light_on_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_look` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_look_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_pause` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, kit/mechanical/mechanical-latch-heavy, oga/rain-1, oga/reload-4, sp/ambi_glass_rub |
| `pr_quiet` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_quiet_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_raise` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_raise_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_ready` | kit/mechanical/mechanical-switch-heavy, oga/horse-1, oga/steam_whistle-2 |
| `pr_simon` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_simon_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_skip` | kit/digital/digital-static, kit/impacts/impact-deep-hard, kit/mechanical/mechanical-switch-heavy, oga/rain-1, sp/vinyl_scratch |
| `pr_stand` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_stand_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_tag` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `pr_tag_en` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1, voz |
| `prop_ball` | hit/impactSoft_medium_000, hit/impactSoft_medium_001, hit/impactSoft_medium_002, hit/impactSoft_medium_003, hit/impactSoft_medium_004, oga/pop-5 |
| `prop_can` | hit/impactTin_medium_000, hit/impactTin_medium_001, hit/impactTin_medium_002, hit/impactTin_medium_003, hit/impactTin_medium_004, oga/clang-4, rpg/metalPot2 |
| `prop_glass` | hit/impactGlass_light_003, hit/impactGlass_medium_003, oga/dishes-2 |
| `prop_wood` | hit/impactWood_light_000, hit/impactWood_light_002, rpg/bookPlace1 |
| `rec_beep` | kit/mechanical/mechanical-switch-light |
| `relay` | fx/Interior/Switch-Breaker-Household |
| `relay2` | fx/Interior/Switch-Breaker-Household |
| `settle` | rpg/creak1 |
| `settle2` | fx/Impacts/Wood-Crack, hit/impactPlank_medium_003 |
| `settle3` | fx/Impacts/Wood-Crack, hit/impactPlank_medium_003, rpg/creak2 |
| `show_theme` | kit/digital/digital-static, oga/doorbell-1, oga/rain-1, sp/drum_bass_soft, sp/drum_cymbal_closed, sp/drum_snare_soft, vcsl/Woodblock/wood_click_f_rr1, voz, vsco1/Keys/Upright Piano/Player_dyn2_rr1_010, vsco1/Keys/Upright Piano/Player_dyn2_rr1_012, vsco1/Keys/Upright Piano/Player_dyn2_rr1_014, vsco1/Keys/Upright Piano/Player_dyn2_rr1_016, vsco1/Keys/Upright Piano/Player_dyn2_rr1_018, vsco1/Keys/Upright Piano/Player_dyn2_rr1_020, vsco2/Keys/Upright Piano/Player_dyn2_rr1_022, vsco2/Keys/Upright Piano/Player_dyn2_rr1_024, vsco2/Keys/Upright Piano/Player_dyn2_rr1_026, vsco2/Keys/Upright Piano/Player_dyn2_rr1_028, vsco2/Keys/Upright Piano/Player_dyn2_rr1_030, vsco2/Keys/Upright Piano/Player_dyn2_rr1_032, vsco2/Keys/Upright Piano/Player_dyn2_rr1_034, vsco2/Keys/Upright Piano/Player_dyn2_rr1_036, vsco2/Keys/Upright Piano/Player_dyn2_rr1_038, vsco2/Strings/Cello Section/susvib/susvib_A2_v1_1, vsco2/Strings/Cello Section/susvib/susvib_B1_v1_1, vsco2/Strings/Cello Section/susvib/susvib_C3_v1_1, vsco2/Strings/Cello Section/susvib/susvib_D2_v1_1, vsco2/Strings/Cello Section/susvib/susvib_E1_v1_1, vsco2/Strings/Cello Section/susvib/susvib_F2_v1_1, vsco2/Strings/Cello Section/susvib/susvib_G1_v1_1 |
| `static` | kit/digital/digital-static, oga/rain-1 |
| `station_ambience` | bed/Bed/Bed-Room-Tone, bed/Bed/Bed-Room-Tone-Electrical-Buzz, bed/Mid/Mid-Ventilation-Hum, fx/Interior/Switch-Breaker-Household |
| `step` | fx/Footsteps/Footsteps-Floorboards, hit/footstep_wood_001 |
| `step_rug` | hit/footstep_carpet_000, rpg/cloth3 |
| `step_tile` | fx/Footsteps/Footsteps-Concrete-Corridor, hit/footstep_concrete_000 |
| `step_wood2` | fx/Footsteps/Footsteps-Floorboards, rpg/creak3 |
| `tape_pocket` | kit/foley/foley-plastic-touch, oga/plastic-2, rpg/cloth4 |
| `tape_whir` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, sp/loop_3d_printer |
| `tinnitus` | sp/perc_bell |
| `tube_hum` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, bed/Details/Detail-Tube-Buzz |
| `tube_tink` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, hit/impactGlass_light_000, hit/impactGlass_light_001, hit/impactGlass_light_002, hit/impactTin_medium_000 |
| `tube_tink2` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, hit/impactGlass_light_001, hit/impactGlass_light_002, hit/impactTin_medium_000 |
| `tv_tone` | bed/Bed/Bed-Room-Tone-Electrical-Buzz, kit/digital/digital-static, oga/rain-1 |
| `van_horn` | oga/car_horn-1 |
| `wall_scratch` | kit/foley/foley-plastic-slide, kit/foley/foley-wood-slide, oga/sawing-2 |
| `wind_draft` | fx/Weather/Wind-Gust-Corridor, oga/wind-1 |
| `window_rattle` | hit/impactGlass_heavy_000, hit/impactGlass_heavy_001, hit/impactGlass_heavy_002, hit/impactGlass_heavy_003, hit/impactGlass_heavy_004, oga/wind-3, rpg/doorClose_3 |
| `window_shut` | hit/impactGlass_heavy_001, hit/impactWood_heavy_001, oga/sawing-2, rpg/metalLatch |
| `window_slide` | hit/impactWood_medium_001, kit/foley/foley-wood-slide, oga/sawing-2, rpg/doorClose_3 |
<!-- /sonidos -->
