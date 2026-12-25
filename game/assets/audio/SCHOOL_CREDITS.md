# La tercera noche (el colegio, El Castigado, la Cara B): origen y licencia de las grabaciones

Los sonidos de esta tabla se montan con `tools/gen_school_audio.py` a partir de estas grabaciones. Todas son **CC0 1.0** (dominio público): permiten uso comercial, streaming y monetización, sin obligación de citar.

| Paquete (npm) | Versión | Clave en la tabla | Autores | Licencia declarada |
|---|---|---|---|---|
| [game-sound-effects](https://www.npmjs.com/package/game-sound-effects) | 0.2.2 | `oga` (opengameart), `rpg` (rpg-audio), `hit` (impact-sounds) | Kenney (kenney.nl) y autores de OpenGameArt | CC0 1.0 para los sonidos (README y LICENSE del paquete) |
| [sfx-brain-kit](https://www.npmjs.com/package/sfx-brain-kit) | 1.0.1 | `kit` | SFX Kit, de Wyzowl | CC0-1.0 (package.json) |

Los susurros (`b_whispers`, y los sollozos de `cas_turn` y `b_gasp`) no son de nadie: espeak-ng las dice y solo se conserva la forma de la boca, puesta sobre un rugido o un viento grabados.

| Sonido | Grabaciones |
|---|---|
| `cas_shoe` | hit:footstep_concrete_002, oga:chop_food-2, rpg:creak2, rpg:footstep04 |
| `cas_breath` | oga:squish-2, oga:wind-2, oga:zombie-1, oga:zombie-2, oga:zombie-3 |
| `cas_near` | oga:wind-2, oga:zombie-2, oga:zombie-4, rpg:drawKnife2 |
| `cas_near2` | hit:impactWood_light_001, oga:squish-2, oga:wind-2, oga:zombie-1 |
| `cas_scream` | kit:impacts/impact-deep-hard, oga:roar-3, oga:scream-1, oga:steam_whistle-2 |
| `cas_relay` | oga:roar-1, oga:scream-1 |
| `cas_grab` | kit:cinematic-hits/cinematic-slam-massive, oga:roar-5, oga:scream-1, oga:splash-3 |
| `cas_step` | hit:footstep_concrete_000, hit:impactPlate_heavy_002, kit:impacts/impact-deep-firm, oga:ground_slam-3 |
| `cas_chase` | kit:booms-and-bass/bass-rumble-long, oga:roar-2, oga:zombie-1, oga:zombie-2, oga:zombie-3, oga:zombie-4, oga:zombie-5 |
| `cas_pound` | hit:impactPlate_heavy_001, hit:impactWood_heavy_002, oga:ground_slam-1 |
| `cas_burst` | kit:cinematic-hits/cinematic-slam-big, oga:car_crash-2, oga:clang-2, oga:wood_chop-4 |
| `cas_turn` | hit:impactSoft_heavy_001, oga:sawing-2, oga:zombie-4, rpg:creak1 |
| `school_ambience` | hit:impactMetal_light_001, hit:impactWood_light_002, oga:clock_tick-1, oga:rain-2, oga:wind-3, rpg:creak3 |
| `b_ambience` | kit:booms-and-bass/bass-rumble-long, kit:everyday-props/props-drip, oga:crowd-1, oga:water_flow-1 |
| `b_whispers` | oga:wind-1 |
| `b_swell` | kit:booms-and-bass/boom-drop-medium, oga:bubbles-3, oga:ocean_wave-2, oga:splash-2 |
| `b_crack` | hit:impactMining_003, oga:ground_slam-2, oga:ice-2, oga:splash-5 |
| `b_seen` | hit:impactWood_heavy_000, kit:impacts/impact-deep-hard, oga:slap-1 |
| `b_bubbles` | oga:bubbles-1, oga:swim-1 |
| `b_gasp` | oga:splash-1, oga:wind-2 |
| `b_drown` | kit:booms-and-bass/bass-sub-drop-long, oga:bubbles-2, oga:bubbles-4, oga:bubbles-5, oga:zombie-5 |
| `b_back` | hit:impactPlate_heavy_003, kit:reverse-whooshes/reverse-whoosh-long-soft, rpg:doorClose_3 |
