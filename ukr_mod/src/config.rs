use std::path::{Path, PathBuf};

#[derive(Debug, Clone)]
pub struct ModConfig {
    pub enabled: bool,
    /// Target locale prefix (default: `"en"` so it replaces English directly).
    /// Use `"all"` to activate regardless of game language.
    pub target_language: String,
    /// When `true`, translates ONLY spoken dialogue / story / NPC subtitles.
    pub subtitles_only: bool,
    /// `"none"` to keep native game font, or explicit path to a `.bin` LAF1 font pack.
    pub font: String,
    pub pack_path: PathBuf,
    pub font_path: Option<PathBuf>,
}

impl ModConfig {
    pub fn load(mod_dir: &Path, dll_stem: &str) -> Self {
        let default_subs_only = dll_stem.to_ascii_lowercase().contains("subs");
        let ini_path = mod_dir.join(format!("{dll_stem}.ini"));
        let raw = std::fs::read_to_string(&ini_path).unwrap_or_default();
        Self::parse(&raw, mod_dir, default_subs_only)
    }

    pub fn parse(raw: &str, mod_dir: &Path, default_subs_only: bool) -> Self {
        let mut enabled = true;
        let mut subtitles_only = default_subs_only;
        let mut target_language = if default_subs_only {
            "all".to_owned()
        } else {
            "en".to_owned()
        };
        let mut font = "none".to_owned();
        let mut custom_pack: Option<String> = None;
        let mut custom_font_path: Option<String> = None;

        for line in raw.lines() {
            let line = line.trim();
            if line.is_empty()
                || line.starts_with('#')
                || line.starts_with(';')
                || line.starts_with('[')
            {
                continue;
            }
            let Some((k, v)) = line.split_once('=') else {
                continue;
            };
            let key = k.trim().to_ascii_lowercase();
            let val = v
                .split(['#', ';'])
                .next()
                .unwrap_or("")
                .trim()
                .trim_matches('"')
                .to_owned();
            if val.is_empty() {
                continue;
            }
            match key.as_str() {
                "enabled" => {
                    enabled = !matches!(
                        val.to_ascii_lowercase().as_str(),
                        "0" | "false" | "off" | "no"
                    );
                }
                "subtitles_only" => {
                    subtitles_only = matches!(
                        val.to_ascii_lowercase().as_str(),
                        "1" | "true" | "on" | "yes"
                    );
                }
                "target_language" | "language" => {
                    target_language = val;
                }
                "font" => {
                    font = val;
                }
                "pack_path" => {
                    custom_pack = Some(val);
                }
                "font_path" => {
                    custom_font_path = Some(val);
                }
                _ => {}
            }
        }

        let data_dir = mod_dir.join("ukr_data");
        let pack_path = match custom_pack {
            Some(p) => resolve_path(mod_dir, &p),
            None => {
                if subtitles_only {
                    data_dir.join("ukr_subtitles_only.bin")
                } else {
                    data_dir.join("ukr_strings_packed.bin")
                }
            }
        };

        let font_lower = font.trim().to_ascii_lowercase();
        let font_path = match custom_font_path {
            Some(p) => Some(resolve_path(mod_dir, &p)),
            None if matches!(font_lower.as_str(), "" | "none" | "native" | "off" | "0") => None,
            None => Some(resolve_path(&data_dir, &font)),
        };

        Self {
            enabled,
            target_language,
            subtitles_only,
            font,
            pack_path,
            font_path,
        }
    }
}

fn resolve_path(base: &Path, raw: &str) -> PathBuf {
    let p = PathBuf::from(raw);
    if p.is_absolute() { p } else { base.join(p) }
}

/// Returns `true` when `active_locale` (e.g. `"en-US"`, `"ru-RU"`)
/// matches `target` (e.g. `"en"`, `"ru"`, `"all"`).
pub fn matches_target_language(active_locale: &str, target: &str) -> bool {
    let tgt = target.trim().to_ascii_lowercase().replace('_', "-");
    if tgt.is_empty() || tgt == "all" || tgt == "*" {
        return true;
    }
    let loc = active_locale.trim().to_ascii_lowercase().replace('_', "-");
    if loc.is_empty() {
        return false;
    }
    let normalized = match tgt.as_str() {
        "english" => "en",
        "russian" => "ru",
        "french" => "fr",
        "polish" => "pl",
        other => other,
    };
    loc == normalized || loc.starts_with(&format!("{normalized}-"))
}
