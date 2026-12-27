# GTA VI — Ukrainian Localization (LarpMoreBetter / VODKA)

> **English** | [Українська ↓](#українська)

Unofficial Ukrainian localization mod for **Grand Theft Auto VI** (Xbox Series 1.0.2.1) running on **LarpMoreBetter (0.8.x / 0.9.х) / VODKA**.

- **568,740 translated strings** (~98.9% of the game)
- **LTR text rendering** (no RTL shaping hook)
- **Native game font** by default (`font = none`) — no font patch required
- **Includes Ukrainian overlay locale** (`bin/plugins/locales/uk.json`)

---

## Quick Install

1. Close the game and launcher (`larp-launcher.exe` / `larp.exe`).
2. Download `release/GTA6_Ukrainian_LarpMod.zip` (or use the `mods/` and `bin/` folders from this repository).
3. Copy `mods/` and `bin/` directly into the root folder of your **LarpMoreBetter / LARP** installation (next to `larp-launcher.exe`), merging folders when prompted.
4. Launch the game — Ukrainian activates automatically!

## Verify It Works

After launching the game, a log file will be created at `mods\gta6_ukr.log`. Look for:

```text
ACTIVATING Full Ukrainian Localization (LTR)
```

## Configuration (`mods/gta6_ukr.ini`)

| Key | Default | Description |
| --- | --- | --- |
| `enabled` | `true` | Set to `false` to disable the mod without removing files |
| `target_language` | `all` | Language slot to override: `en`, `ru`, `fr`, or `all` |
| `subtitles_only` | `false` | Set to `true` to load only subtitles/dialogue (`ukr_subtitles_only.bin`) while keeping UI in English |
| `font` | `none` | Keep native game font (`none`) or specify a path to a `LAF1` `.bin` font pack |

## Repository Structure

- `mods/` — Ready-to-install mod (`gta6_ukr.dll`, `gta6_ukr.ini`, `ukr_data/ukr_strings_packed.bin`)
- `bin/plugins/locales/uk.json` — Ukrainian UI translation for the LarpMoreBetter overlay
- `release/GTA6_Ukrainian_LarpMod.zip` — Packaged release archive
- `ukr_mod/` — Rust source code for `gta6_ukr.dll`
- `tools/` — Python scripts used for extracting, translating, and packing `LAR1` string databases

## Building from Source

Requires Rust toolchain (`cargo`):

```powershell
cd ukr_mod
cargo test
cargo build --release
```

The compiled DLL will be placed at `ukr_mod/target/release/gta6_ukr.dll`.

## Credits & Auxiliary Resources

This project uses auxiliary resources, tooling concepts, and reference code from the following community repositories:

- **[Tetn5/GTA6-Arabic](https://github.com/Tetn5/GTA6-Arabic)** — Reference DLL hook and `LAR1` localization pack architecture (`vodka_mod`)
- **[brisoleg/GTA-VI-PS5-Ukrainian-Patch](https://github.com/brisoleg/GTA-VI-PS5-Ukrainian-Patch)** — Auxiliary Ukrainian localization resources and string base
- **[psviethoa/gta6-text-lang](https://github.com/psviethoa/gta6-text-lang)** (dump credit: CyberLeek) — Multi-language GTA VI (Xbox 1.0.2.1) text dump reference used for string mapping and translation scripts

> **License / Legal Notice:** Neither upstream repository explicitly includes a standard open-source `LICENSE` file at the time of packaging. All rights to third-party code and assets remain with their respective authors. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for details. No copyrighted game files are distributed in this repository.

---

# Українська

Неофіційна українська локалізація для **Grand Theft Auto VI** (Xbox Series 1.0.2.1) для **LarpMoreBetter (0.8.x / 0.9.0) / VODKA**.

- **568 740 перекладених рядків** (~98,9% гри)
- **LTR-відображення тексту** (без RTL-шейпінгу)
- **Рідний шрифт гри** за замовчуванням (`font = none`) — патч шрифтів не потрібен
- **Українська локаль оверлею** (`bin/plugins/locales/uk.json`)

---

## Швидке встановлення

1. Закрийте гру та лаунчер (`larp-launcher.exe` / `larp.exe`).
2. Завантажте `release/GTA6_Ukrainian_LarpMod.zip` (або візьміть папки `mods/` та `bin/` напряму з цього репозиторію).
3. Скопіюйте `mods/` та `bin/` прямо в корінь вашої папки **LarpMoreBetter / LARP** (туди, де лежить `larp-launcher.exe`), погодившись на злиття папок.
4. Запустіть гру — українська мова увімкнеться автоматично!

## Перевірка роботи

Після запуску гри поруч із DLL з'явиться файл `mods\gta6_ukr.log`. У ньому має бути рядок:

```text
ACTIVATING Full Ukrainian Localization (LTR)
```

## Налаштування (`mods/gta6_ukr.ini`)

| Параметр | За замовчуванням | Опис |
| --- | --- | --- |
| `enabled` | `true` | Поставте `false`, щоб вимкнути мод без видалення файлів |
| `target_language` | `all` | Яку мову замінювати: `en`, `ru`, `fr` або `all` |
| `subtitles_only` | `false` | Поставте `true`, щоб перекладати лише субтитри/діалоги (`ukr_subtitles_only.bin`), залишивши інтерфейс англійською |
| `font` | `none` | Використовувати рідний шрифт гри (`none`) або вказати шлях до `LAF1` `.bin` паку шрифтів |

## Структура репозиторію

- `mods/` — Готовий мод для встановлення (`gta6_ukr.dll`, `gta6_ukr.ini`, `ukr_data/ukr_strings_packed.bin`)
- `bin/plugins/locales/uk.json` — Український переклад інтерфейсу оверлею LarpMoreBetter
- `release/GTA6_Ukrainian_LarpMod.zip` — Готовий архів для завантаження / релізів
- `ukr_mod/` — Вихідний код `gta6_ukr.dll` на Rust
- `tools/` — Python-скрипти для експорту, перекладу та пакування бази рядків `LAR1`

## Збірка з вихідного коду

Потрібен встановлений Rust (`cargo`):

```powershell
cd ukr_mod
cargo test
cargo build --release
```

Зібрана бібліотека з'явиться за шляхом `ukr_mod/target/release/gta6_ukr.dll`.

## Подяки та допоміжні ресурси

У цьому проєкті використано допоміжні ресурси, підходи та референсний код із таких репозиторіїв спільноти:

- **[Tetn5/GTA6-Arabic](https://github.com/Tetn5/GTA6-Arabic)** — референсна архітектура DLL-хуку та формату паків `LAR1` (`vodka_mod`)
- **[brisoleg/GTA-VI-PS5-Ukrainian-Patch](https://github.com/brisoleg/GTA-VI-PS5-Ukrainian-Patch)** — допоміжні ресурси та база українського перекладу
- **[psviethoa/gta6-text-lang](https://github.com/psviethoa/gta6-text-lang)** (кредит дампу: CyberLeek) — багатомовний дамп текстів GTA VI (Xbox 1.0.2.1), використаний як база рядків для скриптів перекладу та зіставлення хешів

> **Ліцензія / Правова примітка:** На момент пакування жоден із зазначених вище сторонніх репозиторіїв не містив явного файлу відкритої ліцензії (`LICENSE`). Усі права на сторонній код і матеріали залишаються за їхніми авторами. Детальніше див. у [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Цей репозиторій не містить захищених авторським правом файлів самої гри.
